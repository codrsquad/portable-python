# Module checks

When a C extension doesn't compile or link, CPython's `make` only mentions it, and still succeeds. The
result silently lacks that module. So at the end of a build, `Cpython.check_modules()` imports and tries
the python modules that rely on [external modules](./modules.md), with the python that was just built.

## How strict it is

`m_provides` names the python modules that rely on an external module, `openssl` has `_ssl _hashlib` for
example. What's expected of them depends on the [outcome](./modules.md#compiled-or-found-on-the-machine)
of that external module:

| Outcome | Expected |
| --- | --- |
| `static` | **The build fails** if the module is absent, broken, or uses another version of the library |
| `shared` | A warning if it doesn't work |
| `absent` | Nothing |

`shared` is only worth a warning, because a header doesn't prove that CPython can use the library. The
macOS SDK has `tk.h` for example, but `_tkinter` doesn't get built with it.

Modules in the `cpython-required-modules` setting must work, whatever their outcome.

## What gets checked

1. **Import** the module.
2. **Try it**, if `SMOKE_TESTS` in `external/_inspect.py` has a test for it: compress and decompress
   something, run a query... `readline` and `_curses` have none, as they need a terminal.
3. **Compare versions**, if it was compiled, and tells which version of the library it uses. Another
   version means that it got linked to another copy, such as one from the machine.

## The same checks in `inspect`

A build records what it compiled, and which modules it required, in `.manifest.yml` at the top of the
installation. `portable-python inspect` reads it, to be as strict as the build was. Without that file,
it only reports.

Manifests from before v2.3.0 have no sub-modules nor required modules. The version of what relies on a
sub-module, such as `_curses`, isn't compared then.
