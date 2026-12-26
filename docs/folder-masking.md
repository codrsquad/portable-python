# Folder masking

On macOS, the compiler looks in `/usr/local/include` and `/usr/local/lib` on its own. That's where
Homebrew installs on Intel machines, and with Rosetta. A library found there would make the build depend
on it, and fail on other machines.

Homebrew on Apple silicon is in `/opt/homebrew`, where the compiler doesn't look. It's enough to take
that out of `PATH`, see `ModuleBuilder.xenv_PATH()`.

## How it works

`FolderMask` mounts an empty RAM disk over `/usr/local/etc`, `include`, `lib` and `opt`. `BuildContext`
does it when a build starts, and unmounts them when it ends, even if it fails. Nothing gets deleted: the
real folders are back once unmounted.

**It affects the whole machine**: while a build runs, no other process sees what's in these folders.

## When it's used

The `isolate-usr-local` setting decides, its values are in the [guide](../guide/settings.md#macos). By
default, folders are masked only if `/usr/local/bin/brew` exists. Without masking, a python module that
gets linked to a library in `/usr/local` still makes the build fail, but only at the end.

`gettext-tiny` is a lighter way: compile a dummy `libintl`, the library that gets picked up most often.

Linux needs none of this: use a container without extra libraries, such as
[our Docker image](./contributing.md#build-for-linux).

This can go away once Intel Macs do.
