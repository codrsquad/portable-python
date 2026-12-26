# Relocatable

A portable python works from any folder, on machines that don't have the libraries it was built with.
Its dependencies are compiled in, and no file refers to the folder it was built in.

## Dependencies are compiled in

[External modules](./modules.md) are static libraries, all installed in `build/deps/`. While compiling
what comes next, [environment variables](./model.md#modulebuilder-compiles-everything) such as `CPATH`
and `PKG_CONFIG_PATH` point there. CPython finds the libraries via `LDFLAGS_NODIST`: unlike `LDFLAGS`,
it isn't used again when a user builds an extension.

## The `ppp-marker` prefix

`./configure` needs a `--prefix`, and CPython writes it in many files. A portable build has no such
folder, so it gets a fake one: `/ppp-marker/3.15.3`. As this name is used nowhere else, all its
occurrences can be found, and replaced.

`make install` puts the files in `build/ppp-marker/3.15.3/`. With `--prefix`, a real folder takes the
place of the fake one, and the files keep referring to it.

## What `Cpython._finalize()` rewrites

In portable builds only:

- **`_sysconfigdata*.py`** computes the prefix from its own location, see `RelSysConf`.
- **`lib/pkgconfig/`** files get a prefix relative to their own folder.
- **Scripts in `bin/`** start with `#!/bin/sh`, and a line that runs the `python` next to them. Python
  sees that line as a plain string. It has
  [a limitation](../guide/build.md#use-it) with spaces and symlinks.

In builds with `--prefix`, or with `--enable-shared` in `cpython-configure`:

- **Executables and libraries** find `libpython` with a relative path, thanks to `LibAutoCorrect`. It
  runs `patchelf` on Linux, `install_name_tool` on macOS. Other builds don't need it: their `bin/python`
  contains all of `libpython`.
- With `--prefix`, that folder comes first on Linux, before the relative path.
- On Linux, CPython is linked with a longer path than needed, for `patchelf` to have room.

## Compilers in `sysconfig`

`sysconfig` also has the commands that build C extensions, on the user's machine. `./configure` records
the full path of the C++ compiler, which may exist only where python was built, such as
`/usr/lib/ccache/g++`. `groom_makefile_compilers()` replaces it with its name.

It does so before `make` runs, that's why it changes the `Makefile` rather than the installed files.

## How it's checked

`PythonInspector` runs `otool -L` (macOS) or `ldd` (Linux) on the `.so` files in `lib/`. Each library
they refer to gets a `LibType`: `system` is fine, `missing` or `other` makes the build fail.

- System libraries are all accepted, unless `allowed-system-libs` is set.
- With `--prefix`, only that last setting is ignored, the rest is checked the same.
- **🐞 Known issue:** `bin/python` itself isn't checked, `find_libs()` only looks in `lib/`. A library
  that gets linked to it, such as `libintl` from Homebrew, goes unnoticed.
