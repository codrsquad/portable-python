from typing import cast
from unittest.mock import Mock, patch

import pytest
import runez

from portable_python import BuildSetup, LinkerOutcome, required_python_spec
from portable_python.cpython import Cpython, ModuleExpectation
from portable_python.external import _inspect
from portable_python.inspector import ModuleInfo, PythonInspector
from portable_python.versions import PPG


def module_info(name, **payload):
    return ModuleInfo(cast("PythonInspector", None), name, payload)


def python_builder(modules=None) -> Cpython:
    python_builder = BuildSetup(required_python_spec("3.14.6"), modules=modules).python_builder
    assert isinstance(python_builder, Cpython)
    return python_builder


def test_versions_match():
    assert ModuleExpectation.versions_match("3.5.10", "OpenSSL 3.5.10 1 Dec 2026")
    assert ModuleExpectation.versions_match("1.1.1w", "OpenSSL 1.1.1w  11 Sep 2023")
    assert ModuleExpectation.versions_match("8.6.18", "8.6")  # tcl reports major.minor only
    assert ModuleExpectation.versions_match("1.26", "1.26.0")  # gdbm reports a tuple
    assert ModuleExpectation.versions_match("6.6", "6.6.20251230")  # ncurses patch level is a date
    assert ModuleExpectation.versions_match("1.0", "no version here")  # Nothing to compare
    assert not ModuleExpectation.versions_match("3.5.10", "OpenSSL 3.5.1 1 Jul 2025")
    assert not ModuleExpectation.versions_match("1.4", "1.2.12")


def test_expectations(temp_folder):
    # macos: outcome of selected modules does not depend on what is installed on the host running the tests
    runez.write("pp.yml", "cpython-required-modules: _uuid, pyexpat", logger=None)
    PPG.grab_config("pp.yml", target="macos-arm64")
    expectations = python_builder("readline").module_expectations()

    ssl = expectations["_ssl"]
    assert ssl.is_strict
    assert str(ssl) == "_ssl (openssl:3.5.10 static)"
    assert expectations["_hashlib"].is_strict
    assert str(expectations["_curses"]) == "_curses (ncurses:6.6 static)"  # Sub-module shares the outcome of its parent
    assert expectations["_zstd"].is_strict  # Auto-selected for 3.14+ (as is mpdec)
    assert expectations["_decimal"].is_strict
    assert expectations["_ssl"].is_strict  # Auto-selected on macos

    # Explicitly required modules must work, regardless of how they're provided
    assert expectations["_uuid"].is_strict
    assert str(expectations["pyexpat"]) == "pyexpat (required)"

    assert ssl.problem(None) == "absent"
    assert ssl.problem(module_info("_ssl", version="*absent*", note="libssl.so: not found")) == "absent (libssl.so: not found)"
    assert ssl.problem(module_info("_ssl", version="OpenSSL 3.5.10 1 Dec 2026", version_field="OPENSSL_VERSION")) is None
    info = module_info("_ssl", version="OpenSSL 3.0.2 15 Mar 2022", version_field="OPENSSL_VERSION")
    assert ssl.problem(info) == "reports version 'OpenSSL 3.0.2 15 Mar 2022', instead of compiled 3.5.10"
    info = module_info("_ssl", version="OpenSSL 3.5.10 1 Dec 2026", version_field="OPENSSL_VERSION", problem="SSLError: oops")
    assert ssl.problem(info) == "broken: SSLError: oops"

    # Generic version fields are not the version of the underlying C library
    assert expectations["_hashlib"].problem(module_info("_hashlib", version="1.0", version_field="__version__")) is None


def test_check_modules(temp_folder, logged):
    PPG.grab_config(target="macos-arm64")
    builder = python_builder("xz")
    lzma = ModuleExpectation("_lzma", "xz", LinkerOutcome.static, "5.8.5")
    shared = ModuleExpectation("_tkinter", "tkinter", LinkerOutcome.shared)
    expectations = {"_lzma": lzma, "_tkinter": shared}
    inspector = Mock(spec=PythonInspector)
    inspector.module_info = {"_lzma": module_info("_lzma", path="_lzma.so"), "_tkinter": module_info("_tkinter", version="*absent*")}
    builder.check_modules(cast("PythonInspector", inspector), expectations)
    assert "Module _tkinter (tkinter shared): absent" in logged.pop()  # Not strict: warning only

    inspector.module_info["_lzma"] = module_info("_lzma", path="_lzma.so", problem="LZMAError: oops")
    with pytest.raises(runez.system.AbortException):
        builder.check_modules(cast("PythonInspector", inspector), expectations)

    assert "Build failed, modules not working as expected:\n  _lzma (xz:5.8.5 static): broken: LZMAError: oops" in logged.pop()

    inspector.module_info = None  # Inspection failed (outside of dryrun mode)
    inspector.output = "exit code: 1"
    with pytest.raises(runez.system.AbortException):
        builder.check_modules(cast("PythonInspector", inspector), expectations)

    assert "Can't check modules, inspection failed: exit code: 1" in logged.pop()


def test_smoke_tests():
    for name in _inspect.SMOKE_TESTS:
        report = _inspect.module_report(name)
        if report.get("version") != "*absent*":  # Not all modules are available in the python running the tests
            assert "problem" not in report, name

    def broken(_):
        _inspect.expect(False, "oops")

    with patch.dict(_inspect.SMOKE_TESTS, {"zlib": broken}):
        assert _inspect.module_report("zlib")["problem"] == "RuntimeError: oops"


SAMPLE_MANIFEST = """
cpython:
  static: openssl:3.5.10 readline:8.3
  version: 3.14.6
"""


def test_manifest_expectations(temp_folder):
    PPG.grab_config(target="macos-arm64")
    assert Cpython.manifest_expectations(None) == {}
    assert Cpython.manifest_expectations(".") == {}  # No manifest: not built by portable-python

    runez.write(".manifest.yml", SAMPLE_MANIFEST, logger=None)
    expectations = Cpython.manifest_expectations(".")
    assert sorted(str(x) for x in expectations.values()) == [
        "_curses (ncurses static)",  # Versions of sub-modules are not recorded in manifest
        "_hashlib (openssl:3.5.10 static)",
        "_ssl (openssl:3.5.10 static)",
        "readline (readline:8.3 static)",
    ]


def test_inspect_strict(cli):
    with patch("portable_python.cpython.Cpython.manifest_expectations") as manifest_expectations:
        manifest_expectations.return_value = {"zlib": ModuleExpectation("zlib", "zlib", LinkerOutcome.static, "0.1")}
        cli.run("inspect", "invoker", "-mzlib")
        assert cli.failed
        assert "Modules not working as expected:\n  zlib (zlib:0.1 static): reports version" in cli.logged

        manifest_expectations.return_value = {"zlib": ModuleExpectation("zlib", "zlib", LinkerOutcome.static)}
        cli.run("inspect", "invoker", "-mzlib")
        assert cli.succeeded
        assert "✅" in cli.logged


def test_smoke_markers():
    assert list(module_info("zlib", version="1.3", smoke="passed").report_rows()) == [("zlib", "✅ 1.3")]
    rows = list(module_info("zlib", version="1.3", smoke="failed", problem="oops").report_rows())
    assert rows == [("zlib", "❌ 1.3 broken: oops")]
    assert list(module_info("pip", version="26.0").report_rows()) == [("pip", "   26.0")]  # No smoke test
