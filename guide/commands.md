# Commands

`portable-python --help` lists them, `portable-python <command> --help` explains one.

| Command | What it does |
| --- | --- |
| `portable-python build VERSION` | [Build a Python](build.md). Takes a full version, such as `3.15.3`, or `latest` |
| `portable-python build-report [VERSION]` | Show [which modules](modules.md) a build would compile, and whether it can |
| `portable-python inspect PATH` | [Check](inspect.md) if a Python installation is portable |
| `portable-python list` | List the latest version of each Python. `--json` for scripts |
| `portable-python diagnostics` | Show your machine and the [settings](settings.md) in use |
| `portable-python recompress PATH FORMAT` | Compress a build again in another format, and compare sizes |
| `portable-python lib-auto-correct PATH` | Make an installation refer to its own libraries by relative path |

## Common options

They go before the command: `portable-python -n build latest`.

- `-n`, `--dryrun` shows what would be done, without doing it.
- `-c`, `--config` takes the [config file](config.md) to use, `portable-python.yml` by default.
- `-q`, `--quiet` shows less.

## `build` and `build-report`

- `-m`, `--modules` takes the [modules to compile](modules.md), separated by commas:
    `-m openssl,sqlite`.
- `-p`, `--prefix` is for `build` only: [build for one folder](build.md#build-for-one-folder).

## `inspect`

- `PATH` is a folder, or a python executable. `invoker` is the Python that runs portable-python.
- `-m`, `--modules` takes the python modules to look at, instead of the usual ones. `-m +tkinter` adds
    to them. `-m all` looks at more.
- `-v`, `--verbose` lists every library, and who uses it.
- `-s`, `--skip-so` leaves out the check of the libraries.
- `-p`, `--prefix` is for a Python that was built for one folder.

## `recompress`

```sh
portable-python recompress dist/cpython-3.15.3-macos-arm64.tar.gz xz
```

The format is one of `gz`, `xz`, `bz2`, `tar` and `zip`. The new archive goes to `dist/`.

## `lib-auto-correct`

`build` already does it where it's needed. This command is there to try that step on its own. It only
shows what it would change, until you add `--commit`.
