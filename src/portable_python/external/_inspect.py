import json
import os
import re
import shutil
import sys
import sysconfig
import tempfile

RX_VERSION = re.compile(r"\d\.\d")
INSIGHTS = {
    "_curses": "ncurses_version",
    "_decimal": "__libmpdec_version__",
    "_gdbm": "_GDBM_VERSION",
    "_tkinter": "TCL_VERSION TK_VERSION",
    "_sqlite3": "sqlite_version version",
    "_ssl": "OPENSSL_VERSION",
    "_zstd": "zstd_version",
    "dbm.gnu": "_GDBM_VERSION",
    "ensurepip": "_PIP_VERSION",
    "pyexpat": "version_info",
    "readline": "_READLINE_LIBRARY_VERSION",
    "tkinter": "TclVersion TkVersion",
    "zlib": "ZLIB_VERSION ZLIB_RUNTIME_VERSION",
}


SAMPLE_DATA = b"portable-python " * 32


def expect(condition, message):
    if not condition:
        raise RuntimeError(message)


def check_compression(module_name):
    def check(pymodule):
        mod = __import__(module_name, fromlist=["_"])
        expect(mod.decompress(mod.compress(SAMPLE_DATA)) == SAMPLE_DATA, "round-trip mismatch")

    return check


def check_ctypes(pymodule):
    import ctypes

    callback = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_int)(lambda x: x + 1)  # Exercises libffi closures
    expect(callback(41) == 42, "ctypes callback returned a wrong value")


def check_dbm(pymodule):
    folder = tempfile.mkdtemp()
    try:
        db = pymodule.open(os.path.join(folder, "db"), "c")
        db[b"key"] = b"value"
        expect(db[b"key"] == b"value", "wrong value read back")
        db.close()

    finally:
        shutil.rmtree(folder)


def check_decimal(pymodule):
    import decimal

    expect(decimal.Decimal("1.1") + decimal.Decimal("2.2") == decimal.Decimal("3.3"), "wrong sum")


def check_hashlib(pymodule):
    expect(pymodule.new("sha256", SAMPLE_DATA).hexdigest(), "empty sha256 digest")


def check_pyexpat(pymodule):
    pymodule.ParserCreate().Parse(b"<a/>", True)


def check_sqlite(pymodule):
    import sqlite3

    expect(sqlite3.connect(":memory:").execute("select 1").fetchone() == (1,), "wrong query result")


def check_ssl(pymodule):
    import ssl

    ssl.create_default_context()


def check_tkinter(pymodule):
    import tkinter

    expect(tkinter.Tcl().eval("expr {1 + 1}") == "2", "wrong tcl result")


def check_uuid(pymodule):
    expect(pymodule.generate_time_safe(), "no uuid generated")


# Quick check that a module effectively works (beyond importing it), modules not listed here are checked via import only
SMOKE_TESTS = {
    "_bz2": check_compression("bz2"),
    "_ctypes": check_ctypes,
    "_dbm": check_dbm,
    "_decimal": check_decimal,
    "_gdbm": check_dbm,
    "_hashlib": check_hashlib,
    "_lzma": check_compression("lzma"),
    "_sqlite3": check_sqlite,
    "_ssl": check_ssl,
    "_tkinter": check_tkinter,
    "_uuid": check_uuid,
    "_zstd": check_compression("compression.zstd"),
    "pyexpat": check_pyexpat,
    "tkinter": check_tkinter,
    "zlib": check_compression("zlib"),
}


def get_version(text):
    if text:
        if isinstance(text, bytes):
            text = text.decode("utf-8")

        elif isinstance(text, tuple):
            text = ".".join(str(x) for x in text)

        else:
            text = str(text)

        if text and RX_VERSION.search(text):
            return text.splitlines()[0]


def pymodule_version_info(key, value, pymodule):
    version = get_version(value)
    if version:
        result = {"version_field": key, "version": version}
        if hasattr(pymodule, "__file__"):
            result["path"] = pymodule.__file__

        return result


def pymodule_info(module_name, pymodule):
    fields = INSIGHTS.get(module_name)
    fields = fields.split() if fields else ["__version__", "version", "VERSION"]
    for f in fields:
        v = pymodule_version_info(f, getattr(pymodule, f, None), pymodule)
        if v:
            return v

    if hasattr(pymodule, "__file__"):
        return {"path": pymodule.__file__}

    if hasattr(pymodule, "__spec__"):
        v = getattr(pymodule.__spec__, "origin", None)
        if v == "built-in":
            return {"version": v}

    return {"note": str(dir(pymodule))}


def module_report(module_name):
    try:
        pymodule = __import__(module_name)
        result = pymodule_info(module_name, pymodule)

    except Exception as e:
        note = str(e)
        if "No module named" in note:
            return {"version": "*absent*"}

        return {"version": "*absent*", "note": note}

    smoke_test = SMOKE_TESTS.get(module_name)
    if smoke_test:
        try:
            smoke_test(pymodule)
            result["smoke"] = "passed"

        except Exception as e:
            result["smoke"] = "failed"
            result["problem"] = "%s: %s" % (e.__class__.__name__, e)

    return result


def get_srcdir():
    srcdir = sysconfig.get_config_var("srcdir")
    if not srcdir or len(srcdir) < 3:
        srcdir = sysconfig.get_config_var("DESTSHARED")  # edge case: py2 reports an odd '.' as srcdir

    return srcdir


def get_simplified_dirs(path):
    result = []
    if path:
        path = os.path.dirname(path)
        result.append(path)
        if path.startswith("/private"):
            result.append(path[8:])  # whoever compiled didn't use realpath(tmp)

        elif not path.startswith("/tmp"):  # noqa: S108, just simplifying path representation
            result.append(os.path.dirname(result[0]))

    return result


def main(arg):
    if arg == "sysconfig":
        marker = "$^"
        simplified_dirs = get_simplified_dirs(sysconfig.get_config_var("abs_builddir"))
        if simplified_dirs:
            print("# '%s' is original abs_builddir:" % marker)
            print("%s: %s\n" % (marker, simplified_dirs[0]))

        for k, v in sorted(sysconfig.get_config_vars().items()):
            for sp in simplified_dirs:
                v = str(v).replace(sp, marker)

            print("%s: %s" % (k, v))

        return

    if arg and not arg.startswith("-"):
        names = arg.split(",")
        if "pip" in names:
            # Ensure pip is last, because it tampers with setuptools module
            names.remove("pip")
            names.append("pip")

        report = dict((k, module_report(k)) for k in names)  # noqa: C402, works on py2 as well (can inspect py2)
        report = {"report": report, "srcdir": get_srcdir(), "prefix": sysconfig.get_config_var("prefix")}
        print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "")
