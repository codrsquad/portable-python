# Portable Python

[![Version on PyPI](https://img.shields.io/pypi/v/portable-python.svg)](https://pypi.org/project/portable-python/)
[![Tested with GitHub Actions](https://github.com/codrsquad/portable-python/actions/workflows/tests.yml/badge.svg)](https://github.com/codrsquad/portable-python/actions)
[![Test coverage](https://coveralls.io/repos/github/codrsquad/portable-python/badge.svg?branch=main)](https://coveralls.io/github/codrsquad/portable-python?branch=main)
[![Python versions tested](https://img.shields.io/pypi/pyversions/portable-python.svg)](https://pypi.org/project/portable-python/)

**A Python that runs from any folder.** portable-python is a command-line tool that compiles Python into
one archive, for Linux or macOS. Unpack it anywhere, and it works: no installer, no libraries to add. It
can also tell if a Python that you already have is portable.

## Try it

With [uv](https://docs.astral.sh/uv/), check the Python of your system. This changes nothing:

```sh
uvx portable-python -q inspect /usr/bin/python3
```

It lists the modules that rely on a C library, tries them, and
[fails if one uses a library](https://codrsquad.github.io/portable-python/inspect/) that other machines
may not have.

To keep the `portable-python` command, run `uv tool install portable-python`.

## Build a Python

You need a C compiler. On a Mac, `xcode-select --install` gets you one. Start in an empty folder, as
builds empty its `build` folder:

```sh
portable-python build 3.15.3
```

A few minutes later, there's an archive in `dist/`. Unpack it where you like:

```sh
mkdir -p ~/versions
tar -C ~/versions -xf dist/cpython-3.15.3-macos-arm64.tar.gz
~/versions/3.15.3/bin/python --version
```

Read
[what you need on Linux, and what to do if a build fails](https://codrsquad.github.io/portable-python/build/).

## More to try

| To… | Run |
| --- | --- |
| See what a build would do | `portable-python --dryrun build latest` |
| [See which libraries get compiled in](https://codrsquad.github.io/portable-python/modules/) | `portable-python build-report` |
| List the versions that you can build | `portable-python list` |
| [Build for one folder](https://codrsquad.github.io/portable-python/build/#build-for-one-folder) | `portable-python build 3.15.3 --prefix /apps/python3.15` |

[Get started](https://codrsquad.github.io/portable-python/start/) ·
[Write your config](https://codrsquad.github.io/portable-python/config/) ·
[Use it from Python](https://codrsquad.github.io/portable-python/library/) ·
[Contributing](https://github.com/codrsquad/portable-python/blob/main/docs/contributing.md)
