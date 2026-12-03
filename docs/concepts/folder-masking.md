---
type: Concept
title: Folder Masking (macOS)
description: On macOS, /usr/local is masked with a RAM disk during the build when Homebrew is installed there, so that the compiler cannot accidentally pick up and dynamically link its libraries.
tags: [macos, folder-mask, concept, isolation]
timestamp: 2026-12-03T00:00:00Z
---

# Folder Masking (macOS)

On macOS, Apple's clang looks for headers and libraries in `/usr/local/include` and `/usr/local/lib` by default, which is where Intel Homebrew installs (also used via Rosetta on Apple silicon). If the build picks those up, it may **dynamically link** against them — breaking [portability](/concepts/portability.md), because the resulting binary would depend on libraries that won't exist on another machine. Homebrew on Apple silicon installs in `/opt/homebrew`, which the compiler doesn't look at by default.

## The mask

To prevent this, the build can temporarily **mask** `/usr/local/{etc,include,lib,opt}` with an empty RAM disk for the duration of the compile. With those appearing empty, `configure` falls back to the statically-compiled libraries in `build/deps/` (see [static linking](/concepts/static-linking.md)) instead of system ones.

This is driven by the `isolate-usr-local` [config](/configuration/portable-python-yml.md) setting:

- `auto` (the default on macOS): use `mount-shadow` only when Homebrew is installed in `/usr/local` (`/usr/local/bin/brew` exists).
- `mount-shadow`: mask as described here. It needs `hdiutil` and `mount` (macOS only), the build aborts on other platforms.
- `gettext-tiny`: no masking, compile a dummy `libintl.h` instead, which takes out the main culprit.
- `none`: no isolation.

Without masking, a build that ends up dynamically linking a library from `/usr/local` is still reported as failed at the end of the build (see [portability](/concepts/portability.md)): masking avoids wasting that build. The mask is global: other processes on the same machine don't see `/usr/local/{etc,include,lib,opt}` while the build runs.

Masking may go away in the future, if no longer needed (Intel Macs are on their way out).

`/opt/homebrew` (Homebrew on Apple silicon) is not masked, it is removed from the `PATH` used to compile modules instead (unless `allow-homebrew` is set).

This is implemented by `FolderMask` and orchestrated by `BuildContext`:

- `BuildContext.__enter__` mounts the mask (and any other isolation hacks) before compilation begins.
- `BuildContext.__exit__` / `cleanup` unmounts it afterward, restoring `/usr/local`.

Because it is a RAM disk mounted over the path (not a deletion), the real `/usr/local` is untouched and reappears the moment the mask is removed.

## Scope

This mask applies to **macOS only**. On Linux, isolation is achieved through telltale-driven module selection and the injected `CPATH`/`LDFLAGS` pointing at `build/deps/` first.
