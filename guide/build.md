# Build a Python

```sh
portable-python build 3.15.3
```

This downloads the sources from [python.org](https://www.python.org), compiles them, checks the result,
and leaves an archive in `dist/`. It takes a few minutes, and shows all that the compilers say.

The version must be a full one, or `latest`. `portable-python list` shows the latest of each.

**The `build` folder is emptied first**, in the folder where you run this.

## What you need

- **On macOS**, the command-line tools: `xcode-select --install`.
- **On Linux**, a C compiler, and the headers of some libraries. The
    [Dockerfile](https://github.com/codrsquad/portable-python/blob/main/Dockerfile) that we use has a
    list that works for Ubuntu.

`portable-python build-report` tells what's missing, and
[which libraries get compiled in](modules.md).

Build on the oldest system that you need to support. On Linux, the result needs a C library (glibc) at
least as recent as the one it was built with.

## Use it

Unpack the archive in any folder:

```sh
mkdir -p ~/versions
tar -C ~/versions -xf dist/cpython-3.15.3-macos-arm64.tar.gz
~/versions/3.15.3/bin/python --version
```

You can move it later, or rename its folder.

**🐞 Known issue:** `pip` and the other scripts in `bin/` don't work if there's a space in the path of
that folder, nor when started through a symbolic link. `bin/python` does, so use `python -m pip` in
these cases.

## Build for one folder

If your Python will always be in the same folder, tell which one:

```sh
portable-python build 3.15.3 --prefix /apps/python3.15
```

It only works in that folder then. The archive is `dist/apps-python3.15-macos-arm64.tar.gz`, unpack it
in `/apps`. On Linux, such a build needs `patchelf`.

## Build it without the GIL

Add a `t` to the version, to get the
[free-threaded](https://docs.python.org/3/howto/free-threading-python.html) Python:

```sh
portable-python build 3.15.3t
```

## When a build fails

The last lines say what was being compiled. There's a log for each step in `build/logs/`.

- **"can't compile without ..."**: install the package that it names.
- **"can't compile statically with ... present"**: remove that package, or don't
    [compile that module](modules.md).
- **"modules not working as expected"**: Python was built, but something in it doesn't work. The log of
    `cpython` says why it wasn't compiled.
- **"problematic"**: a python module uses a library that isn't on all machines, see
    [how to fix that](inspect.md#fix-a-python-that-isnt-portable).
- **Errors in CPython's own code**: an older version may not know your compiler, or your macOS. Python
    3.14.0 doesn't compile with the macOS 27 SDK for example, 3.14.11 does. `portable-python list` shows
    the latest of each.

A successful build can also end with a warning, such as `Module _tkinter (tkinter shared): absent`. It
means that this module won't work in the result: its library was found on your machine, but CPython
couldn't use it. That only matters if you need that module.

**🐞 Known issue:** all builds on a Mac have this warning for `_tkinter`. The Tcl/Tk that comes with
macOS is too old for CPython, it shouldn't be reported as found.
