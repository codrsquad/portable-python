import os
from unittest.mock import patch

import runez

from portable_python import BuildSetup, required_python_spec
from portable_python.cpython import Cpython
from portable_python.versions import PPG


def dummy_tarball(folders, basename, content=None):
    runez.write("sample/README", content, logger=None)
    runez.compress("sample", folders.sources / basename, logger=None)
    runez.delete("sample", logger=None)


def test_build_rc(cli):
    f = PPG.get_folders(version="3.10.0rc2")
    install_dir = f.resolved_destdir()
    cli.run("-n", "-tmacos-arm64", "build", f.version, "-mnone")
    assert cli.succeeded
    assert f"Would tar {install_dir} -> dist/cpython-{f.version}-macos-arm64.tar.gz" in cli.logged


def test_build_free_threaded(cli):
    # Recent python on macos: zstd is required, libs that ./configure can't find via pkg-config there are spelled out
    cli.run("-n", "-tmacos-arm64", "build", "3.14.4t", "-mreadline,tkinter")
    assert cli.succeeded
    assert " --enable-aqua=yes" in cli.logged  # tk on macos
    assert "zstd         1.6.0    static*  [auto-selected] Required for 3.14 and up" in cli.logged
    assert " --disable-gil" in cli.logged
    assert "env LIBMPDEC_LIBS=build/deps/lib/libmpdec.a" in cli.logged
    assert "env LIBREADLINE_LIBS=-Lbuild/deps/lib -lreadline -lncursesw" in cli.logged
    assert "env LIBZSTD_LIBS=build/deps/lib/libzstd.a" in cli.logged
    assert "Would tar build/ppp-marker/3.14.4t -> dist/cpython-3.14.4t-macos-arm64.tar.gz" in cli.logged


SAMPLE_SYS_CONF = """
# sys config
build_time_vars = {'a': '',
 'b': '/ppp-marker/3.9.7/bin',
 'c': '/ppp-marker/3.9.7 /ppp-marker/3.9.7/lib '
}
"""

SAMPLE_SYS_CONF_REL = """
# sys config
prefix = __file__.rpartition('/')[0].rpartition('/')[0].rpartition('/')[0]
build_time_vars = {'a': '',
 'b': f'{prefix}/bin',
 'c': f'{prefix} {prefix}/lib '
}
"""

EXPECTED_EXTERNALLY_MANAGED = """
[externally-managed]
error = Global pip installations are not allowed
\tPlease use a virtual environment
"""


def _setup_exes(bin_folder):
    runez.ensure_folder(bin_folder, clean=True, logger=None)
    runez.touch(bin_folder / "foo-python", logger=None)
    runez.touch(bin_folder / "pip3.9", logger=None)
    runez.symlink(bin_folder / "foo-python", bin_folder / "python3", logger=None)  # Simulate a funky symlink, to test edge cases
    runez.write(bin_folder / "some-exe", "#!.../bin/python3\nhello", logger=None)
    runez.write(bin_folder / "some-exe2", "#!/bin/sh\nhello", logger=None)
    runez.write(bin_folder / "some-exe3", b"\xe4", logger=None)  # Non-unicode char to trigger edge case
    runez.make_executable(bin_folder / "some-exe", logger=None)
    runez.make_executable(bin_folder / "some-exe2", logger=None)
    runez.make_executable(bin_folder / "some-exe3", logger=None)


def test_finalization(cli, monkeypatch):
    f = PPG.get_folders(version="3.9.7")
    dummy_tarball(f, f"Python-{f.version}.tar.xz")
    dummy_tarball(f, "bzip2-1.0.8.tar.gz")
    bin_folder = f.resolved_destdir("bin")
    lib = f.resolved_destdir(f"lib/python{f.mm}")
    sys_cfg = lib / "_sysconfigdata__.py"

    runez.touch(f.components / "cpython/README", logger=None)
    runez.write(sys_cfg, SAMPLE_SYS_CONF.strip())

    # Create some files to be groomed by CPython
    runez.touch(lib.parent / "idle_test/foo", logger=None)
    runez.touch(lib.parent / "__phello__.foo.py", logger=None)
    runez.touch(lib / "site-packages/pip", logger=None)
    _setup_exes(bin_folder)
    runez.touch(lib / "config-3.9/libpython3.9.a", logger=None)
    pkgconfig = f.resolved_destdir("lib/pkgconfig")
    runez.write(pkgconfig / "python3.pc", f"prefix=/ppp-marker/{f.version}\n", logger=None)

    monkeypatch.setenv("PP_X_DEBUG", "direct-finalize")
    monkeypatch.setenv("SOME_ENV", "some-env-value")
    with patch("runez.run", return_value=runez.program.RunResult(code=0)):
        # Dryrun on an existing build: reports what finalization would change, without touching anything
        cli.run("-n", "-tlinux-x86_64", "-c", cli.tests_path("sample-config1.yml"), "build", f.version, "-mbzip2")
        assert cli.succeeded
        assert f"Would auto-correct shebang for {bin_folder}/some-exe" in cli.logged
        assert f"Would apply patch: prefix=/ppp-marker/{f.version} -> prefix=${{pcfiledir}}/../.. in {pkgconfig}/python3.pc" in cli.logged
        assert list(runez.readlines(bin_folder / "some-exe")) == ["#!.../bin/python3", "hello"]
        assert list(runez.readlines(pkgconfig / "python3.pc")) == [f"prefix=/ppp-marker/{f.version}"]

        cli.run("-tlinux-x86_64", "-c", cli.tests_path("sample-config1.yml"), "build", f.version, "-mbzip2")
        assert cli.succeeded
        manifest = list(runez.readlines(f"build/ppp-marker/{f.version}/.manifest.yml"))
        assert "  some_env: some-env-value" in manifest
        assert "selected: bzip2" in cli.logged
        assert "Pass 1: Cleaned 1 build artifact (0 B): idle_test" in cli.logged
        assert f"PEP 668: Cleaned 2 build artifacts (0 B): pip pip{f.mm}" in cli.logged
        assert f"Symlink {bin_folder}/foo-python <- {bin_folder}/python" in cli.logged
        assert f"Symlink {bin_folder}/pip{f.mm} <- {bin_folder}/pip" in cli.logged
        assert f"Auto-corrected shebang for {bin_folder}/some-exe" in cli.logged
        assert f"Symlink {lib}/config-3.9/libpython3.9.a <- {lib.parent}/libpython3.9.a" in cli.logged
        assert f"Patched prefix=/ppp-marker/{f.version} -> prefix=${{pcfiledir}}/../.. in {pkgconfig}/python3.pc" in cli.logged

    assert list(runez.readlines(pkgconfig / "python3.pc")) == ["prefix=${pcfiledir}/../.."]

    transformed = "\n".join(runez.readlines(sys_cfg))
    assert transformed.strip() == SAMPLE_SYS_CONF_REL.strip()

    expected = ["#!/bin/sh", '"exec" "$(dirname $0)/foo-python" "$0" "$@"', "# -*- coding: utf-8 -*-", "hello"]
    assert list(runez.readlines(bin_folder / "some-exe")) == expected
    assert list(runez.readlines(bin_folder / "some-exe2")) == ["#!/bin/sh", "hello"]
    assert runez.basename(bin_folder / "python", follow=True) == "foo-python"

    assert (lib / "EXTERNALLY-MANAGED").read_text().strip() == EXPECTED_EXTERNALLY_MANAGED.strip()

    _setup_exes(f.destdir / "opt/foo/bin")
    runez.touch(f.destdir / "opt/foo/lib/python3.9/site-packages/pip", logger=None)
    with patch("runez.run", return_value=runez.program.RunResult(code=0)):
        cli.run("-tmacos-arm64", "-c", cli.tests_path("sample-config1.yml"), "build", f.version, "--prefix", "/opt/foo", "-mbzip2")
        assert cli.succeeded
        assert f"Deleted build/opt/foo/bin/pip{f.mm}" in cli.logged
        assert f"PEP 668: Cleaned 2 build artifacts (0 B): pip pip{f.mm}" in cli.logged
        # bin/ exes remain unchanged with --prefix
        assert list(runez.readlines(f.destdir / "opt/foo/bin/some-exe")) == ["#!.../bin/python3", "hello"]


SAMPLE_MAKEFILE = """
CC=\t\tgcc -pthread
CXX=\t\t{cxx}
LDSHARED=\t$(CC) -shared
LDCXXSHARED=\t$(CXX) -shared
"""


def test_groom_makefile_compilers(temp_folder, logged, monkeypatch):
    PPG.grab_config(target="linux-x86_64")
    python_builder = BuildSetup(required_python_spec("3.14.6")).python_builder
    assert isinstance(python_builder, Cpython)
    python_builder.groom_makefile_compilers()  # No Makefile yet (dryrun mode): no-op
    assert not logged

    # Since 3.14.6, ./configure records the absolute path of the C++ compiler found on PATH (here: a ccache masquerade folder)
    wrapper = os.path.abspath("ccache/g++")
    runez.write(wrapper, "#!/bin/sh\n", logger=None)
    os.chmod(wrapper, 0o755)
    monkeypatch.setenv("PATH", os.path.dirname(wrapper))
    monkeypatch.delenv("CXX", raising=False)
    for path in ("Makefile.pre", "Makefile"):
        runez.write(path, SAMPLE_MAKEFILE.format(cxx=f"{wrapper} -pthread"), logger=None)

    python_builder.groom_makefile_compilers()
    for path in ("Makefile.pre", "Makefile"):
        assert list(runez.readlines(path))[2] == "CXX=\t\tg++ -pthread"  # Bare name, compilation still uses the same g++ via PATH

    logged.pop()
    python_builder.groom_makefile_compilers()  # Already bare: no-op
    assert not logged

    # A CXX that is not the one found on PATH is left as-is (as is a CXX explicitly provided by the user)
    runez.write("Makefile", SAMPLE_MAKEFILE.format(cxx="/usr/bin/g++"), logger=None)
    python_builder.groom_makefile_compilers()
    assert list(runez.readlines("Makefile"))[2] == "CXX=\t\t/usr/bin/g++"

    # A compiler wrapper explicitly provided by the user ends up in sysconfig, with a warning
    monkeypatch.setenv("CXX", wrapper)
    runez.write("Makefile", SAMPLE_MAKEFILE.format(cxx=wrapper), logger=None)
    python_builder.groom_makefile_compilers()
    assert f"sysconfig will record compiler wrapper 'CXX={wrapper}'" in logged.pop()
    assert list(runez.readlines("Makefile"))[2] == f"CXX=\t\t{wrapper}"  # User provided CXX is not modified


def test_path_homebrew(cli, monkeypatch):
    monkeypatch.setenv("PATH", "/opt/homebrew/bin:/usr/local/bin:/opt/homebrew/sbin")
    cli.run("-n", "-tmacos-arm64", "build", "3.14.4", "-mxz")
    assert cli.succeeded
    assert "Removed /opt/homebrew mentions from PATH" in cli.logged
    # Folder where external modules install their binaries is still first in PATH, followed by the /usr/bin:/bin fallback
    assert "env PATH=build/deps/bin:/usr/local/bin:/usr/bin:/bin\n" in cli.logged

    runez.write("pp.yml", "allow-homebrew: true", logger=None)
    cli.run("-n", "-tmacos-arm64", "-cpp.yml", "build", "3.14.4", "-mxz")
    assert cli.succeeded
    assert "Removed /opt/homebrew" not in cli.logged
    assert "env PATH=build/deps/bin:/opt/homebrew/bin:/usr/local/bin:/opt/homebrew/sbin:/usr/bin:/bin\n" in cli.logged
