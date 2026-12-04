---
type: Configuration
title: portable-python.yml
description: The YAML configuration file controlling folders, module selection, configure flags, cleanup, and per-module overrides — with platform-specific sections.
tags: [configuration, yaml, config]
timestamp: 2026-12-03T00:00:00Z
---

# portable-python.yml

portable-python is configured via a YAML file — by default `portable-python.yml` in the current directory, overridable with `--config`. The built-in `DEFAULT_CONFIG` (in `config.py`) supplies defaults; user files layer on top and may `include:` other files. Values are read through [`Config.get_value()`](/architecture/config.md).

# Schema

## Top-level keys

| Key | Type | Purpose |
|-----|------|---------|
| `folders` | map | Build path templates (see below). |
| `ext` | string | Output archive extension (`gz` default; `zip` on windows). |
| `cpython-modules` | CSV/list | Which [external modules](/modules/index.md) to auto-select. |
| `cpython-configure` | list | Extra `./configure` args (default: `--enable-optimizations`, `--with-lto`, `--with-ensurepip=upgrade`). |
| `cpython-clean-1st-pass` | list | Files removed before byte-compiling (~94 MB: tests, idle, 2to3). |
| `cpython-clean-2nd-pass` | list | Pycaches pruned after byte-compiling (~1.8 MB). |
| `cpython-compile-all` | bool | Whether to byte-compile the stdlib. |
| `cpython-additional-packages` | list | Extra pip packages to install into the build. |
| `cpython-use-github` | bool | Fetch the available version list from GitHub tags instead of python.org. |
| `cpython-clean` | list | Extra globs removed in the second cleanup pass, along with `cpython-clean-2nd-pass`. |
| `cpython-symlink` | list | Files to ensure exist in the install (default: `bin/python`), symlinked to the matching main file (eg: `bin/python3.14`). |
| `cpython-validate-script` | path | Python script run with the freshly built python before packaging, the build fails if it fails. Relative to the config file that sets it. |
| `cpython-required-modules` | CSV/list | Python modules that must import and pass their smoke test, whatever their outcome (see [module checks](/concepts/module-checks.md)). |
| `cpython-check-venvs` | string | Check that the built python can create a venv: `venv` (default), `copies` (`--copies` venv), `all` (both), or `""` to skip. |
| `cpython-pep668-externally-managed` | map | Mark the install as [externally managed](https://peps.python.org/pep-0668/): its keys are written to `EXTERNALLY-MANAGED` (an `Error` key is required), and `bin/pip*` are removed. |
| `allowed-system-libs` | regex | Opt-in: fail a portable build (no `--prefix`, no `--enable-shared`) if its `.so` files link a system library whose path doesn't match. Also used by `inspect` (unless `--prefix`). |
| `isolate-usr-local` | string | macOS: keep the build from picking up libraries in `/usr/local`: `auto` (default, masks `/usr/local` if Homebrew is installed there), `mount-shadow`, `gettext-tiny` or `none`, see [folder masking](/concepts/folder-masking.md). |
| `env` | map | Extra env vars set while compiling every module (eg: `MACOSX_DEPLOYMENT_TARGET`, `13` by default on macOS). Env vars computed by portable-python itself (eg: `PATH`, `LDFLAGS`) take precedence. |
| `manifest` | map | Files written into the install, see below. |
| `compiled-by` | string | Recorded as `compiled-by` in the build-info manifest (default: portable-python's PyPI URL). The `PP_ORIGIN` env var takes precedence. |
| `include` | path | Layer another config file (a leading `+` puts it in front). |
| `allow-homebrew` | bool | Keep `/opt/homebrew` folders in the `PATH` used to compile modules (removed by default, to reduce the chances of linking against homebrew libraries on macOS). |

## `folders`

All support path templates: `{build}`, `{family}`, `{version}`, `{abi_suffix}`.

| Key | Default | Role |
|-----|---------|------|
| `build` | `build` | Root build folder. |
| `destdir` | `{build}` | `make install` DESTDIR. |
| `dist` | `dist` | Final tarball folder. |
| `logs` | `{build}/logs` | Per-component logs. |
| `sources` | `build/sources` | Downloaded tarball cache. |
| `ppp-marker` | `/ppp-marker/{version}{abi_suffix}` | The [ppp-marker](/concepts/ppp-marker.md) placeholder install prefix. |

See [build layout](/concepts/build-layout.md) for how these map onto disk.

## Per-module keys

Replace `{module}` with the lowercased module name (e.g. `openssl`):

| Key | Purpose |
|-----|---------|
| `{module}-version` | Version to build. |
| `{module}-url` | Source URL (`$version` is substituted; may carry a `#sha256=…` fragment, verified on download). |
| `{module}-src-suffix` | Archive extension when the URL lacks one. |
| `{module}-configure` | **Replace** the default configure args (space-separated, shell-style quoting; `$lib_dir` and `$lib64_dir` substituted). |
| `{module}-http-headers` | Headers for the download (env vars expanded). |
| `{module}-patches` | Source patches to apply before compiling. |
| `{module}-debian` | Debian package name for dependency detection. |

The `cpython-clean*` globs can also be given per platform, with a `-{platform}` suffix (eg: `cpython-clean-1st-pass-linux`), applied in addition to the generic ones.

## `manifest`

Files written in the install folder (relative paths), set a key to `""` to not write that file (a key with no value means: use the default).

| Key | Default | Content |
|-----|---------|---------|
| `build-info` | `.manifest.yml` | How the build was done: cpython version and source, compiled external modules (`static`, with their versions, sub-modules included), `required-modules`, `./configure` args, compilation info (date, host, `compiled-by`), and `additional-info`. Used by [`inspect`](/cli/inspect.md) to check modules strictly. |
| `inspection-report` | `.inspection-report.yml` | Report of the built python's modules and `.so` files (same as the `inspect` command). |
| `additional-info` | | Map of extra info to record in `build-info`, a value of the form `$NAME` is expanded from env var `NAME`. |

## Platform-specific overrides

Sections named for a platform (`linux`, `macos`, `windows`) override generic keys; the most specific match for `PPG.target` wins. `MACOSX_DEPLOYMENT_TARGET` defaults to `13` (Ventura).

# Examples

```yaml
include: +pp-dev.yml

folders:
  build: "build/{family}-{version}{abi_suffix}"   # keep builds per-version

cpython-modules: libffi zlib xz bzip2 openssl uuid sqlite

# Override a dependency version and source
libffi-version: 3.3
openssl-url: https://my-openssl-mirror/openssl-$version.tar.gz
openssl-http-headers:
  - Authorization: Bearer ${GITHUB_TOKEN}

# Per-platform configure args
macos:
  openssl-configure: --with-terminfo-dirs=/usr/share/terminfo

manifest:
  additional-info:
    support: python-team@example.com
    build-url: $BUILD_URL

cpython-validate-script: validate.py   # Next to this config file
cpython-pep668-externally-managed:
  Error: Global pip installations are not allowed, please use a virtual environment.

linux:
  allowed-system-libs: "(/usr)?/lib/.*"
```
