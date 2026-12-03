---
type: Concept
title: Folder Masking (macOS)
description: On macOS, /usr/local can be masked with a RAM disk during the build (opt-in via isolate-usr-local) so that CPython's configure cannot accidentally discover and dynamically link Homebrew libraries.
tags: [macos, folder-mask, concept, isolation]
timestamp: 2026-12-03T00:00:00Z
---

# Folder Masking (macOS)

On macOS, `/usr/local` is historically where Homebrew and other package managers install libraries and headers. If CPython's `configure` discovers those during a build, it may **dynamically link** against them — silently breaking [portability](/concepts/portability.md), because the resulting binary would depend on libraries that won't exist on another machine.

## The mask

To prevent this, the build can temporarily **mask** `/usr/local/{etc,include,lib,opt}` with an empty RAM disk for the duration of the compile. With those appearing empty, `configure` falls back to the statically-compiled libraries in `build/deps/` (see [static linking](/concepts/static-linking.md)) instead of system ones.

This is opt-in, via the `isolate-usr-local` [config](/configuration/portable-python-yml.md) setting:

- `mount-shadow`: mask as described here. It needs `hdiutil` and `mount` (macOS only), the build aborts on other platforms.
- `auto`: use `mount-shadow` only when `/usr/local/include` has headers known to cause trouble (`libintl.h`, plus `dbm.h` / `gdbm.h` when gdbm is selected).
- `gettext-tiny`: no masking, compile a dummy `libintl.h` instead, which takes out the main culprit.
- not set (the default): no isolation.

`/opt/homebrew` (Homebrew on Apple silicon) is not masked, it is removed from the `PATH` used to compile modules instead (unless `allow-homebrew` is set).

This is implemented by `FolderMask` and orchestrated by `BuildContext`:

- `BuildContext.__enter__` mounts the mask (and any other isolation hacks) before compilation begins.
- `BuildContext.__exit__` / `cleanup` unmounts it afterward, restoring `/usr/local`.

Because it is a RAM disk mounted over the path (not a deletion), the real `/usr/local` is untouched and reappears the moment the mask is removed.

## Scope

This mask applies to **macOS only**. On Linux, isolation is achieved through telltale-driven module selection and the injected `CPATH`/`LDFLAGS` pointing at `build/deps/` first.
