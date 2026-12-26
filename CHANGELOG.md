# Changelog

## Unreleased

### Added

- There's now a [user guide](https://codrsquad.github.io/portable-python/): how to build, check and
  configure a Python, with all commands and settings

### Changed

- The README is shorter, and in markdown. What it had on commands, settings and use from Python is in
  the guide

## v2.3.1

### Fixed

- linux: `_zstd` could fail to import (`undefined symbol: ZSTD_defaultCLevel`) when the build host has
  an older libzstd: zstd is now built static-only, as mpdecimal is, so that `_zstd` doesn't link against
  (and load at runtime) the host's `libzstd.so.1`
- linux: zstd and mpdecimal were reported as broken without their debian dev package (`libzstd-dev`,
  `libmpdec-dev`), even though they compile from source without it (they were auto-selected for 3.14+,
  then failed the build report)

## v2.3.0

### Added

- At the end of a build, the python modules relying on external modules are imported and smoke tested in
  the built python: the build fails if one that the build compiled (or listed in the new
  `cpython-required-modules` setting) is absent, broken, or reports another library version than the one
  compiled. Modules relying on libraries found on the build host are reported with a warning. See
  [module checks](docs/module-checks.md)
- `inspect` smoke tests modules as well, and marks them in its report: ✅ passed, ❌ failed (module
  imports, but is broken), ⚠️ reports another library version than the one compiled. For a python built
  by portable-python, it fails if a module relying on an external module that was compiled (or a
  required module) is not working, as recorded in its `.manifest.yml`
- `.manifest.yml` records compiled sub-modules (such as `ncurses`, with `readline`) in `static`, and the
  new `required-modules`

### Changed

- macOS: `isolate-usr-local` defaults to `auto`, which now masks `/usr/local` only when Homebrew is
  installed there (`/usr/local/bin/brew`), instead of looking for specific headers. Use
  `isolate-usr-local: none` to turn isolation off

### Fixed

- On macOS with `/opt/homebrew` on `PATH`, removing it from the `PATH` used to compile modules also
  dropped the folder where already compiled modules install their binaries (`deps/bin`), and the
  `/usr/bin:/bin` fallback

## v2.2.0

### Fixed

- `sysconfig` refers to the C++ compiler by name (`CXX`, `LDCXXSHARED`), as it does for the C compiler,
  instead of by the build host path where `./configure` found it. Since python 3.14.6, that path could
  be a build-host-only wrapper such as `/usr/lib/ccache/g++`, making C++ extension builds fail on hosts
  without it. A compiler wrapper (`ccache`, `sccache`, `distcc`) explicitly configured into `sysconfig`
  is reported with a warning.

### Bundled components

| Component | Version | Why |
|-----------|---------|-----|
| OpenSSL | 3.5.9 → 3.5.10 | Security patch release, staying on the 3.5 LTS line |
| libffi | 3.8.0 → 3.8.2 | Patch releases with security fixes |
| xz | 5.8.4 → 5.8.5 | Security fixes |
| SQLite | 3.53.4 → 3.54.1 | New line, now past its `.0` |
| zlib | 1.3.2 → 1.4 | Several CVE fixes, breaking changes affect CMake/MSVC/Cygwin builds only |
| zstd | 1.5.7 → 1.6.0 | CVE fix release, "highly recommended" upstream |

These match [python-build-standalone](https://github.com/astral-sh/python-build-standalone)'s current
choices, including the move to the zlib 1.4 and zstd 1.6.0 lines, except xz (5.8.5 is a security release
newer than theirs). Every other component was re-checked against upstream: already current, or
deliberately held back (see the `version` property comments).

### Changed

- Library use: `ModuleBuilder.version` is now always a `Version` (external modules used to report a
  `str`)

_Also: refreshed the dependency lock, bumped `astral-sh/setup-uv` in CI._

## v2.1.0

- portable-python's code is now checked by multiple type checkers on every change
- Bumped OpenSSL to 3.5.9, SQLite to 3.53.4, xz to 5.8.4, libffi to 3.8.0 and gettext-tiny to 0.3.3;
  re-checked every other component against upstream (all already current, or deliberately held back —
  see the `version` property comments).
- Bug fixes:
    - Python 3.15 builds silently lacked `_decimal` (cpython no longer falls back to its bundled
      libmpdec), `mpdec` is now auto-selected for 3.14+ (3.14 otherwise uses its deprecated bundled
      libmpdec 2.5.1)
    - With `cpython-use-github: true`, a failed GitHub API call (e.g. rate limiting) crashed with a
      stack trace
    - A build where `bin/python` could not be found crashed (instead of reporting it) when
      `cpython-validate-script` or `cpython-additional-packages` was configured
    - Clearer error messages when the latest python version can't be determined, or a python family
      isn't supported
    - A `{module}-configure` setting with several options was passed to `./configure` as one single
      argument
    - Dry-run (`-n`) could modify files of an existing build (source patches, shebangs, permissions), a
      configured patch on a missing file is now reported
- Library use: `BuildSetup()` now takes a `PythonSpec`, get one via
  `required_python_spec("cpython:3.13.2")` (which validates it, `None` means latest)
- Tests cover more edge cases

## v2.0.2

- Corrected `readline` static linking

## v2.0.1

- Bumped the bundled components (OpenSSL, SQLite, Tcl/Tk, …) to current versions.
- Refreshed dependencies and modernized CI (now on uv / tox-uv, with updated GitHub Actions).
- Added an OKF documentation bundle under `docs/` (the old top-level docs folded into it).
