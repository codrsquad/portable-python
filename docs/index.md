# portable-python internal docs

For maintainers. See the [README](../README.md) for a first run, the [guide](../guide/index.md) for
usage and the [changelog](../CHANGELOG.md) for release history.

## Follow a build

Start at `main()` in `src/portable_python/cli.py`: it loads the [config](./config.md) into `PPG`, the
global state that everything else reads from. `portable-python build 3.15.3` then goes through:

1. `required_python_spec()` turns the text into a `PythonSpec`, and refuses anything but a full version.
2. `BuildSetup` resolves the folders, and creates the `Cpython` builder. That one decides which
   [external modules](./modules.md) to compile.
3. `BuildSetup.compile()` empties the build folder, [masks `/usr/local`](./folder-masking.md) if needed,
   and stops if a module can't be compiled on this machine.
4. `ModuleBuilder.compile()` compiles the external modules one by one, all installed in `build/deps/`,
   then CPython itself, which finds them there. The [same method](./model.md) does both.
5. `Cpython._finalize()` cleans up the installation, makes it [relocatable](./relocatable.md), then
   [checks its python modules](./module-checks.md).
6. Back in `BuildSetup.compile()`, the result is compressed into `dist/`.

`portable-python inspect` shares the last part: `PythonInspector` runs `external/_inspect.py` with the
inspected python, then looks at the dynamic libraries that its `.so` files refer to.

## Where changes belong

Each file only imports from those below it. The two exceptions are imported late, within a function:
`versions.py` needs the `Cpython` class, `__init__.py` needs `Toolchain`.

```text
cli.py
  └─ cpython.py                 what's specific to CPython: configure, finalize, module checks
       ├─ external/x*.py        one class per external module
       ├─ inspector.py          inspection, relative library paths
       │    └─ tracking.py      which libraries are used, and by what
       └─ __init__.py           BuildSetup, ModuleBuilder, PythonBuilder, folder masking
            └─ versions.py      PPG, Folders, available python versions
                 └─ config.py   config files and their defaults, file clean-up
```

`external/_inspect.py` is apart: it runs in the inspected python, which can be any version, even
Python 2. It must not import anything but the standard library.

## Decisions

- **One job**: compile a portable python, check that it is one, leave it in `dist/`.
- **No patch files to maintain.** Upstream sources are built with `configure` and `make` flags. The few
  exceptions are regex replacements in `Cpython`: `/usr/local` and the install name on macOS, the name
  of the C++ compiler in the `Makefile`. Users can add their own with
  [`{module}-patches`](../guide/settings.md#per-module-settings).
- **Builds are checked, not assumed to be portable.** Much of the code is there for that.
- **Only recent Python versions.** Older ones are dropped without notice, no code is kept for them.
- **Linux and macOS only.** Windows would need its own way to compile everything.
- **No shell scripts for building**, to be able to test it, and to run it in a debugger. Those in
  `scripts/` are only for the [Docker image](./contributing.md#build-for-linux).
- **Rare names for what must be searched for**: `ppp` (portable python prefix) and `PPG` (portable
  python globals) appear nowhere in the CPython sources, so replacing or searching for them is safe.

## Pages

- [Object model](./model.md): the main classes, and which one owns what
- [External modules](./modules.md): how one gets selected, how to add one
- [Relocatable](./relocatable.md): what makes a build work from any folder
- [Module checks](./module-checks.md): what makes a build fail after it compiled
- [Folder masking](./folder-masking.md): keeping `/usr/local` out of macOS builds
- [Config](./config.md): which setting wins, how to add one
- [Contributing](./contributing.md): tests, checks, CI, known issues
- [Bump components](./bump-components.md), [release](./release.md)
- [Type checker findings](./typecheck-findings.md): what each checker was worth, on this code
