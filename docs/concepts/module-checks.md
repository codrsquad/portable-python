---
type: Concept
title: Module Checks
description: After a build, the python modules relying on external modules are imported and smoke tested in the freshly built python, strictly for what the build was asked to provide, with a warning for the rest.
tags: [concept, validation, modules, finalize]
timestamp: 2026-12-03T00:00:00Z
---

# Module Checks

A C extension that fails to build or link doesn't fail the CPython build: `make` only mentions it in its output (such as "could not be imported"), and the module is silently missing from the result. To catch this, at the end of each build (during [`Cpython`](/architecture/cpython.md) finalization), the python modules relying on [external modules](/modules/index.md) are imported and smoke tested in the freshly built python.

## What is checked, and how strictly

Each external module declares which python modules rely on it, via its `m_provides` attribute (for example `openssl` provides `_ssl _hashlib`, `xz` provides `_lzma`). How strictly they're checked depends on how the build provided that external module (its outcome, as shown by [`build-report`](/cli/build-report.md)):

| Outcome | Meaning | Check |
|---------|---------|-------|
| `static` | Compiled by this build (selected, or auto-selected) | **Strict**: the build fails if the module is absent, broken, or reports a different library version than the one compiled |
| `shared` | Found on the build host ([telltale](/concepts/telltale-detection.md) present) | **Warning** only: a header on the build host doesn't guarantee that CPython's `./configure` can use the library (for example, the macOS SDK has `tk.h`, but `_tkinter` doesn't get built with it) |
| `absent` | Neither | Not checked |

Sub-modules (such as `ncurses`, under `readline`) share the outcome of their parent.

Python modules listed in the `cpython-required-modules` [config](/configuration/portable-python-yml.md) setting are checked strictly as well, whatever their outcome. This lets a build state what it can't do without (for example `_uuid` or `readline`), even when provided by the build host.

## What a check does

For each checked module, inside the built python:

- **Import** the module.
- **Smoke test** it, beyond importing: for example a compression round-trip for `zlib` / `_lzma` / `_bz2` / `_zstd`, `ssl.create_default_context()`, an in-memory `sqlite3` query, a `ctypes` callback (exercising libffi), a `dbm` write and read, a Tcl expression for `_tkinter`. Modules without a smoke test (such as `readline`, `_curses`, which need a terminal) are checked via import only. The smoke tests are in `SMOKE_TESTS` in `external/_inspect.py`.
- **Version**, for statically compiled modules that report the version of their C library (such as `_ssl`'s `OPENSSL_VERSION`): it must match the compiled version. A mismatch means the module got linked against another copy of the library (for example one from the build host).

## With `inspect`

The [`inspect`](/cli/inspect.md) command runs the same smoke tests on any python installation, and marks each module in its report: ✅ smoke test passed, ❌ failed (module imports, but is broken), no marker when the module has no smoke test (or is absent).

When the inspected python was built by portable-python (it has a build-info [manifest](/configuration/portable-python-yml.md), `.manifest.yml` by default), `inspect` knows which external modules were compiled (the `static` entry of the manifest): modules relying on them are checked strictly, as during the build, and make `inspect` fail if they're not working. Other modules are only reported. Versions of sub-modules (such as `ncurses`) are not recorded in the manifest, their modules are checked without version comparison.
