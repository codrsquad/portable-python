import configparser
import datetime
import os
import re
import shutil

import runez
import yaml

from portable_python import LinkerOutcome, LOG, ModuleBuilder, ModuleCollection, patch_file, patch_folder, PPG, PythonBuilder
from portable_python.external.xcpython import Bdb, Bzip2, Gdbm, LibFFI, Mpdec, Openssl, Readline, Sqlite, Uuid, Xz, Zlib, Zstd
from portable_python.external.xtkinter import TkInter
from portable_python.inspector import LibAutoCorrect, ModuleInfo, PythonInspector

# https://github.com/docker-library/python/issues/160
PGO_TESTS = """
-m test.regrtest --pgo test_array test_base64 test_binascii test_binhex test_binop test_bytes test_c_locale_coercion
test_class test_cmath test_codecs test_compile test_complex test_csv test_decimal test_dict test_float test_fstring
test_hashlib test_io test_iter test_json test_long test_math test_memoryview test_pickle test_re test_set test_slice
test_struct test_threading test_time test_traceback test_unicode
"""

# Compiler commands that ./configure records in the Makefile end up in sysconfig, and are used to build C/C++ extensions
RX_MAKEFILE_COMPILER = re.compile(r"^(CC|CXX|LDSHARED|LDCXXSHARED)=[ \t]*(.*?)[ \t]*$", flags=re.MULTILINE)
# Compiler wrappers that may exist on the build host only, recording them in sysconfig is worth a warning
RX_COMPILER_WRAPPER = re.compile(r"\b(ccache|sccache|distcc)\b")
RX_LIBRARY_VERSION = re.compile(r"\d+(\.\d+)+[a-z]?")


class ModuleExpectation:
    """
    What is expected of a python module in the final build, depending on what the build was asked to provide:
    - modules relying on an external module compiled by this build (static), or listed in `cpython-required-modules`,
      must import and pass their smoke test (with the version that was compiled, when the module reports it)
    - modules relying on a library found on the build host (shared) are reported with a warning if they don't work
    """

    def __init__(self, name: str, provider: str | None = None, outcome: LinkerOutcome | None = None, compiled: str | None = None):
        """
        Parameters
        ----------
        name : str
            Name of python module
        provider : str | None
            Name of the external module this python module relies on (if any), eg: 'openssl' for '_ssl'
        outcome : LinkerOutcome | None
            How the build provided that external module
        compiled : str | None
            Version of the external module that was compiled (if known)
        """
        self.name = name
        self.provider = provider
        self.outcome = outcome
        self.compiled = compiled
        self.is_required = False  # Listed in `cpython-required-modules`

    def __repr__(self):
        if self.provider and self.outcome:
            return "%s (%s %s)" % (self.name, runez.joined(self.provider, self.compiled, delimiter=":"), self.outcome.name)

        return f"{self.name} (required)"

    @property
    def is_strict(self) -> bool:
        """Does this module have to work for the build to succeed?"""
        return self.is_required or self.outcome is LinkerOutcome.static

    def problem(self, info: ModuleInfo | None) -> str | None:
        if info is None or info.is_absent:
            return runez.joined("absent", info and info.note and f"({info.note})")

        if info.problem:
            return f"broken: {info.problem}"

        if self.is_version_mismatch(info):
            return f"reports version '{info.library_version}', instead of compiled {self.compiled}"

        return None

    def is_version_mismatch(self, info: ModuleInfo) -> bool:
        """Check whether `info` reports another version of the C library than the one that was compiled"""
        if self.compiled and self.outcome is LinkerOutcome.static and info.library_version:
            return not self.versions_match(self.compiled, info.library_version)

        return False

    @staticmethod
    def annotate(expectations: dict[str, "ModuleExpectation"], module_info: dict[str, ModuleInfo] | None):
        """Let reported modules show which version was expected, when another one is reported"""
        if not module_info:
            return

        for name, expectation in expectations.items():
            info = module_info.get(name)
            if info and expectation.is_version_mismatch(info):
                info.expected_version = expectation.compiled

    @staticmethod
    def require(expectations: dict[str, "ModuleExpectation"], names: list[str]):
        """Mark modules with given `names` as required (they must work, regardless of how they're provided)"""
        for name in names:
            expectation = expectations.get(name)
            if expectation is None:
                expectation = expectations[name] = ModuleExpectation(name)

            expectation.is_required = True

    @staticmethod
    def failures(expectations: dict[str, "ModuleExpectation"], module_info: dict[str, ModuleInfo]) -> list[str]:
        """Problems with strictly expected modules, other problems are logged as warnings"""
        failed = []
        for name, expectation in sorted(expectations.items()):
            problem = expectation.problem(module_info.get(name))
            if problem:
                if expectation.is_strict:
                    failed.append(f"{expectation}: {problem}")

                else:
                    LOG.warning("Module %s: %s", expectation, problem)

        return failed

    @staticmethod
    def versions_match(compiled: str, reported: str) -> bool:
        """Modules may report a shorter version than the one compiled (eg: tcl '8.6' for 8.6.18), or a longer one"""
        m = RX_LIBRARY_VERSION.search(reported)
        if not m:
            return True  # Nothing to compare

        reported = m.group(0)
        return compiled == reported or compiled.startswith(f"{reported}.") or reported.startswith(f"{compiled}.")


def represented_yaml(key_value_pairs):
    """
    Yaml representation for given key/value pairs

    Parameters
    ----------
    key_value_pairs : iterable
        Key/value pairs to represent

    Returns
    -------
    str
        Yaml representation
    """
    content = [yaml.safe_dump(runez.serialize.json_sanitized({x: y}), width=140) for x, y in key_value_pairs]
    return runez.joined(content, delimiter="\n")


# noinspection PyPep8Naming
class Cpython(PythonBuilder):
    """
    Build CPython binaries
    See https://docs.python.org/3/using/configure.html
    """

    xenv_CFLAGS_NODIST = "-Wno-unused-command-line-argument"

    def build_information(self):
        """
        Build information to store in manifest.
        `None` or empty values are "naturally" omitted by the fact we use `runez.joined()` and `runez.flattened()`,
         which have a default parameter `keep_empty=False`.

        Yields
        ------
        (str, dict)
        """
        yield (
            "cpython",
            {
                "prefix": self.setup.prefix,
                "source": self.url,
                "static": runez.joined(self.compiled_modules) or None,
                "required-modules": runez.joined(self.required_modules) or None,
                "target": PPG.target,
                "version": self.version,
            },
        )
        yield "configure-args", runez.joined(runez.short(x) for x in self.c_configure_args())
        compiled_by = os.environ.get("PP_ORIGIN") or PPG.config.get_value("compiled-by")
        bc = self.setup.build_context
        yield (
            "compilation-info",
            {
                "compiled-by": compiled_by or "https://pypi.org/project/portable-python/",
                "date": datetime.datetime.now(tz=datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S %Z"),
                "host-platform": runez.SYS_INFO.platform_info,
                "ldd-version": PythonInspector.tool_version("ldd"),
                "portable-python-version": runez.get_version(__package__),
                "special-context": bc.isolate_usr_local if bc else None,
            },
        )
        additional = PPG.config.get_value("manifest", "additional-info")
        if additional:
            res = {}
            for k, v in additional.items():
                if isinstance(v, str) and v.startswith("$"):
                    # Expand environment variables
                    v = os.environ.get(v[1:])

                res[k] = v

            yield "additional-info", res

    @classmethod
    def candidate_modules(cls):
        return [LibFFI, Zlib, Zstd, Xz, Bzip2, Readline, Openssl, Sqlite, Bdb, Gdbm, Uuid, TkInter, Mpdec]

    @property
    def url(self):
        """Url of source tarball"""
        if PPG.config.get_value("cpython-use-github"):
            return f"https://github.com/python/cpython/archive/refs/tags/v{self.version}.tar.gz"

        if cfg_url := self.cfg_url(self.version):
            return cfg_url

        return f"https://www.python.org/ftp/python/{self.version.main}/Python-{self.version}.tar.xz"

    def xenv_LDFLAGS_NODIST(self):
        yield from (f"-L{lib_dir}" for lib_dir in self.deps_lib_dirs)
        if PPG.target.is_linux:
            yield "-Wl,-z,origin"
            # rpath intentionally long to give 'patchelf' some room
            yield f"-Wl,-rpath={self.c_configure_prefix}/lib:{self.c_configure_prefix}/lib64"

    def has_configure_opt(self, name, *variants):
        opts = self.c_configure_args_from_config
        if opts:
            variants = runez.flattened(variants)
            if not variants:
                return any(x.startswith(name) for x in opts)

            specs = [name]
            specs.extend("%s=%s" % (name, x) for x in variants)
            return any(x in specs for x in opts)

    @runez.cached_property
    def c_configure_args_from_config(self):
        return runez.flattened(PPG.config.get_value("cpython-configure"))

    def c_configure_args(self):
        configured = self.c_configure_args_from_config
        if configured:
            yield from configured

        if self.active_module(Openssl):
            if self.version >= "3.7" and not self.has_configure_opt("--with-openssl"):
                yield f"--with-openssl={self.deps}"

        if not self.has_configure_opt("--with-system-ffi"):
            if self.active_module(LibFFI):
                yield f"LIBFFI_INCLUDEDIR={self.deps_lib_dir}"
                yield "--with-system-ffi=no"

            else:
                yield "--with-system-ffi"

        if self.version >= "3.10" and not self.has_configure_opt("--disable-test-modules"):
            yield "--disable-test-modules"

        if not self.has_configure_opt("--with-dbmliborder"):
            db_order = [
                self.is_usable_module(Gdbm) and "gdbm",
                self.is_usable_module(Bdb) and "bdb",
                PPG.find_telltale("{include}/ndbm.h") and "ndbm",
            ]
            db_order = runez.joined(db_order, delimiter=":")
            if db_order:
                yield f"--with-dbmliborder={db_order}"

        tkinter = self.active_module(TkInter)
        if tkinter:
            # TODO: this doesn't seem to be enough, on macos cpython's ./configure still picks up the shared macos tcl/tk libs
            version = tkinter.version
            yield f"--with-tcltk-includes=-I{self.deps}/include"

            lib_dir_flags = " ".join(f"-L{lib_dir}" for lib_dir in self.deps_lib_dirs)
            yield f"--with-tcltk-libs={lib_dir_flags}"
            yield f"-ltcl{version.mm}"
            yield f"-ltk{version.mm}"

        if self.setup.python_spec.freethreading:
            yield "--disable-gil"

    def xenv_LIBZSTD_CFLAGS(self):
        if self.version >= "3.14" and PPG.target.is_macos:
            # Normally ./configure will autodetect using pkg-config, but
            # this doesn't typically work on Mac (the pkg-config binary is
            # in homebrew, which we omit from path) so we have to provide
            # some hints about how to staticly include it.
            yield f"-I{self.deps}/include"

    def xenv_LIBZSTD_LIBS(self):
        if self.version >= "3.14" and PPG.target.is_macos:
            yield f"{self.deps_lib_dir}/libzstd.a"

    def xenv_LIBMPDEC_CFLAGS(self):
        if self.version >= "3.14" and PPG.target.is_macos and self.active_module(Mpdec):
            # Normally ./configure will autodetect using pkg-config, but
            # this doesn't typically work on Mac (the pkg-config binary is
            # in homebrew, which we omit from path) so we have to provide
            # some hints about how to staticly include it.
            yield f"-I{self.deps}/include"

    def xenv_LIBMPDEC_LIBS(self):
        if self.version >= "3.14" and PPG.target.is_macos and self.active_module(Mpdec):
            yield f"{self.deps_lib_dir}/libmpdec.a"

    def xenv_LIBREADLINE_LIBS(self):
        if self.version >= "3.12" and self.active_module(Readline):
            # Since 3.12 (gh-90005), ./configure asks pkg-config how to link the readline module,
            # and no longer probes for the termcap library that readline needs. It states:
            # "We now assume that libreadline or readline.pc provide correct linker information".
            # Our readline is static, and its readline.pc mentions ncurses in 'Requires.private',
            # which `pkg-config --libs` does not report (only `--libs --static` does). readline
            # then gets linked without ncurses: it compiles, but fails to import at the end of
            # the build with "undefined symbol: UP". So state the full static link line ourselves
            # (same as `pkg-config --static --libs readline`), ./configure honors <LIB>_LIBS for
            # exactly this purpose (gh-94801).
            yield f"-L{self.deps_lib_dir}"
            yield "-lreadline"
            yield "-lncursesw"

    @runez.cached_property
    def prefix_lib_folder(self):
        """Path to <prefix>/lib/pythonM.m folder"""
        return self.install_folder / f"lib/python{self.version.mm}{self.setup.python_spec.abi_suffix}"

    @runez.cached_property
    def prefix_config_folder(self):
        """Path to <prefix>/lib/pythonM.m/config-M.m-<platform>/ folder"""
        for path in runez.ls_dir(self.prefix_lib_folder):
            if path.is_dir() and path.name.startswith("config-"):
                return path

    def _prepare(self):
        super()._prepare()
        if PPG.target.is_macos:
            # Avoid pollution of static builds via /usr/local on macOS
            rx = re.compile(r"^(Doc|Grammar|Lib|Misc|Modules|PC|Tools|msi|.*\.(md|html|man|pro|rst))$")
            patch_folder(self.m_src_build, r"/usr/local\b", self.deps.as_posix(), ignore=rx)
            setup_py = self.m_src_build / "setup.py"
            if setup_py.exists():
                # Special edge case in macosx_sdk_specified() where /usr/local is fine...
                x = "startswith({q}/usr/{q}) and not path.startswith({q}{p}{q})"
                special_case = x.replace("(", r"\(").replace(")", r"\)").format(q="['\"]", p=self.deps)
                restored = x.format(q="'", p="/usr/local")
                patch_file(setup_py, special_case, restored)

            # Only doable on macOS: patch -install_name so produced exes/libs use a relative path
            install_name = "-Wl,-install_name,@executable_path/.."
            patch_folder(self.m_src_build, r"-Wl,-install_name,\$\(prefix\)", install_name)

    def _do_linux_compile(self):
        self.run_configure("./configure", self.c_configure_args(), prefix=self.c_configure_prefix)
        self.groom_makefile_compilers()
        make_args = []
        if self.version < "3.8":
            pgo_tests = runez.joined(runez.flattened(PGO_TESTS, split=True))
            make_args.append(f"PROFILE_TASK={pgo_tests}")

        self.run_make(*make_args)
        # Don't parallelize `make install`, see https://github.com/python/cpython/issues/109796
        self.run_make("install", f"DESTDIR={self.destdir}")

    def groom_makefile_compilers(self):
        """
        Keep the compiler commands that end up in sysconfig usable on hosts other than the build host.

        ./configure looks up the C++ compiler on PATH (so that a missing one is noticed at configure time),
        and records it by the absolute path where it found it, a path that is specific to the build host.
        For example `/usr/lib/ccache/g++`, when a compiler cache masquerade folder is first on PATH.
        A portable python builds extensions on other hosts: refer to the compiler by name (as for the C compiler),
        to be found on that host's PATH. The build is unchanged: on the build host, that name resolves to the same path.
        A `CXX` explicitly provided by the user is left alone.
        """
        makefile = "Makefile"
        if not os.path.exists(makefile):
            return  # Not configured (dryrun mode)

        with open(makefile) as fh:
            compilers = dict(RX_MAKEFILE_COMPILER.findall(fh.read()))

        cxx = compilers.get("CXX")
        if cxx and not self._is_cxx_preset():
            program, _, flags = cxx.partition(" ")
            bare_name = os.path.basename(program)
            if program != bare_name and shutil.which(bare_name) == program:
                # Makefile.pre first: Makefile is generated from it, and must not end up older than it
                for path in ("Makefile.pre", makefile):
                    patch_file(path, rf"^(CXX=[ \t]*){re.escape(program)}(?=[ \t]|$)", rf"\g<1>{bare_name}")

                compilers["CXX"] = runez.joined(bare_name, flags)

        for name, command in sorted(compilers.items()):
            if RX_COMPILER_WRAPPER.search(command):
                LOG.warning(
                    "sysconfig will record compiler wrapper '%s=%s', extensions won't build on hosts without it"
                    " (a wrapper masquerade folder on PATH applies to the build only)",
                    name,
                    command,
                )

    def _is_cxx_preset(self):
        """Did the user explicitly provide which C++ compiler to use? (via env var, or `CXX=` in `cpython-configure`)"""
        return bool(os.environ.get("CXX")) or any(x.startswith("CXX=") for x in self.c_configure_args_from_config)

    def _finalize(self):
        is_shared = self.setup.prefix or self.has_configure_opt("--enable-shared", "yes")
        if is_shared:
            lib_auto_correct = LibAutoCorrect(self.c_configure_prefix, self.install_folder, ppp_marker=self.setup.folders.ppp_marker)
            lib_auto_correct.run()

        PPG.config.cleanup_configured_globs("Pass 1", self, "cpython-clean-1st-pass")
        PPG.config.symlink_duplicates(self.install_folder)
        validation_script = PPG.config.resolved_path("cpython-validate-script")
        if validation_script:
            LOG.info("Exercising configured validation script: %s" % runez.short(validation_script))
            self.run_python(validation_script)

        additional = PPG.config.get_value("cpython-additional-packages")
        if additional:
            # Config wants additional packages installed, ensure that `pip` is installed first
            if "--with-ensurepip=no" not in self.c_configure_args_from_config:
                cmd = ["-mensurepip"]
                if "--with-ensurepip=install" not in self.c_configure_args_from_config:
                    cmd.append("--upgrade")

                self.run_python(cmd)

            self.run_python("-mpip", "install", "--no-cache-dir", "--upgrade", *runez.flattened(additional))

        PPG.config.ensure_main_file_symlinks(self)
        if not self.setup.prefix:
            self._relativize_sysconfig()
            self._relativize_shebangs()

        self._validate_venv_module()
        if PPG.config.get_value("cpython-compile-all"):
            self.run_python("-mcompileall", "-q", self.install_folder / "lib")

        if self.prefix_config_folder:
            # When --enable-shared is specified, cpython build does not produce 'lib/libpython*.a'
            # Add it if build was not configured to clean up 'self.prefix_config_folder'
            actual_static = self.prefix_config_folder / f"libpython{self.version.mm}.a"
            symlink_static = self.install_folder / f"lib/libpython{self.version.mm}.a"
            if actual_static.exists() and not symlink_static.exists():
                runez.symlink(actual_static, symlink_static)

        info_path = PPG.config.get_value("manifest", "build-info")
        if info_path:
            contents = represented_yaml(self.build_information())
            runez.write(self.install_folder / info_path, contents)

        info_path = PPG.config.get_value("manifest", "inspection-report")
        if info_path:
            with runez.ActivateColors(enable=False):
                py_inspector = PythonInspector(self.install_folder, modules="all")
                contents = "%s\n" % py_inspector.represented(verbose=True)
                runez.write(self.install_folder / info_path, contents)

        PPG.config.cleanup_configured_globs("Pass 2", self, "cpython-clean-2nd-pass", "cpython-clean")
        self._apply_pep668()

        expectations = self.module_expectations()
        additional = sorted(x for x in expectations if x not in PythonInspector.default.split(","))
        py_inspector = PythonInspector(self.install_folder, modules=additional and "+%s" % ",".join(additional))
        ModuleExpectation.annotate(expectations, py_inspector.module_info)
        print(py_inspector.represented())
        problem = py_inspector.full_so_report.get_problem(portable=not is_shared)
        runez.abort_if(problem and self.setup.x_debug != "direct-finalize", "Build failed: %s" % problem)
        self.check_modules(py_inspector, expectations)

    @property
    def compiled_modules(self) -> list[ModuleBuilder]:
        """External modules compiled by this build, sub-modules included (eg: ncurses, for readline)"""

        def compiled(modules):
            for module in modules.selected:
                yield module
                yield from compiled(module.modules)

        return list(compiled(self.modules))

    @property
    def required_modules(self) -> list[str]:
        """Python modules that must work in the final build, as configured via `cpython-required-modules`"""
        required = runez.flattened(PPG.config.get_value("cpython-required-modules"), split=True)
        return runez.flattened(required, split=",", unique=True)

    def module_expectations(self) -> dict[str, ModuleExpectation]:
        """Python modules to check in the final build, see `ModuleExpectation`"""
        result = {}
        for module in self.modules.candidates:
            outcome, _ = module.linker_outcome(is_selected=module in self.modules.selected)
            if outcome in (LinkerOutcome.static, LinkerOutcome.shared):
                for provider in (module, *module.modules.candidates):  # Sub-modules share the outcome of their parent
                    compiled = str(provider.version) if outcome is LinkerOutcome.static else None
                    for name in provider.m_provides.split():
                        result[name] = ModuleExpectation(name, provider.m_name, outcome, compiled)

        ModuleExpectation.require(result, self.required_modules)
        return result

    @classmethod
    def manifest_expectations(cls, install_folder) -> dict[str, ModuleExpectation]:
        """
        Get the expectations for an existing python installation that was built by portable-python,
        from the external modules it compiled, as recorded in its build-info manifest (if any)
        """
        info_path = PPG.config.get_value("manifest", "build-info")
        path = install_folder and info_path and os.path.join(install_folder, info_path)
        if not path or not os.path.exists(path):
            return {}

        with open(path) as fh:
            manifest = yaml.safe_load(fh) or {}

        cpython = manifest.get("cpython") or {}
        static = runez.flattened(cpython.get("static"), split=True)
        compiled = dict(x.partition(":")[::2] for x in static)  # Of the form 'openssl:3.5.10'
        result = {}
        for module_class in cls.candidate_modules():
            if ModuleCollection.get_module_name(module_class) in compiled:
                # Sub-modules are compiled along with their parent (manifests prior to v2.3.0 don't list them)
                for provider_class in (module_class, *module_class.candidate_modules()):
                    provider = ModuleCollection.get_module_name(provider_class)
                    for name in provider_class.m_provides.split():
                        result[name] = ModuleExpectation(name, provider, LinkerOutcome.static, compiled.get(provider) or None)

        ModuleExpectation.require(result, runez.flattened(cpython.get("required-modules"), split=True))
        return result

    def check_modules(self, py_inspector: PythonInspector, expectations: dict[str, ModuleExpectation]):
        if self.setup.x_debug == "direct-finalize":
            return

        module_info = py_inspector.module_info
        if module_info is None:
            runez.abort_if(not runez.DRYRUN, f"Can't check modules, inspection failed: {py_inspector.output}")
            return

        failed = ModuleExpectation.failures(expectations, module_info)
        if failed:
            runez.abort("Build failed, modules not working as expected:\n  %s" % "\n  ".join(failed))

    def _apply_pep668(self):
        """
        Apply PEP 668, if configured.
        Additionally:
        - Delete bin/pip* if they exist
        - mark `site-packages/` as read-only if it exists, this will force any '-mpip install' to imply `--user`.
          🐞 Known issue: this isn't implemented, remove it from here if it's not needed
        """
        content = PPG.config.get_value("cpython-pep668-externally-managed")
        if not content:
            return

        runez.abort_if(not content.get("Error"), "Mis-configured 'cpython-pep668-externally-managed', expecting an 'Error' key")
        PPG.config.cleanup_globs("PEP 668", self, "bin/pip*")
        externally_managed = self.prefix_lib_folder / "EXTERNALLY-MANAGED"
        if not runez.log.hdry(f"write {runez.short(externally_managed)}"):
            config = configparser.ConfigParser()
            config["externally-managed"] = content
            with open(externally_managed, "w") as fh:
                config.write(fh)

    def _relativize_shebangs(self):
        """Autocorrect shebangs in bin/ folder, making them relative to the location of the python executable"""
        for folder in filter(None, (self.bin_folder, self.prefix_config_folder)):
            for path in runez.ls_dir(folder):
                if path != self.bin_python and runez.is_executable(path) and not path.is_symlink():
                    self._relativize_shebang_file(path)

    def _relativize_sysconfig(self):
        """
        Autocorrect pkgconfig and sysconfig to use relative paths
        See https://manpages.debian.org/stretch/pkg-config/pkg-config.1.en.html#PKG-CONFIG_DERIVED_VARIABLES
        """
        patch_folder(self.install_folder / "lib/pkgconfig", f"prefix={self.c_configure_prefix}", "prefix=${pcfiledir}/../..")
        sys_cfg = self._find_sys_cfg()
        if sys_cfg:
            rs = RelSysConf(sys_cfg, self.c_configure_prefix)
            runez.write(sys_cfg, rs.text)

    def _validate_venv_creation(self, copies=False):
        folder = "venv"
        args = ["-mvenv"]
        if copies:
            args.append("--copies")
            folder += "-copies"

        folder = self.setup.folders.build_folder / "test-venvs" / folder
        self.run_python(*args, folder)
        self._do_run(folder / "bin/pip", "--version")

    def _validate_venv_module(self):
        """Verify that the freshly compiled python can create venvs without issue"""
        check_venvs = PPG.config.get_value("cpython-check-venvs")
        if check_venvs:
            if check_venvs in ("venv", "all"):
                self._validate_venv_creation(copies=False)

            if check_venvs in ("copies", "all"):
                self._validate_venv_creation(copies=True)

    def _find_sys_cfg(self):
        if self.prefix_config_folder:
            for path in runez.ls_dir(self.prefix_config_folder.parent):
                if path.name.startswith("_sysconfigdata"):
                    return path

    def _relativize_shebang_file(self, path):
        lines = []
        with open(path) as fh:
            try:
                for line in fh:
                    if lines:
                        # Only modify the first line
                        lines.append(line)
                        continue

                    if not line.startswith("#!") or "bin/python" not in line:
                        # Not a shebang, or not a python shebang
                        return

                    rel_location = os.path.relpath(self.bin_python, path.parent)
                    lines.append("#!/bin/sh\n")
                    lines.append('"exec" "$(dirname $0)/%s" "$0" "$@"\n' % rel_location)
                    lines.append("# -*- coding: utf-8 -*-\n")

            except UnicodeError:
                return

        if lines and not runez.log.hdry(f"auto-correct shebang for {runez.short(path)}"):
            LOG.info("Auto-corrected shebang for %s", runez.short(path))
            with open(path, "w") as fh:
                fh.writelines(lines)


class RelSysConf:
    """Make _sysconfigdata report paths (eg: prefix) relative to its current location"""

    def __init__(self, path, prefix):
        self.path = path
        self.prefix = prefix
        self.rx_marker = re.compile(r"^build_time_vars\s*=.*")
        self.rx_strings = re.compile(r"(['\"])([^'\"]+)(['\"])")
        self.text = "\n".join(self._process_file())

    def _process_file(self):
        for line in runez.readlines(self.path):
            if self.rx_marker.match(line):
                yield "prefix = __file__.rpartition('/')[0].rpartition('/')[0].rpartition('/')[0]"

            if self.prefix in line:
                line = "".join(self._relativize(line))

            yield line

    def _relativize(self, line):
        start = 0
        for m in self.rx_strings.finditer(line):
            yield line[start : m.start(0)]
            start = m.end(0)
            content = m.group(2)
            if self.prefix in content:
                quote = m.group(1)
                yield "f%s%s%s" % (quote, content.replace(self.prefix, "{prefix}"), quote)

            else:
                yield m.group(0)

        yield line[start:]
