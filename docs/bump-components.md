# Bump components

Each [external module](./modules.md) has a default version, in its `version` property. The comment there
says where to look for new releases, and what to stay on: a long-term support line, for example.

**That comment is the only place for it.** `Openssl.version` is a good example. Add one where it's
missing, and update it with each bump, also when a newer version was left out on purpose.

## Steps

1. Go through the `version` properties in `src/portable_python/external/`, sub-modules and toolchain
   included. Check each one upstream.
2. Pick a version, see below.
3. Update the version, and its comment.
4. Do a [real build](./contributing.md#try-a-real-build), on macOS and on Linux.

## Which version to pick

- **Patch releases** (OpenSSL 3.5.9 to 3.5.10): take them.
- **A new line** (OpenSSL 3.6 or 4.0): look first at what
  [CPython's docs](https://devguide.python.org/getting-started/setup-building/index.html) and
  [python-build-standalone](https://github.com/astral-sh/python-build-standalone) use. If that doesn't
  settle it, stay on the current line.
- **The first release of a line** (3.6.0): wait for the next one, unless there's a pressing reason. Some
  get withdrawn, as SQLite 3.52.0 was.

No test tells whether a version is a good choice. A real build does tell whether it works:
[module checks](./module-checks.md) try each library, and CPython runs a part of its own tests to
optimize itself.
