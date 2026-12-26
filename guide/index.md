<div class="pp-hero" markdown>

# A Python that runs from any folder

<p class="pp-tagline">portable-python is a command-line tool that compiles Python into one archive. Unpack it
anywhere, and it works: no installer, no libraries to add.</p>

[Get started](start.md){ .md-button .md-button--primary }
[All commands](commands.md){ .md-button }

</div>

<pre class="pp-term"><code><span class="p">$</span> portable-python build 3.15.3
<span class="p">...</span>
INFO Tar build/ppp-marker/3.15.3 -> dist/cpython-3.15.3-macos-arm64.tar.gz
INFO Overall compilation took 3 minutes 39 seconds

<span class="p">$</span> tar -C ~/versions -xf dist/cpython-3.15.3-macos-arm64.tar.gz
<span class="p">$</span> ~/versions/3.15.3/bin/python --version
Python 3.15.3
</code></pre>

The archive has all of Python, with libraries such as OpenSSL compiled in. Copy it to other machines
with the same system, move it, rename its folder: it still works.

It can also check a Python that you already have. This one works here, but not on a machine without
Homebrew:

<pre class="pp-term"><code><span class="p">$</span> portable-python inspect ~/versions/other-python
<span class="p">...</span>
ERROR
-- <span class="bold">1 problematic</span>
<span class="green">zlib*.so</span> <span class="brown">/usr/local/opt/zlib/lib/libz.1.dylib:1.2.12</span>
</code></pre>

## What it can do

<div class="grid cards pp-cards" markdown>

-   :material-hammer-wrench:{ .lg .middle } **Build a Python**

    ---

    Compile any recent version, on Linux or macOS.

    [:octicons-arrow-right-24: Build a Python](build.md)

-   :material-magnify:{ .lg .middle } **Check a Python**

    ---

    Find what would break on another machine, before it does.

    [:octicons-arrow-right-24: Is it portable?](inspect.md)

-   :material-puzzle-outline:{ .lg .middle } **Choose what's in it**

    ---

    Compile in OpenSSL, SQLite and others, in the versions you want.

    [:octicons-arrow-right-24: Choose the modules](modules.md)

-   :material-file-cog-outline:{ .lg .middle } **Build the same way each time**

    ---

    Keep your choices in a config file, add your own checks and packages.

    [:octicons-arrow-right-24: Write your config](config.md)

</div>
