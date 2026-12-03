# Concepts

The domain ideas behind portable-python. Read these to understand *why* the build works the way it does.

* [Portability](/concepts/portability.md) - What "portable" means here, and how it is validated.
* [Static linking](/concepts/static-linking.md) - Why dependencies are compiled statically and paths relativized.
* [Telltale detection](/concepts/telltale-detection.md) - How the tool decides whether a library must be compiled or already exists.
* [Module checks](/concepts/module-checks.md) - How the python modules of a fresh build are checked: strictly for what the build provides, with a warning for the rest.
* [Folder masking](/concepts/folder-masking.md) - The macOS `/usr/local` RAM-disk mask that prevents accidental dynamic linking.
* [Build layout](/concepts/build-layout.md) - The `build/` and `dist/` folder structure shared by every component.
* [ppp-marker prefix](/concepts/ppp-marker.md) - The placeholder install prefix that fills in for `--prefix` and is relativized for portable builds.
