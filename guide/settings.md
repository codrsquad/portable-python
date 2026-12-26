# Settings

All settings go in a YAML file: `portable-python.yml` in the current folder, or the one given with
`--config`. All are optional. [Write your config](config.md) shows the common ones at work.

## Which value wins

- **A value for your platform wins**: put settings under `macos` or `linux`, and possibly under
    `arm64` or `x86_64` within them.
- **Your value replaces the default one**, lists included. The defaults are in
    [config.py](https://github.com/codrsquad/portable-python/blob/main/src/portable_python/config.py),
    `portable-python diagnostics` shows the settings in use.

```yaml
ext: gz
macos:
  ext: xz          # On all Macs
  arm64:
    ext: bz2       # On Apple silicon only
```

## General

| Setting | Default | What it does |
| --- | --- | --- |
| `include` | | Read this file too, its settings come after those of the current file. With a `+` in front of it (`+local.yml`), they win instead. Ignored if the file doesn't exist |
| `ext` | `gz` | Format of the archive: `gz`, `xz`, `bz2`, `tar` or `zip` |
| `env` | on macOS, `MACOSX_DEPLOYMENT_TARGET: 13` | Environment variables for all that gets compiled. Yours replace the default one: repeat it if you need it. Those that portable-python sets itself, such as `PATH`, can't be changed |
| `compiled-by` | PyPI page of portable-python | Who built it, recorded in the manifest. The `PP_ORIGIN` environment variable wins over it |
| `allowed-system-libs` | | A regex. The build fails if a python module uses a system library with a path that doesn't match. Not applied with `--prefix` or `--enable-shared` |

`MACOSX_DEPLOYMENT_TARGET` is the oldest macOS that the result works on.

## CPython

| Setting | Default | What it does |
| --- | --- | --- |
| `cpython-modules` | | [Modules to compile](modules.md), such as `openssl sqlite`. Also takes `all` and `none` |
| `cpython-required-modules` | | Python modules that must work in the result, such as `_uuid readline`. The build fails if one doesn't |
| `cpython-configure` | `--enable-optimizations`, `--with-lto`, `--with-ensurepip=upgrade` | List of options for CPython's `./configure`. portable-python adds those it needs |
| `cpython-additional-packages` | | List of packages to install with `pip` in the result |
| `cpython-validate-script` | | Python script to run with the result. The build fails if it does. The path is relative to the config file |
| `cpython-check-venvs` | `venv` | Check that the result can create virtual environments: `venv`, `copies` (with `--copies`), `all` for both, or `""` for none |
| `cpython-symlink` | `bin/python` | Links to create if they're missing, here to `bin/python3` or `bin/python3.15` |
| `cpython-compile-all` | `true` | Compile the standard library to `.pyc` files |
| `cpython-pep668-externally-managed` | | [Forbid `pip install`](config.md#forbid-pip-install) in the result. A map that must have an `Error` message |
| `cpython-use-github` | `false` | Get the sources and the list of versions from GitHub, rather than from python.org. Wins over `cpython-url` |

### Files to remove

These are lists of patterns, such as `tests/` for folders, `lib/*/config-*/` or `bin/idle3*`.

| Setting | Default | When |
| --- | --- | --- |
| `cpython-clean-1st-pass` | Tests, `idle` and `2to3`, about 94 MB | Before compiling to `.pyc` files |
| `cpython-clean-2nd-pass` | `.pyc` files that are rarely used, about 2 MB | At the end |
| `cpython-clean` | | At the end. Use this one to remove more, and keep the defaults |

Add `-linux` or `-macos` to a name to remove more on that platform only: `cpython-clean-linux`.

## Per-module settings

For each [module](modules.md), replace `{module}` with its name: `openssl-version`. All but
`{module}-version` and `{module}-configure` work for `cpython` too.

| Setting | What it does |
| --- | --- |
| `{module}-version` | Version to compile |
| `{module}-url` | Where to download the sources. `$version` is replaced, as well as environment variables. End it with `#sha256=...` to have the download verified |
| `{module}-src-suffix` | Type of archive, when the URL doesn't end with it: `.tar.gz` |
| `{module}-http-headers` | List of HTTP headers for the download. Environment variables are replaced |
| `{module}-configure` | Options for `./configure`, all in one string. They **replace** the default ones. `$lib_dir` and `$lib64_dir` are where the other modules get installed |
| `{module}-patches` | List of changes to make in the sources: `file`, `regex` and `replacement` |

- `bzip2` and `zstd` have no `./configure`, `{module}-configure` does nothing for them.
- **🐞 Known issue:** `openssl-url` is ignored, except for versions 1.1.1. So are `tcl-url`, `tk-url`
    and `tix-url`.
- **🐞 Known issue:** `{module}-configure` crashes when it's given as a list. It works for
    `cpython-configure`.

Downloads go through the proxies in `HTTP_PROXY` and `HTTPS_PROXY`, if they're set.

## Folders

Under `folders`. These can't be set per platform.

| Setting | Default | What's there |
| --- | --- | --- |
| `build` | `build` | All that's temporary. **Emptied when a build starts** |
| `dist` | `dist` | The resulting archives |
| `sources` | `build/sources` | Downloaded sources |
| `logs` | `{build}/logs` | One log per compiled module |
| `destdir` | `{build}` | Where the result is, before it gets compressed |
| `ppp-marker` | `/ppp-marker/{version}{abi_suffix}` | Fake install folder, replaced in the result. There's no need to change it |

- You can use `{version}`, `{mm}` (3.15), `{family}` (cpython), `{abi_suffix}` (`t` if free-threaded),
    `{platform}`, `{arch}`, and `{build}` in all but `build` itself. Environment variables work too.
- Spaces aren't allowed, compiling would fail.
- **🐞 Known issue:** sources are downloaded again for each build, as they're in the folder that gets
    emptied. To keep them, set `sources` to a folder that's not in `build`.

## Manifest

Two files are added at the top of the result. Set their name under `manifest`, or `""` to leave one out.

| Setting | Default | What's in it |
| --- | --- | --- |
| `build-info` | `.manifest.yml` | Versions, compiled modules, options, when and where it was built. [`inspect`](inspect.md) reads it |
| `inspection-report` | `.inspection-report.yml` | What `inspect` said about it |
| `additional-info` | | Map of what else to record in `build-info`. For a value such as `$BUILD_URL`, that environment variable is used |

## macOS

| Setting | Default | What it does |
| --- | --- | --- |
| `isolate-usr-local` | `auto` | How to avoid libraries from `/usr/local`, where Homebrew installs on Intel Macs, see below |
| `allow-homebrew` | `false` | Keep `/opt/homebrew` in the `PATH` while compiling |

`isolate-usr-local` can be:

- `auto`: same as `mount-shadow` if Homebrew is in `/usr/local`, or else `none`
- `mount-shadow`: hide `etc`, `include`, `lib` and `opt` from `/usr/local` during the build. **They're
    hidden from all programs**, not only from the build
- `gettext-tiny`: only avoid `libintl`, the library that gets picked up most often
- `none`: do nothing. The build still fails if a module uses a library from there
