# Config

`Config` reads the files, `PPG.config` is the one in use. All settings are in the
[guide](../guide/settings.md), their defaults are in `DEFAULT_CONFIG`, in
`src/portable_python/config.py`.

## Which setting wins

`Config.get_entry()` looks for these, in this order, and returns the first one it finds:

1. `<platform>` / `<arch>` / `<key>`, such as `macos: {arm64: {ext: xz}}`
2. `<platform>` / `<key>`
3. `<key>`

**It looks for each of them in all files**, before trying the next one. So a setting for macOS wins over
a general one, even if it's in an included file, and the general one in the main file.

Among files, the main one comes first, then those it includes. A `+` in front of an included file puts
it before all others: that's how `portable-python.yml` in this repo lets a local `pp-dev.yml` win. The
defaults come last, even those for a platform.

Lists and maps aren't merged, the first one found hides the others. For example, any `env` in a config
file hides the default one, and with it `MACOSX_DEPLOYMENT_TARGET`.

## Exceptions

- `folders` can't be set per platform.
- `cpython-clean*` settings with a platform suffix, such as `cpython-clean-1st-pass-linux`, add to the
  ones without it.

## Add a setting

1. If it has a default, add it to `DEFAULT_CONFIG`.
2. Read it with `PPG.config.get_value("my-setting")`, or `resolved_path()` for a path that's relative to
   the config file.
3. If it's for any external module, follow the `{module}-...` naming, and add a `cfg_*` method to
   `ModuleBuilder`.
4. Describe it in the [guide](../guide/settings.md).
