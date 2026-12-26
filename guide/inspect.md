# Is it portable?

A Python is portable if it works from any folder, on machines that don't have the libraries it was built
with. `inspect` tells, for any Python, not only for those made with portable-python:

<pre class="pp-term"><code><span class="p">$</span> portable-python -q inspect ~/versions/3.15.3
<span class="blue"><span class="bold">~/versions/3.15.3</span></span>
        prefix  ~/versions/3.15.3
          _bz2  ✅ <span class="green">_bz2*.so</span> <span class="blue">bz2:1.0.8</span>
       _ctypes  ✅ <span class="bold">1.1.0</span> <span class="green">_ctypes*.so</span> <span class="blue">ffi:40.0.0</span>
       _curses     <span class="bold">6.0.20150808</span> <span class="green">_curses*.so</span> <span class="blue">ncurses:5.4.0</span>
          _dbm  ✅ <span class="green">_dbm*.so</span>
      _decimal  ✅ <span class="bold">4.0.1</span> <span class="green">_decimal*.so</span>
         _gdbm     <span class="orange">*absent*</span>
      _hashlib  ✅ <span class="green">_hashlib*.so</span>
         _lzma  ✅ <span class="green">_lzma*.so</span>
      _sqlite3  ✅ <span class="bold">3.54.0</span> <span class="green">_sqlite3*.so</span> <span class="blue">sqlite3:408.0.0</span>
          _ssl  ✅ <span class="bold">OpenSSL 3.5.10 1 Dec 2026</span> <span class="green">_ssl*.so</span>
      _tkinter     <span class="orange">*absent*</span>
         _uuid  ✅ <span class="green">_uuid*.so</span>
         _zstd  ✅ <span class="bold">1.6.0</span> <span class="green">_zstd*.so</span>
           pip     <span class="bold">26.3</span> lib/python3.15/site-packages/pip
       pyexpat  ✅ <span class="bold">2.11.0</span> <span class="green">pyexpat*.so</span>
      readline     <span class="green">readline*.so</span> <span class="blue">edit:3.0.0</span>
    setuptools     <span class="orange">*absent*</span>
          zlib  ✅ <span class="bold">1.2.12</span> <span class="green">zlib*.so</span> <span class="blue">z:1.2.12</span>
  libpython*.a  <span class="bold">51 MB</span> lib/libpython3.15.a lib/python3.15/config-3.15-darwin/libpython3.15.a
 libpython*.so  <span class="green">-not used-</span>
  install size  <span class="bold">118 MB</span>
</code></pre>

Most lines are python modules that rely on a C library:

- ✅ the module works: it was tried, not only imported.
- ❌ the module is there, but broken.
- ⚠️ it uses another version of the library than the one it was built with.
- No mark: there's nothing to try it with, or it's `*absent*`.
- `sqlite3:408.0.0` in blue is a library of the system. That's fine, these are on all Macs.
- `_ssl` shows no such library: OpenSSL is compiled in.

`-q` hides the log messages, `-v` shows all libraries, with who uses them.

## When it isn't portable

The report ends with an error if a library isn't part of the system:

<pre class="pp-term"><code>ERROR
-- <span class="bold">1 problematic</span>
<span class="green">zlib*.so</span> <span class="brown">/usr/local/opt/zlib/lib/libz.1.dylib:1.2.12</span>
</code></pre>

Here, `zlib` uses a library from Homebrew. On a machine without it, `import zlib` fails.

**🐞 Known issue:** only python modules are checked, not `bin/python` itself. It may also use such a
library. To see for yourself, run `otool -L bin/python` on macOS, or `ldd bin/python` on Linux.

## Fix a Python that isn't portable

If you built it with portable-python, build it again so that the library isn't picked up from your
machine:

- [Compile that library](modules.md) into your Python: `--modules zlib` here.
- On a Mac, [hide `/usr/local`](settings.md#macos) during the build.
- On Linux, build in a container that doesn't have that library.

## In a script

`inspect` fails with a non-zero exit code when it finds a problem. In CI for example:

```sh
portable-python inspect ~/versions/3.15.3
```

- To also refuse system libraries that you don't expect, set
    [`allowed-system-libs`](settings.md#general).
- For a Python made with portable-python, it also fails if something that was compiled in doesn't work.

The options are in [commands](commands.md#inspect).
