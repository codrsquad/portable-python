import os.path

import runez

from portable_python import LinkerOutcome, ModuleBuilder, PPG


class Bdb(ModuleBuilder):
    """
    See https://docs.python.org/3/library/dbm.html
    Known issues:
    - macos: fails to build statically, symbol not found: _gdbm_version_number
    - linux: fails to get detected unless both Bdb and Gdbm are selected
    """

    m_build_cwd = "build_unix"
    m_debian = "libgdbm-compat-dev"
    m_telltale = "{include}/dbm.h"
    m_provides = "_dbm"

    xenv_CFLAGS = "-fPIC"

    @property
    def url(self):
        return self.cfg_url(self.version) or f"https://ftp.osuosl.org/pub/blfs/conglomeration/db/db-{self.version}.tar.gz"

    @property
    def version(self):
        # Oracle stopped releasing new versions in May 2020 (18.1.40 was last under AGPL)
        # Check https://www.oracle.com/database/technologies/related/berkeleydb-downloads.html
        return self.cfg_version("6.2.32")

    def c_configure_args(self):
        if config_args := self.cfg_configure(self.deps_lib_dir, self.deps_lib64_dir):
            yield from config_args

        else:
            yield "--enable-shared=no"
            yield "--enable-static=yes"
            yield "--enable-dbm"
            yield "--with-pic=yes"

    def _do_linux_compile(self):
        self.run_configure("../dist/configure", self.c_configure_args())
        self.run_make()
        self.run_make("install")


class Bzip2(ModuleBuilder):
    """
    See https://docs.python.org/3/library/bz2.html
    """

    m_telltale = "{include}/bzlib.h"
    m_provides = "_bz2"

    def auto_select_reason(self):
        if PPG.target.is_macos and self.setup.python_spec.version < "3.8":
            return "Required for versions prior to 3.8"

    @property
    def url(self):
        return self.cfg_url(self.version) or f"https://sourceware.org/pub/bzip2/bzip2-{self.version}.tar.gz"

    @property
    def version(self):
        # Last release was 1.0.8 in 2019, project has very infrequent updates
        # Check https://sourceware.org/bzip2/downloads.html
        return self.cfg_version("1.0.8")

    def _do_linux_compile(self):
        self.run_make("install", f"PREFIX={self.deps}", "CFLAGS=-fPIC -O2 -g -D_FILE_OFFSET_BITS=64")


class Gdbm(ModuleBuilder):
    """
    See https://docs.python.org/2.7/library/gdbm.html
    Known issues:
    - macos-x86_64: works if selected WITHOUT Bdb (in which case both bdb and gdbm get statically linked)
    - macos-arch64: if selected, then `_dbm` fails to build
    - linux: fails to build unless both Bdb and Gdbm are selected, undefined symbol: gdbm_version_number
    """

    m_debian = "libgdbm-dev"
    m_telltale = "{include}/gdbm.h"
    m_provides = "_gdbm"

    @property
    def url(self):
        return self.cfg_url(self.version) or f"https://ftpmirror.gnu.org/gnu/gdbm/gdbm-{self.version}.tar.gz"

    @property
    def version(self):
        # Check https://www.gnu.org.ua/software/gdbm/
        return self.cfg_version("1.26")

    def c_configure_args(self):
        if config_args := self.cfg_configure(self.deps_lib_dir, self.deps_lib64_dir):
            yield from config_args

        else:
            yield "--enable-shared=no"
            yield "--enable-static=yes"
            yield "--enable-libgdbm-compat"
            yield "--with-pic=yes"
            yield "--disable-nls"
            yield "--disable-dependency-tracking"
            yield "--disable-rpath"
            yield "--disable-silent-rules"
            yield "--without-libiconv-prefix"
            yield "--without-libintl-prefix"
            yield "--without-readline"

    def _do_linux_compile(self):
        self.run_configure("./configure", self.c_configure_args())
        self.run_make()
        self.run_make("install")
        runez.move(self.deps / "include/ndbm.h", self.deps / "include/gdbm-ndbm.h")


class LibFFI(ModuleBuilder):
    """
    Known issues:
    - linux: needs libffi-dev installed (even for a static build)
    - macos-arch64: fails to build statically, symbol not found: _ffi_closure_trampoline_table_page
    """

    m_debian = "!libffi-dev"
    m_telltale = "{include}/ffi.h {include}/ffi/ffi.h"
    m_provides = "_ctypes"

    xenv_CFLAGS = "-fPIC"

    @property
    def url(self):
        return (
            self.cfg_url(self.version) or f"https://github.com/libffi/libffi/releases/download/v{self.version}/libffi-{self.version}.tar.gz"
        )

    @property
    def version(self):
        # python-build-standalone moved from 3.4.8 straight to 3.8.0 in Oct 2026 (their PR #1302), follow their lead
        # 3.8.x patch releases carry security fixes (3.8.2: GHSA advisories), keep current within the line
        # Check https://github.com/libffi/libffi/releases
        return self.cfg_version("3.8.2")

    def c_configure_args(self):
        if config_args := self.cfg_configure(self.deps_lib_dir, self.deps_lib64_dir):
            yield from config_args

        else:
            yield "--enable-shared=no"
            yield "--enable-static=yes"
            yield "--with-pic=yes"
            yield PPG.target.is_macos and "--disable-multi-os-directory"
            yield "--disable-docs"

    def _do_linux_compile(self):
        self.run_configure("./configure", self.c_configure_args())
        self.run_make()
        self.run_make("install")


class Openssl(ModuleBuilder):
    """
    See https://wiki.openssl.org/index.php/Compilation_and_Installation
    """

    m_include = "openssl"
    m_telltale = "{include}/openssl/ssl.h"
    m_provides = "_ssl _hashlib"

    def auto_select_reason(self):
        if PPG.target.is_macos:
            return "Required on macos"

    @property
    def url(self):
        if self.version.text.startswith("1.1.1"):
            # Not sure why URL suddenly changed for this on github...
            vfolder = self.version.text.replace(".", "_")
            return (
                self.cfg_url(self.version)
                or f"https://github.com/openssl/openssl/releases/download/OpenSSL_{vfolder}/openssl-{self.version}.tar.gz"
            )

        return f"https://github.com/openssl/openssl/releases/download/openssl-{self.version}/openssl-{self.version}.tar.gz"

    @property
    def version(self):
        # 3.5 is LTS, supported until Apr 2030 (3.0 EOL Sept 2026)
        # Stay on the 3.5 LTS line: 3.6.x and 4.0.x have shipped but are not verified for cpython builds
        # (python-build-standalone pins 3.5.x as well)
        # Check https://github.com/openssl/openssl/releases and https://endoflife.date/openssl
        return self.cfg_version("3.5.10")

    def c_configure_args(self):
        if config_args := self.cfg_configure(self.deps_lib_dir, self.deps_lib64_dir):
            yield from config_args

        else:
            yield "-v"
            yield "--openssldir=/etc/ssl"
            yield "no-shared", "no-idea", "no-tests"

    def _do_linux_compile(self):
        self.run_configure("./config", self.c_configure_args())
        self.run_make("depend")
        self.run_make()
        self.run_make("install_sw")  # See https://github.com/openssl/openssl/issues/8170


class Ncurses(ModuleBuilder):
    m_include = "ncursesw"
    m_provides = "_curses"

    xenv_CFLAGS = "-fPIC"

    @property
    def url(self):
        return self.cfg_url(self.version) or f"https://ftpmirror.gnu.org/gnu/ncurses/ncurses-{self.version}.tar.gz"

    @property
    def version(self):
        # Check https://invisible-island.net/ncurses/announce.html
        return self.cfg_version("6.6")

    def c_configure_args(self):
        if config_args := self.cfg_configure(self.deps_lib_dir, self.deps_lib64_dir):
            yield from config_args

        else:
            yield "--disable-shared"
            yield "--enable-static"
            yield "--without-ada"
            yield "--disable-db-install"
            yield "--without-manpages"
            yield "--without-progs"
            yield "--without-tests"
            yield f"--with-pkg-config-libdir={self.deps_lib_dir}/pkgconfig"
            yield "--enable-pc-files"
            yield "--with-debug=no"
            yield "--with-gpm=no"
            yield "--enable-widec"
            yield "--enable-symlinks"
            yield "--enable-sigwinch"
            yield "--without-develop"
            if PPG.target.is_linux:
                yield "--with-terminfo-dirs=/etc/terminfo:/lib/terminfo:/usr/share/terminfo"

            if PPG.target.is_macos:
                yield "--with-terminfo-dirs=/usr/share/terminfo"

    def _do_linux_compile(self):
        self.run_configure("./configure", self.c_configure_args())
        self.run_make()
        self.run_make("install")


class Readline(ModuleBuilder):
    """
    See https://github.com/Homebrew/homebrew-core/blob/HEAD/Formula/readline.rb
    Known issues:
    - linux: libreadline-dev must NOT be installed in order for static build to succeed
    """

    m_debian = "-libreadline-dev"
    m_include = "readline"
    m_telltale = "{include}/readline/readline.h"
    m_provides = "readline"

    xenv_CFLAGS = "-fPIC"

    @classmethod
    def candidate_modules(cls):
        return [Ncurses]

    @property
    def url(self):
        # 🐞 Known issue: plain http, with no checksum: a tampered download would go unnoticed, use https as for the other modules
        return self.cfg_url(self.version) or f"http://ftpmirror.gnu.org/gnu/readline/readline-{self.version}.tar.gz"

    @property
    def version(self):
        # Patched tarballs (e.g. "8.2.13") are available on the GNU FTP when patches accumulate
        # 8.3 has official patches 001-003 pending, not rolled up yet: watch for a readline-8.3.x tarball
        # Check https://ftpmirror.gnu.org/gnu/readline/ for available tarballs
        return self.cfg_version("8.3")

    def c_configure_args(self):
        if config_args := self.cfg_configure(self.deps_lib_dir, self.deps_lib64_dir):
            yield from config_args

        else:
            yield "--enable-shared=no"
            yield "--enable-static=yes"
            yield "--with-curses"
            yield "--enable-multibyte"
            yield "--disable-install-examples"
            yield "--disable-docs"
            yield "--enable-portable-binary"

    def _do_linux_compile(self):
        self.run_configure("./configure", self.c_configure_args())
        self.run_make()
        self.run_make("install")


class Sqlite(ModuleBuilder):
    """
    Known issues:
    - linux: libsqlite3-dev must be installed in order for static build to succeed
    """

    m_debian = "+libsqlite3-dev"
    m_telltale = "{include}/sqlite3.h"
    m_provides = "_sqlite3"

    xenv_CFLAGS = "-fPIC"

    def linker_outcome(self, is_selected):
        if is_selected and not runez.which("tclsh"):
            return LinkerOutcome.failed, "%s (apt install tcl)" % runez.red("needs tclsh")

        return super().linker_outcome(is_selected)

    @property
    def url(self):
        return self.cfg_url(self.version) or f"https://github.com/sqlite/sqlite/archive/refs/tags/version-{self.version}.tar.gz"

    @property
    def version(self):
        # Fix-only releases are frequent within a line, keep current; move to a new line once its .1 is out
        # (3.54.1, also used by python-build-standalone)
        # Check https://sqlite.org/changes.html (avoid withdrawn releases like 3.52.0)
        return self.cfg_version("3.54.1")

    def c_configure_args(self):
        if config_args := self.cfg_configure(self.deps_lib_dir, self.deps_lib64_dir):
            yield from config_args

        else:
            yield "--disable-shared"
            yield "--disable-tcl"
            yield "--disable-readline"

    def _do_linux_compile(self):
        self.run_configure("./configure", self.c_configure_args())
        self.run_make()
        self.run_make("install")


class Uuid(ModuleBuilder):
    """
    Known issues:
    - linux: uuid-dev must be installed in order for static build to succeed
    """

    m_debian = "+uuid-dev"
    m_include = "uuid"
    m_telltale = "{include}/uuid/uuid.h"
    m_provides = "_uuid"

    xenv_CFLAGS = "-fPIC"

    @property
    def url(self):
        return self.cfg_url(self.version) or f"https://sourceforge.net/projects/libuuid/files/libuuid-{self.version}.tar.gz"

    @property
    def version(self):
        # Standalone libuuid (not util-linux), project is mostly dormant
        # Check https://sourceforge.net/projects/libuuid/files/
        return self.cfg_version("1.0.3")

    def c_configure_args(self):
        if config_args := self.cfg_configure(self.deps_lib_dir, self.deps_lib64_dir):
            yield from config_args

        else:
            yield "--enable-shared=no"
            yield "--enable-static=yes"
            yield "--with-pic=yes"

    def _do_linux_compile(self):
        self.run_configure("./configure", self.c_configure_args())
        self.run_make()
        self.run_make("install")


class Xz(ModuleBuilder):
    m_telltale = "{include}/lzma.h"
    m_provides = "_lzma"

    def auto_select_reason(self):
        if not self.resolved_telltale:
            return "Required when lzma.h is not available"

    @property
    def url(self):
        return self.cfg_url(self.version) or f"https://downloads.sourceforge.net/project/lzmautils/xz-{self.version}.tar.gz"

    @property
    def version(self):
        # 5.8.x patch releases carry security fixes (5.8.5), keep current within the line
        # Check https://github.com/tukaani-project/xz/releases
        return self.cfg_version("5.8.5")

    def c_configure_args(self):
        if config_args := self.cfg_configure(self.deps_lib_dir, self.deps_lib64_dir):
            yield from config_args

        else:
            yield "--enable-shared=no"
            yield "--enable-static=yes"
            yield "--with-pic=yes"
            yield "--disable-rpath"
            yield "--disable-dependency-tracking"
            yield "--disable-doc"
            yield "--disable-nls"
            yield "--without-libintl-prefix"

    def _do_linux_compile(self):
        self.run_configure("./configure", self.c_configure_args())
        self.run_make()
        self.run_make("install")


class Zlib(ModuleBuilder):
    """
    Known issues:
    - linux: needs zlib1g-dev installed (even for a static build)
    """

    m_debian = "!zlib1g-dev"
    m_telltale = "{include}/zlib.h"
    m_provides = "zlib"

    xenv_CFLAGS = "-fPIC"

    def auto_select_reason(self):
        if PPG.target.is_macos and self.setup.python_spec.version < "3.8":
            return "Required for versions prior to 3.8"

    @property
    def url(self):
        return self.cfg_url(self.version) or f"https://zlib.net/fossils/zlib-{self.version}.tar.gz"

    @property
    def version(self):
        # 1.4 fixes several CVEs, its breaking changes are CMake/MSVC/Cygwin only (we use ./configure)
        # python-build-standalone moved to 1.4 as well
        # Check https://zlib.net/ and https://github.com/madler/zlib/releases
        return self.cfg_version("1.4")

    def c_configure_args(self):
        if config_args := self.cfg_configure(self.deps_lib_dir, self.deps_lib64_dir):
            yield from config_args

        else:
            yield "--static"

    def _do_linux_compile(self):
        self.run_configure("./configure", self.c_configure_args())
        self.run_make()
        self.run_make("install")


class Zstd(ModuleBuilder):
    """
    Newer compression format present in most 3.14+ builds
    """

    m_telltale = "{include}/zstd.h"  # No m_debian: libzstd-dev is not needed to compile zstd, and doesn't get in the way
    m_provides = "_zstd"

    xenv_CFLAGS = "-fPIC"

    def auto_select_reason(self):
        if self.setup.python_spec.version >= "3.14":
            if PPG.target.is_macos:
                return "Required for 3.14 and up"  # Well, "expected" anyway
            if not self.resolved_telltale:
                return "Required for 3.14 and up"

    @property
    def url(self):
        return (
            self.cfg_url(self.version) or f"https://github.com/facebook/zstd/releases/download/v{self.version}/zstd-{self.version}.tar.gz"
        )

    @property
    def version(self):
        # 1.6.0 was released early as a CVE fix (CVE-2026-124851), upstream "highly recommends" it
        # python-build-standalone moved to 1.6.0 as well
        # Check https://github.com/facebook/zstd/releases
        return self.cfg_version("1.6.0")

    def _do_linux_compile(self):
        # Static library only: with a shared one in deps/lib, `-lzstd` would link it, and `_zstd` would then load whatever
        # libzstd.so.1 the host has at runtime (possibly older, eg: 1.4.8 lacks ZSTD_defaultCLevel, and `_zstd` fails to import)
        # Notably, this does not build when given a relative path.
        prefix = f"prefix={os.path.abspath(self.deps)}"
        self.run_make("-C", "lib", "libzstd.a-release", prefix)
        self.run_make("-C", "lib", "install-static", "install-includes", "install-pc", prefix)


class Mpdec(ModuleBuilder):
    """
    Since 3.15 (gh-115119), cpython no longer falls back to its bundled libmpdec: without one, `_decimal` is silently skipped
    3.14 still falls back, but to a deprecated (and older) bundled copy, so we build it there too
    """

    m_telltale = "{include}/mpdecimal.h"  # No m_debian: libmpdec-dev is not needed to compile mpdecimal, and doesn't get in the way
    m_provides = "_decimal"

    xenv_CFLAGS = "-fPIC"

    def auto_select_reason(self):
        if self.setup.python_spec.version >= "3.14":
            if PPG.target.is_macos:
                return "Required for 3.14 and up"
            if not self.resolved_telltale:
                return "Required for 3.14 and up"

    @property
    def url(self):
        return self.cfg_url(self.version) or f"https://www.bytereef.org/software/mpdecimal/releases/mpdecimal-{self.version}.tar.gz"

    @property
    def version(self):
        # Check https://www.bytereef.org/mpdecimal/download.html
        return self.cfg_version("4.0.1")

    def c_configure_args(self):
        if config_args := self.cfg_configure(self.deps_lib_dir, self.deps_lib64_dir):
            yield from config_args

        else:
            yield "--disable-shared"

        yield "--disable-cxx"

    def _do_linux_compile(self):
        self.run_configure("./configure", self.c_configure_args())
        self.run_make()
        self.run_make("install")
