# Get started

portable-python runs on Linux and macOS, with Python 3.10 or newer. Windows isn't supported.

## Try it

Checking a Python needs no setup, and changes nothing. With [uv](https://docs.astral.sh/uv/), run:

```sh
uvx portable-python -q inspect /usr/bin/python3
```

It shows the modules that rely on a C library, and [whether they work](inspect.md).

## Install the command

Choose one way to install [portable-python](https://pypi.org/project/portable-python/):

=== "uv"

    ```sh
    uv tool install portable-python
    ```

=== "pipx"

    ```sh
    pipx install portable-python
    ```

=== "pip"

    ```sh
    python3 -m venv ~/.venvs/portable-python
    ~/.venvs/portable-python/bin/pip install portable-python
    ```

## Your first build

Building takes a few minutes, and a C compiler. On a Mac, `xcode-select --install` gets you one. On
Linux, see [what you need](build.md#what-you-need).

Start in an empty folder: **builds empty the `build` folder** of where you run them. First, see what a
build would do. This compiles nothing:

```sh
mkdir ~/python-builds
cd ~/python-builds
portable-python --dryrun build latest
```

Then remove `--dryrun` to do it. The result is an archive in `dist/`.

Next, [build the version you want and use it](build.md), or [choose what's in it](modules.md).
