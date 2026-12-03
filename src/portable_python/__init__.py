"""
Designed to be used via portable-python CLI.
Can be used programmatically too, example usage:

    from portable_python import BuildSetup, required_python_spec

    setup = BuildSetup(required_python_spec("cpython:3.9.6"))
    setup.compile()
"""

import contextlib
import enum
import logging
import multiprocessing
import os
import pathlib
import re
import shlex
from collections.abc import Iterable
from string import Template

import runez
from runez.http import RestClient
from runez.pyenv import PythonSpec, Version
from runez.render import Header, PrettyTable

from portable_python.versions import PPG

LOG = logging.getLogger(__name__)
RX_BINARY = re.compile(r"^.*\.(dylib|gmo|icns|ico|nib|prof.*|tar)$")


def is_binary_file(path):
    return RX_BINARY.match(path.name)


def patch_folder(folder, regex, replacement, ignore=None, dryrun: runez.DryrunSpec = runez.UNSET):
    """Replace all occurrences of 'old_text' by 'new_text' in all files in 'folder'

    Parameters
    ----------
    folder : pathlib.Path
        Folder to scan
    regex : str
        Regex to replace
    replacement : str
        Replacement text
    ignore : re.Pattern | None
        Regex stating what to ignore
    dryrun
        Optionally override current dryrun setting
    """
    for path in runez.ls_dir(folder):
        if not path.is_symlink() and (not ignore or not ignore.match(path.name)):
            if path.is_dir():
                patch_folder(path, regex, replacement, ignore=ignore, dryrun=dryrun)

            elif not is_binary_file(path):
                patch_file(path, regex, replacement, dryrun=dryrun)


def patch_file(path, regex, replacement, dryrun: runez.DryrunSpec = runez.UNSET):
    """Replace `regex` with `replacement` in file `path`, if it occurs there"""
    if not os.path.exists(path):
        if not runez.log.resolved_dryrun(dryrun):  # Sources to patch are not downloaded in dryrun mode
            LOG.warning("Can't patch %s: file not found", runez.short(path))

        return

    overview = f"{regex} -> {runez.short(replacement)} in {runez.short(path)}"
    try:
        with open(path) as fh:
            text = fh.read()

        new_text = re.sub(regex, replacement, text, flags=re.MULTILINE)
        if text != new_text and not runez.log.hdry(f"apply patch: {overview}", dryrun=dryrun):
            with open(path, "w") as fh:
                fh.write(new_text)

            LOG.info("Patched %s", overview)

    except Exception as e:
        with open(path, errors="ignore") as fh:
            text = fh.read()
            if re.search(regex, text):
                LOG.warning("Can't patch %s: %s", overview, e)


def correct_permissions(path: pathlib.Path, expected: int, dryrun: runez.DryrunSpec = runez.UNSET):
    """Ensure that `path` has `expected` permissions"""
    current = path.stat().st_mode & 0o777
    if current != expected:
        overview = f"permissions for {runez.short(path)} to {oct(expected)} (was {oct(current)})"
        if not runez.log.hdry(f"correct {overview}", dryrun=dryrun):
            LOG.info("Corrected %s", overview)
            path.chmod(expected)


class FolderMask:
    """
    Unfortunately, python source ./configure and setup.py looks at /usr/local/... we DON'T want that for a portable build
    as that implies machine where our binary would run must also have the /usr/local/... stuff
    TODO: find a less hacky way of doing this, or contribute an upstream option to stop looking at /usr/local/

    On macos, we temporarily mask /usr/local with an empty RAM disk mount...
    This is unfortunately global, and will temporarily mask /usr/local for other workers on the same macos box as well
    """

    def __init__(self, target_folder):
        LOG.info("Applying isolation hack/mask to %s", target_folder)
        self.target_folder = target_folder
        r = runez.run("hdiutil", "attach", "-nomount", "ram://2048", fatal=Exception)
        self.ram_disk = r.output.strip()
        self.mounted = False

    def mount(self):
        runez.run("newfs_hfs", "-v", "tmp-portable-python", self.ram_disk, fatal=Exception)
        runez.run("mount", "-r", "-t", "hfs", "-o", "nobrowse", self.ram_disk, self.target_folder, fatal=Exception)
        self.mounted = True

    def cleanup(self):
        LOG.info("Cleaning up isolation hack/mask for %s", self.target_folder)
        if self.mounted:
            runez.run("umount", self.target_folder, fatal=False)

        runez.run("hdiutil", "detach", self.ram_disk, fatal=False)


class BuildContext:
    """
    Context for BuildSetup.compile()
    """

    usr_local = "/usr/local"

    def __init__(self, setup):
        self.setup = setup
        self.masked_folders = []
        v = self._resolved_isolation()
        runez.abort_if(v and v not in ("mount-shadow", "gettext-tiny"), f"Invalid isolation method '{v}'")
        self.isolate_usr_local = v
        if self.isolate_usr_local:
            LOG.info("isolate-usr-local: %s", self.isolate_usr_local)

    def _resolved_isolation(self):
        """
        Isolation setting currently configured.

        Returns
        -------
        str | None
            What strategy to use to work around the fact that python's ./configure script looks at /usr/local
        """
        v = PPG.config.get_value("isolate-usr-local")
        if v == "auto":
            v = None
            folder = os.path.join(self.usr_local, "include")
            if PPG.target.is_macos and os.path.isdir(folder):
                fnames = ["libintl.h"]
                if self.setup.python_builder.active_module("gdbm"):
                    fnames.append("dbm.h")
                    fnames.append("gdbm.h")

                for fname in fnames:
                    fpath = os.path.join(folder, fname)
                    if os.path.exists(fpath):
                        return "mount-shadow"

        return v

    def __enter__(self):
        runez.Anchored.add(self.setup.folders.base_folder)
        if self.isolate_usr_local == "mount-shadow":
            # Fail early if this is attempted on linux (where there should be no need for this, with a good docker image)
            runez.abort_if(not PPG.target.is_macos, "/usr/local isolation implemented only for macos currently")

            # Safeguard against accidental isolation hack in non-dryrun test
            runez.abort_if(not runez.DRYRUN and runez.DEV.current_test(), "Folder masking not allowed in tests")

            try:
                for fname in ("etc", "include", "lib", "opt"):
                    path = os.path.join(self.usr_local, fname)
                    mask = FolderMask(path)
                    self.masked_folders.append(mask)
                    mask.mount()

            except BaseException:  # Ensure cleanup if any folder couldn't be masked
                self.cleanup()
                raise

        return self

    def compile(self):
        if self.isolate_usr_local == "gettext-tiny":
            # Provide a dummy libintl.h, this isn't perfect but takes out the main culprit: sneaky libintl
            from portable_python.external import Toolchain

            toolchain = Toolchain(self.setup)
            toolchain.compile()

    def cleanup(self):
        for mask in self.masked_folders:
            mask.cleanup()

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.cleanup()
        runez.Anchored.pop(self.setup.folders.base_folder)


def required_python_spec(text: str | None) -> PythonSpec:
    """Python to build, with a full version (aborts with a clear message otherwise), default: latest cpython"""
    spec = PythonSpec.from_object(PPG.cpython.latest if not text or text == "latest" else text)
    if not spec:
        runez.abort("Invalid python spec: %s" % runez.red(text))

    if spec.version.given_components_count < 3:
        runez.abort("Please provide full desired version: %s is not good enough" % runez.red(spec))

    return spec


class BuildSetup:
    """
    Drives the compilation, external modules first, then the target python itself.
    All modules are compiled in the same manner, follow the same conventional build layout.
    """

    # Internal, used to ensure files under {logs}/ folder sort alphabetically in the same order they were compiled
    log_counter = 0

    def __init__(self, python_spec: PythonSpec, modules: str | None = None, prefix: str | None = None):
        """
        Parameters
        ----------
        python_spec
            Python to build (family and full version), see `required_python_spec()`
        modules
            Modules to build (default: from config)
        prefix
            --prefix to use
        """
        self.python_spec = python_spec
        self.folders = PPG.get_folders(
            base=os.getcwd(), family=python_spec.family, version=python_spec.version, abi_suffix=python_spec.abi_suffix
        )
        self.build_context: BuildContext | None = None  # Set during compile()
        self.desired_modules = modules
        prefix = self.folders.formatted(prefix)
        self.prefix = prefix
        self.x_debug = os.environ.get("PP_X_DEBUG")
        configured_ext = PPG.config.get_value("ext")
        ext = runez.SYS_INFO.platform_id.canonical_compress_extension(configured_ext, short_form=True)
        if not ext:
            runez.abort("Invalid extension '%s'" % runez.red(configured_ext))

        if prefix:
            dest = prefix.strip("/").replace("/", "-")
            self.tarball_name = PPG.target.composed_basename(dest, extension=ext)

        else:
            self.tarball_name = PPG.target.composed_basename(
                python_spec.family, python_spec.version, abi_suffix=python_spec.abi_suffix, extension=ext
            )

        builder = PPG.family(python_spec.family).get_builder()
        self.python_builder = builder(self)

    def __repr__(self):
        return str(self.folders)

    def validate_module_selection(self, fatal=True):
        issues = []
        selected = self.python_builder.modules.selected
        for module in selected:
            outcome, _ = module.linker_outcome(True)
            if outcome is LinkerOutcome.failed:
                issues.append(module)

        for module in self.python_builder.modules.candidates:
            if module not in selected:
                outcome, _ = module.linker_outcome(is_selected=False)
                if outcome is LinkerOutcome.failed:
                    issues.append(module)

        if issues:
            return runez.abort("Problematic modules: %s" % runez.joined(issues), fatal=fatal)

    def ensure_clean_folder(self, path):
        if path:
            runez.ensure_folder(path, clean=not self.x_debug)

    @runez.log.timeit("Overall compilation")
    def compile(self):
        """Compile selected python family and version"""
        self.ensure_clean_folder(self.folders.build_folder)
        if self.folders.logs:
            self.ensure_clean_folder(self.folders.logs)
            logs_path = self.folders.logs / "00-portable-python.log"
            runez.log.setup(file_location=logs_path.as_posix())

        self.python_builder.validate_setup()
        self.log_counter = 0
        with BuildContext(self) as build_context:
            self.build_context = build_context
            modules = self.python_builder.modules
            LOG.info("portable-python v%s, current folder: %s", runez.get_version(__name__), os.getcwd())
            LOG.info(runez.joined(modules, list(modules)))
            LOG.info(PPG.config.config_files_report())
            LOG.info("Platform: %s", PPG.target)
            LOG.info("Build report:\n%s", self.python_builder.modules.report())
            self.validate_module_selection(fatal=not runez.DRYRUN and not self.x_debug)
            self.ensure_clean_folder(self.folders.components)
            self.ensure_clean_folder(self.folders.deps)
            build_context.compile()
            self.python_builder.compile()
            if self.folders.dist:
                runez.compress(self.python_builder.install_folder, self.folders.dist / self.tarball_name)


class ModuleCollection:
    """Models a collection of sub-modules, with auto-detection and reporting as to what is active and why"""

    def __init__(self, parent_module: "ModuleBuilder", desired: str | None = None):
        self.selected: list[ModuleBuilder] = []
        self.auto_selected: dict[str, str] = {}
        self.candidates: list[ModuleBuilder] = []
        self.desired = desired
        self.module_by_name: dict[str, ModuleBuilder] = {}
        for module_class in parent_module.candidate_modules():
            module = module_class(parent_module)
            self.candidates.append(module)
            self.module_by_name[module.m_name] = module

        if desired == "all":
            self.selected = self.candidates
            return

        names = [] if desired == "none" else runez.flattened(desired, split=True)
        names = runez.flattened(names, split=",")
        unknown = [x for x in names if x not in self.module_by_name]
        if unknown:
            runez.abort("Unknown modules: %s" % runez.joined(unknown, delimiter=", ", stringify=runez.red))

        for candidate in self.candidates:
            if candidate.m_name not in names:
                reason = candidate.auto_select_reason()
                if reason:
                    self.auto_selected[candidate.m_name] = reason

        names.extend(self.auto_selected.keys())
        self.selected = [self.module_by_name[x] for x in names]

    def __repr__(self):
        return "selected: %s (%s)" % (self.desired, runez.plural(self.selected, "module"))

    def __iter__(self):
        for module in self.selected:
            yield from module.modules
            yield module

    @staticmethod
    def get_module_name(module):
        if not isinstance(module, str):
            module = module.__name__.lower()

        return module

    def active_module(self, name):
        name = self.get_module_name(name)
        m = self.module_by_name[name]
        if m in self.selected:
            return m

    def is_usable_module(self, name):
        """Is module with name either selected, or should be usable via its telltale"""
        name = self.get_module_name(name)
        m = self.module_by_name[name]
        return m in self.selected or m.resolved_telltale

    def report(self):
        table = PrettyTable(4, missing="")
        rows = list(self.report_rows())
        table.add_rows(*rows)
        return str(table)

    def report_rows(self, indent=0):
        indent_str = " +%s " % ("-" * indent) if indent else ""
        for module in self.candidates:
            name = module.m_name
            is_selected = module in self.selected
            note = module.scan_note()
            outcome, problem = module.linker_outcome(is_selected)
            if name in self.auto_selected:
                outcome = runez.green("static*")
                note = "[%s] %s" % (runez.bold("auto-selected"), self.auto_selected[name])

            if isinstance(outcome, LinkerOutcome):
                outcome = runez.colored(outcome.name, outcome.value)

            elif outcome is runez.UNSET:
                outcome = None

            yield "%s%s" % (indent_str, name), module.version, outcome, problem or note
            yield from module.modules.report_rows(indent + 1)


class LinkerOutcome(enum.Enum):
    absent = "orange"
    failed = "red"
    shared = "blue"
    static = "green"


# noinspection PyPep8Naming
class ModuleBuilder:
    """Common behavior for all external (typically C) modules to be compiled"""

    m_build_cwd: str | None = None  # Optional: relative (to unpacked source) folder where to run configure/make from
    m_debian: str | None = None  # Optional: debian package, prefixed with "!": required, "+": required if selected, "-": prevents static
    m_include: str | None = None  # Optional: subfolder to automatically list in CPATH when this module is active
    m_telltale: str = ""  # Optional: file(s) that, if present, indicate this module is installed (space separated)

    setup: BuildSetup
    parent_module: "ModuleBuilder | None" = None
    _log_handler = None

    def __init__(self, parent_module):
        """
        Parameters
        ----------
        parent_module : BuildSetup | ModuleBuilder
            Associated parent
        """
        self.m_name = ModuleCollection.get_module_name(self.__class__)
        if isinstance(parent_module, BuildSetup):
            self.setup = parent_module

        else:
            self.setup = parent_module.setup
            self.parent_module = parent_module

        self.modules = self.selected_modules()
        self.m_src_build = self.setup.folders.components / self.m_name
        self.resolved_telltale = self._find_telltale()

    def __repr__(self):
        return "%s:%s" % (self.m_name, self.version)

    @classmethod
    def candidate_modules(cls) -> Iterable[type["ModuleBuilder"]]:
        """All possible candidate external modules for this builder"""
        return []

    def selected_modules(self):
        return ModuleCollection(self, desired="all")

    def auto_select_reason(self) -> str | None:
        """
        If this module must be selected (build can't succeed without), descendant should return short explanation why
        """

    def linker_outcome(self, is_selected):
        if self.resolved_telltale is runez.UNSET:
            return runez.UNSET, None

        debian = self.m_debian
        if self.resolved_telltale:
            if is_selected and PPG.target.is_linux and debian and debian.startswith("-"):
                return LinkerOutcome.failed, "%s, can't compile statically with %s present" % (runez.red("broken"), debian[1:])

            outcome = LinkerOutcome.static if is_selected else LinkerOutcome.shared
            return outcome, None

        if PPG.target.is_linux and debian:
            if debian.startswith("!"):
                return LinkerOutcome.failed, "%s, can't compile without %s" % (runez.red("broken"), debian[1:])

            if debian.startswith("+") and is_selected:
                return LinkerOutcome.failed, "%s, can't compile without %s" % (runez.red("broken"), debian[1:])

            if not debian.startswith("-"):
                return LinkerOutcome.absent, None

        outcome = LinkerOutcome.static if is_selected else LinkerOutcome.absent
        return outcome, None

    def scan_note(self):
        if self.resolved_telltale is runez.UNSET:
            return runez.dim("sub-module of %s" % self.parent_module)

        if self.resolved_telltale:
            return "has %s" % self.resolved_telltale

        return "no %s" % self.m_telltale

    def _find_telltale(self):
        if not self.m_telltale:
            return runez.UNSET  # Sub-modules don't have a telltale

        return PPG.find_telltale(self.m_telltale)

    def active_module(self, name):
        return self.modules.active_module(name)

    def is_usable_module(self, name):
        """Is module with name either selected or usable as a shared lib, as determined via its telltale"""
        return self.modules.is_usable_module(name)

    def cfg_version(self, default: str) -> Version:
        # str(): a version in yaml config may have been parsed as a float (eg: `gdbm-version: 1.26`)
        return Version(str(PPG.config.get_value("%s-version" % self.m_name) or default))

    def cfg_http_headers(self):
        if config_http_headers := PPG.config.get_value("%s-http-headers" % self.m_name):
            expanded_http_headers = {}
            for header_dict in config_http_headers:
                for key, value in header_dict.items():
                    expanded_http_headers[os.path.expandvars(key)] = os.path.expandvars(value)

            return expanded_http_headers

    def cfg_url(self, version):
        if config_url := PPG.config.get_value("%s-url" % self.m_name):
            url_template = Template(config_url)
            url_subbed = url_template.substitute(version=version)
            return os.path.expandvars(url_subbed)

    def cfg_src_suffix(self):
        return PPG.config.get_value("%s-src-suffix" % self.m_name)

    def cfg_configure(self, deps_lib_dir, deps_lib64_dir) -> list[str] | None:
        """Configure args from config (`$lib_dir` and `$lib64_dir` substituted), shell-style split into separate args"""
        if configure := PPG.config.get_value("%s-configure" % self.m_name):
            configure = Template(configure).substitute(lib_dir=deps_lib_dir, lib64_dir=deps_lib64_dir)
            return shlex.split(configure)

        return None

    def cfg_patches(self):
        return PPG.config.get_value("%s-patches" % self.m_name)

    @property
    def url(self) -> str:
        """Url of source tarball, if any"""
        return ""

    @property
    def headers(self):
        """Headers for connecting to source url, if any"""
        return self.cfg_http_headers()

    @property
    def src_suffix(self):
        """Suffix of src archive for when URL doesn't end in the file extension"""
        return self.cfg_src_suffix()

    @property
    def version(self) -> Version:
        """Version to use, sub-modules (such as tcl/tk/tix) share the version of their parent module by default"""
        if self.parent_module is None:
            return self.setup.python_spec.version  # Top of the module tree: the python being built

        return self.parent_module.version

    @property
    def deps(self):
        """Folder <build>/.../deps/, where all externals modules get installed"""
        return self.setup.folders.deps

    @property
    def deps_lib_dir(self):
        return self.deps / "lib"

    @property
    def deps_lib64_dir(self):
        return self.deps / "lib64"

    @property
    def deps_lib_dirs(self):
        lib_dirs = [self.deps_lib_dir]
        if self.deps_lib64_dir.exists():
            lib_dirs.append(self.deps_lib64_dir)
        return lib_dirs

    def xenv_CPATH(self):
        folder = self.deps / "include"
        if folder.exists():
            yield folder
            if self.modules.selected:
                # By default, set CPATH only for modules that have sub-modules (descendants can override this easily)
                for module in self.modules:
                    if module.m_include:
                        yield folder / module.m_include

    def xenv_LDFLAGS(self):
        if self.modules.selected:
            yield from (f"-L{lib_dir}" for lib_dir in self.deps_lib_dirs)

    def xenv_PATH(self):
        yield f"{self.deps}/bin"
        yield from os.environ.get("PATH", "").split(":")
        yield "/usr/bin"
        yield "/bin"

    def xenv_LD_LIBRARY_PATH(self):
        yield from os.environ.get("LD_LIBRARY_PATH", "").split(":")

    def xenv_PKG_CONFIG_PATH(self):
        yield from os.environ.get("PKG_CONFIG_PATH", "").split(":")
        if self.modules.selected:
            yield from (f"{lib_dir}/pkgconfig" for lib_dir in self.deps_lib_dirs)

    def _do_run(self, program, *args, fatal=True, env=None):
        return runez.run(program, *args, passthrough=self._log_handler, stdout=None, stderr=None, fatal=fatal, env=env)

    def run_configure(self, program, *args, prefix=None):
        """
        Run ./configure script for this module.
        """
        if prefix is None:
            prefix = self.deps

        if prefix:
            prefix = f"--prefix={prefix}"

        program = program.split()
        cmd = runez.flattened(*program, prefix, *args)
        return self._do_run(*cmd)

    def run_make(self, *args, program: str = "make", cpu_count: int | None = None):
        cmd = program.split()
        if cpu_count is None:
            available = multiprocessing.cpu_count()
            # If we can't retrieve the number of cores, leave cpu_count as None
            # and we'll omit -j below.
            if available and available > 0:
                cpu_count = available

        if cpu_count and cpu_count > 1:
            cmd.append("-j%s" % cpu_count)

        self._do_run(*cmd, *args)

    @contextlib.contextmanager
    def captured_logs(self):
        try:
            if self.setup.folders.logs:
                self.setup.log_counter += 1
                logs_path = self.setup.folders.logs / f"{self.setup.log_counter:02}-{self.m_name}.log"
                if not runez.DRYRUN:
                    runez.touch(logs_path, logger=None)
                    self._log_handler = logging.FileHandler(logs_path)
                    self._log_handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
                    self._log_handler.setLevel(logging.DEBUG)
                    logging.root.addHandler(self._log_handler)

            yield

        except Exception as e:
            overview = repr(e)
            LOG.exception("Error while compiling %s: %s", self, overview)
            raise

        finally:
            if self._log_handler:
                logging.root.removeHandler(self._log_handler)
                self._log_handler = None

    def compile(self):
        """Effectively compile this external module"""
        for submodule in self.modules.selected:
            submodule.compile()

        if self.url:
            # Modules without a url just drive sub-modules compilation typically
            print(Header.aerated(str(self)))
            with self.captured_logs():
                if self.setup.x_debug:
                    if "direct-finalize" in self.setup.x_debug:
                        # For quicker iteration: debugging directly finalization
                        self._finalize()
                        return

                # Some URL's may not end in file extension, such as with redirects.
                # Github releases asset endpoint is this way .../releases/assets/48151

                # Split on '#' for urls that include a checksum, such as #sha256=... fragment
                basename = runez.basename(self.url, extension_marker="#")
                if not basename.endswith((".zip", ".tar.gz")):
                    suffix = self.src_suffix or ".tar.gz"
                    suffix = ".%s" % (suffix.strip("."))  # Ensure it starts with a dot (in case config forgot leading dot)
                    basename = f"{self.m_name}-{self.version}{suffix}"

                path = self.setup.folders.sources / basename
                if not path.exists():
                    proxies = {}
                    http_proxy = os.environ.get("HTTP_PROXY") or os.environ.get("http_proxy")
                    if http_proxy:
                        proxies["http"] = http_proxy
                    https_proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
                    if https_proxy:
                        proxies["https"] = https_proxy

                    RestClient().download(self.url, path, proxies=proxies, headers=self.headers)

                runez.decompress(path, self.m_src_build, simplify=True)

                env_vars = self._get_env_vars()
                if not PPG.config.get_value("allow-homebrew"):
                    # Remove any mention of /opt/homebrew from PATH (reduce chances of dynamic links to homebrew)
                    path_env_var = env_vars.get("PATH")
                    if path_env_var:
                        _paths = os.environ.get("PATH", "").split(":")
                        _revised = [p for p in _paths if not p.startswith("/opt/homebrew")]
                        if _revised != _paths:
                            LOG.info("Removed /opt/homebrew mentions from PATH")
                            env_vars["PATH"] = runez.joined(_revised, delimiter=":")

                prev_env_vars = {}
                for var_name, value in env_vars.items():
                    LOG.info("env %s=%s", var_name, runez.short(value, size=2048))
                    prev_env_vars[var_name] = os.environ.get(var_name)
                    os.environ[var_name] = value

                func = getattr(self, "_do_%s_compile" % PPG.target.platform, None)
                if not func:
                    runez.abort("Compiling on platform '%s' is not yet supported" % runez.red(PPG.target.platform))

                with runez.log.timeit("Compiling %s" % self.m_name):
                    folder = self.m_src_build
                    if self.m_build_cwd:
                        folder = folder / self.m_build_cwd

                    with runez.CurrentFolder(folder):
                        self._apply_patches()
                        self._prepare()
                        func()
                        self._finalize()

                # Restore env vars as they were (to avoid any side effect)
                for k, v in prev_env_vars.items():
                    if v is None:
                        if k in os.environ:
                            del os.environ[k]

                    else:
                        os.environ[k] = v

    def _apply_patches(self):
        if patches := self.cfg_patches():
            for patch in patches:
                patch_file(patch["file"], patch["regex"], patch["replacement"])

    def _get_env_vars(self):
        """Yield all found env vars, first found wins"""
        result = {}
        for k, v in self._find_all_env_vars():
            if v is not None:
                if k not in result:
                    result[k] = v

        return result

    def _find_all_env_vars(self):
        """Env vars defined in code take precedence, the config can provide extra ones"""
        for var_name in sorted(dir(self)):
            if var_name.startswith("xenv_"):
                # By convention, xenv_* values are used as env vars
                value = getattr(self, var_name)
                var_name = var_name[5:]
                delimiter = os.pathsep if var_name.endswith("PATH") else " "
                if value:
                    if callable(value):
                        value = value()  # Allow for generators

                    value = runez.joined(value, delimiter=delimiter)  # All yielded values are auto-joined
                    if value:
                        yield var_name, value

        env = PPG.config.get_value("env")
        if env:
            for k, v in env.items():
                if v is not None:
                    yield k, str(v)

    def _prepare(self):
        """Ran before _do_*_compile()"""

    def _do_macos_compile(self):
        """Compile on macos variants"""
        return self._do_linux_compile()

    def _do_linux_compile(self):
        """Compile on linux variants"""

    def _finalize(self):
        """Ran after _do_*_compile()"""


class PythonBuilder(ModuleBuilder):
    _bin_python: pathlib.Path | None = None

    def __init__(self, parent_module):
        super().__init__(parent_module)
        self.destdir = self.setup.folders.destdir  # Folder passed to 'make install DESTDIR='
        self.c_configure_prefix = self.setup.prefix or self.setup.folders.ppp_marker
        self.install_folder = self.destdir / self.c_configure_prefix.strip("/")
        self.bin_folder = self.install_folder / "bin"

    def validate_setup(self):
        """Descendants can double-check that setup is correct here, in order to fail early if/when applicable"""

    def selected_modules(self):
        desired = self.setup.desired_modules or PPG.config.get_value("%s-modules" % self.m_name)
        return ModuleCollection(self, desired=desired)

    @property
    def bin_python(self) -> pathlib.Path:
        """Path to freshly compiled bin/python, real file (not symlink)"""
        if self._bin_python is None:
            bin_python = PPG.config.find_main_file(self.bin_folder / "python", self.version)
            if not bin_python:
                runez.abort(f"Can't find bin/python in {self.bin_folder}")

            self._bin_python = bin_python

        return self._bin_python

    def xenv_LDFLAGS(self):
        """Python builder does not reuse the common setting"""
        yield from ()

    def run_python(self, *args):
        """Run python command, using the freshly compiled python binary"""
        env = None
        if PPG.target.is_linux:
            env = {"LD_LIBRARY_PATH": str(self.install_folder / "lib")}

        return self._do_run(self.bin_python, *args, env=env)

    def _prepare(self):
        # Some libs get funky permissions for some reason
        super()._prepare()
        self.setup.ensure_clean_folder(self.install_folder)

        for lib_dir in self.deps_lib_dirs:
            for path in runez.ls_dir(lib_dir):
                if not path.name.endswith(".la"):
                    correct_permissions(path, 0o755 if path.is_dir() else 0o644)
