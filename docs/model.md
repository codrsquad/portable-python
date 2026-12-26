# Object model

| Class | Owns | Where |
| --- | --- | --- |
| `PPG` | Global state: config, target platform, python families | `versions.py` |
| `Config` | Settings, merged from several files | `config.py` |
| `Folders` | All paths of one build | `versions.py` |
| `BuildSetup` | One build, from python version to archive | `__init__.py` |
| `BuildContext` | What has to be undone after a build, such as [folder masking](./folder-masking.md) | `__init__.py` |
| `ModuleBuilder` | How to compile one thing | `__init__.py` |
| `ModuleCollection` | Which modules to compile, and why | `__init__.py` |
| `ModuleExpectation` | What a python module must do for a build to pass | `cpython.py` |
| `PythonInspector` | What's in an existing python installation | `inspector.py` |

```text
PPG (config, target, families)
  └─ BuildSetup(python_spec)
       ├─ Folders
       ├─ BuildContext                   while compiling
       └─ python_builder: Cpython        a PythonBuilder, which is a ModuleBuilder
            └─ modules: ModuleCollection
                 └─ candidates, selected: Openssl, Zlib, ...
                      └─ modules: ModuleCollection        sub-modules, such as ncurses for readline
```

## `PPG` is global on purpose

The config, the target platform and the known python versions are needed nearly everywhere. `PPG` saves
passing them to every constructor, and lets the command line set them once. Tests that change it go
through `PPG.grab_config()`.

`VersionFamily` lists the versions of a python implementation, `CPythonFamily` is the only one. The list
comes from the web, on first use only.

## `ModuleBuilder` compiles everything

External modules and CPython are compiled by the same `ModuleBuilder.compile()`: sub-modules first, then
download, unpack, apply configured patches, `_prepare()`, `_do_linux_compile()` or
`_do_macos_compile()`, and `_finalize()`. By default, macOS does the same as Linux.

- A subclass mostly declares things: a few `m_*` attributes, `url`, `version`, and the commands to run.
- **`xenv_*` members become environment variables** for these commands: `xenv_CFLAGS` gives `CFLAGS`.
  They can be a value or a generator. Names ending in `PATH` are joined with `:`, the others with a
  space. This is how a module finds the ones compiled before it, in `build/deps/`.
- `xenv_*` wins over the `env` setting, which only adds variables that aren't set in code.
- `cfg_*` methods read the [per-module settings](../guide/settings.md#per-module-settings). Each `url`,
  `version` and list of configure arguments has to call them, nothing enforces it.

`PythonBuilder` adds what comes with an interpreter: an install folder of its own rather than
`build/deps/`, and `run_python()` to run what was just compiled.

## `ModuleCollection` picks the modules

- **candidates**: all the modules that a builder could compile
- **selected**: those that this build compiles. They come from `--modules`, or else from the
  `cpython-modules` setting. `all` and `none` work too.
- **auto-selected**: added to the selected ones because the build would lack something without them, see
  `auto_select_reason()`. With `none`, these are still compiled.
