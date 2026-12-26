# External modules

The C libraries compiled for CPython, such as OpenSSL. `Cpython.candidate_modules()` lists them, each
one is a [`ModuleBuilder`](./model.md) subclass in `src/portable_python/external/`.

`portable-python build-report` shows what would happen to each, on this machine.

## Compiled, or found on the machine?

A **telltale** is a file that shows that a library is installed on the machine, usually a C header.
`m_telltale` names it, `PPG.find_telltale()` looks for it. With that, `linker_outcome()` says what
becomes of a module:

| Outcome | Meaning |
| --- | --- |
| `static` | Compiled by this build |
| `shared` | Not compiled, but found on the machine: CPython probably links to it |
| `absent` | Neither, the python module will be missing |
| `failed` | Can't work on this machine, the build stops |

On Linux, `m_debian` names the Debian package that has the headers. Its first character says how that
package matters:

| Prefix | Meaning |
| --- | --- |
| `!` | Must be installed, even if the module isn't selected |
| `+` | Must be installed to compile the module |
| `-` | Must **not** be installed to compile the module |
| none | Doesn't matter |

Sub-modules have no telltale: they share the outcome of their parent.

- `readline` brings `ncurses`.
- `tkinter` brings `tcl`, `tk` and `tix`. It rarely works, see the docstrings in `external/xtkinter.py`.
- `Toolchain` isn't a candidate: it's only for [`gettext-tiny`](./folder-masking.md).

What's known not to work is in the docstring of each class.

## Add a module

Start from a similar class in `external/xcpython.py`:

```python
class Mylib(ModuleBuilder):
    m_debian = "+libmylib-dev"
    m_telltale = "{include}/mylib.h"
    m_provides = "_mylib"

    @property
    def url(self):
        return self.cfg_url(self.version) or f"https://example.org/mylib-{self.version}.tar.gz"

    @property
    def version(self):
        # Check https://example.org/releases
        return self.cfg_version("1.2.3")

    def c_configure_args(self):
        if config_args := self.cfg_configure(self.deps_lib_dir, self.deps_lib64_dir):
            yield from config_args

        else:
            yield "--enable-shared=no"
            yield "--enable-static=yes"

    def _do_linux_compile(self):
        self.run_configure("./configure", self.c_configure_args())
        self.run_make()
        self.run_make("install")
```

1. Compile a **static library only**. If there's also a shared one in `build/deps/lib`, the linker
   prefers it. The python module then loads whatever version the user's machine has.
2. Set `m_provides` to the python modules that rely on it: they get [checked](./module-checks.md) after
   a build. If importing them doesn't prove much, add a test to `SMOKE_TESTS` in `external/_inspect.py`.
3. If builds lack something without it, say why in `auto_select_reason()`.
4. Add it to `Cpython.candidate_modules()`.
5. Test it with `--dryrun`, see [contributing](./contributing.md#tests). Then do a real build.
