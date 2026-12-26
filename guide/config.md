# Write your config

Builds work without any config. To always get the same result, write your choices in a
`portable-python.yml`, in the folder where you build:

```yaml
cpython-modules: openssl sqlite uuid
cpython-required-modules: _uuid readline
ext: xz

folders:
  sources: sources    # Keep downloads from one build to the next
```

- These three [modules](modules.md) get compiled, along with those that every build needs.
- The build fails if `import _uuid` or `import readline` doesn't work in the result.
- The archive ends with `.tar.xz`.

`portable-python diagnostics` shows the settings in use, and which file they come from.
`portable-python -n build latest` shows what a build would do with them.

## One config for several platforms

Settings under `macos` or `linux` only apply there, and win over the others:

```yaml
cpython-modules: openssl

linux:
  cpython-modules: openssl sqlite uuid
```

To share settings between several config files, put them in one that the others read:

```yaml
include: ../common.yml
```

## Pick versions and sources

You can set the version of any [module](modules.md), and where to download it from. That's useful behind
a firewall:

```yaml
sqlite-version: 3.54.1
sqlite-url: https://mirror.example.com/sqlite-$version.tar.gz
sqlite-http-headers:
  - Authorization: Bearer ${MIRROR_TOKEN}

cpython-url: https://mirror.example.com/Python-$version.tar.xz
```

`$version` and environment variables are replaced. See all
[per-module settings](settings.md#per-module-settings), and what doesn't work yet.

## Add your own checks

A build already checks that the result works. Give it a script to check more. It runs with the Python
that was just built, and the build fails if the script does:

```yaml
cpython-validate-script: validate.py
```

## Install packages in it

```yaml
cpython-additional-packages:
  - requests
  - pyyaml==6.0.4
```

## Forbid `pip install`

For a Python shared by many people, it's best that nobody changes it. With this,
`pip install` [tells them to use a virtual environment](https://peps.python.org/pep-0668/):

```yaml
cpython-pep668-externally-managed:
  Error: Please use a virtual environment, this Python is shared.
```

It also removes the `pip` command from `bin/`. Virtual environments still have it.

## Leave a trace

Each build has a `.manifest.yml` at its top, that says how it was made. You can add to it, from your CI
environment for example:

```yaml
manifest:
  additional-info:
    support: python-team@example.com
    build-url: $BUILD_URL
```

Next, look through [all settings](settings.md).
