# Choose the modules

Parts of the standard library need a C library: `ssl` needs OpenSSL, for example. portable-python can
compile these libraries into your Python, so that it doesn't need them on the machines where it runs.
We call them **modules** here.

## See what a build would do

`portable-python build-report` shows it, without building anything. Here on a Mac:

<pre class="pp-term"><code><span class="p">$</span> portable-python build-report 3.15.3
<span class="bold">cpython:3.15.3</span>
 libffi       3.8.2    <span class="blue">shared</span>   has .../usr/include/ffi/ffi.h
 zlib         1.4      <span class="blue">shared</span>   has .../usr/include/zlib.h
 zstd         1.6.0    <span class="green">static*</span>  [<span class="bold">auto-selected</span>] Required for 3.14 and up
 xz           5.8.5    <span class="green">static*</span>  [<span class="bold">auto-selected</span>] Required when lzma.h is not available
 bzip2        1.0.8    <span class="blue">shared</span>   has .../usr/include/bzlib.h
 readline     8.3      <span class="blue">shared</span>   has .../usr/include/readline/readline.h
  +- ncurses  6.6               <span class="p">sub-module of readline:8.3</span>
 openssl      3.5.10   <span class="green">static*</span>  [<span class="bold">auto-selected</span>] Required on macos
 sqlite       3.54.1   <span class="blue">shared</span>   has .../usr/include/sqlite3.h
 bdb          6.2.32   <span class="orange">absent</span>   no {include}/dbm.h
 gdbm         1.26     <span class="orange">absent</span>   no {include}/gdbm.h
 uuid         1.0.3    <span class="blue">shared</span>   has .../usr/include/uuid/uuid.h
 tkinter      8.6.18   <span class="blue">shared</span>   has .../usr/include/tk.h
  +- tcl      8.6.18            <span class="p">sub-module of tkinter:8.6.18</span>
  +- tk       8.6.18            <span class="p">sub-module of tkinter:8.6.18</span>
  +- tix      8.4.3.6           <span class="p">sub-module of tkinter:8.6.18</span>
 mpdec        4.0.1    <span class="green">static*</span>  [<span class="bold">auto-selected</span>] Required for 3.14 and up
</code></pre>

- `static` modules get compiled in.
- `static*` ones too, even if you didn't ask: builds need them on this machine.
- `shared` modules aren't compiled. Their library was found on this machine, and CPython usually
    manages to use that one. **It must also be on the machines where you use your Python.** On a Mac,
    that's fine for those that come with macOS.
- `absent` modules will be missing: `import _gdbm` won't work.
- `failed` modules can't work here. The report says what to install, or to remove. No build is possible
    until then.

## Pick them

For one build, with `--modules`:

```sh
portable-python build 3.15.3 --modules openssl,sqlite,uuid
```

For all of them, in your [config](config.md):

```yaml
cpython-modules: openssl sqlite uuid
```

`all` takes everything, `none` only what builds can't do without. For a Linux build that has to work on
many distributions, compile in all that you need: what's `shared` may not be there, or in another
version.

## What each one is for

| Module | Python modules that need it |
| --- | --- |
| `bdb` | `dbm.ndbm` |
| `bzip2` | `bz2` |
| `gdbm` | `dbm.gnu` |
| `libffi` | `ctypes` |
| `mpdec` | `decimal`. Without it, a slower version in pure Python is used |
| `openssl` | `ssl`, `hashlib`. Without it, `pip` can't download anything |
| `readline` | `readline`, `curses`: editing lines in the interactive prompt |
| `sqlite` | `sqlite3` |
| `tkinter` | `tkinter`. Compiling it rarely works |
| `uuid` | `uuid`, for `uuid1()`. Without it, that one uses slower ways |
| `xz` | `lzma` |
| `zlib` | `zlib`, `gzip`, and `.zip` files |
| `zstd` | `compression.zstd`, since Python 3.14 |

To make sure that a build has what you rely on, list it in
[`cpython-required-modules`](settings.md#cpython).
