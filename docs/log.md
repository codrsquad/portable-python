# Knowledge Bundle Update Log

## 2026-12-03

* **Update**: [Configuration](/configuration/portable-python-yml.md): removed the `{module}-debian` key, which doesn't exist (the debian package of a module is declared in code, via `m_debian`).
* **Update**: [External modules](/modules/external-modules.md): `Zstd` and `Mpdec` have no Linux dev package constraint (they compile from source without it).
* **Update**: [Module checks](/concepts/module-checks.md) and [configuration](/configuration/portable-python-yml.md): the build-info manifest records compiled sub-modules and `required-modules`, used by `inspect`.
* **Update**: [Module checks](/concepts/module-checks.md) and [inspect](/cli/inspect.md): smoke test markers in the `inspect` report, strict checks for pythons built by portable-python (via their manifest), `-m` replaces the default module list.
* **Creation**: Added [module checks](/concepts/module-checks.md): python modules of a fresh build are smoke tested, strictly for what the build provides (`m_provides`, `cpython-required-modules`), with a warning for the rest.
* **Update**: [Folder masking](/concepts/folder-masking.md): `isolate-usr-local` defaults to `auto` on macOS, which masks `/usr/local` only when Homebrew is installed there, and `none` turns isolation off.
* **Update**: [Configuration](/configuration/portable-python-yml.md): documented the remaining config keys (`cpython-clean`, `cpython-symlink`, `cpython-validate-script`, `cpython-check-venvs`, `cpython-pep668-externally-managed`, `allowed-system-libs`, `isolate-usr-local`, `env`, `manifest`, `compiled-by`) and the `-{platform}` suffix of the cleanup globs.
* **Update**: [Folder masking](/concepts/folder-masking.md): masking is opt-in via `isolate-usr-local`, and covers `/usr/local/{etc,include,lib,opt}`.
* **Update**: [Configuration](/configuration/portable-python-yml.md): documented `allow-homebrew`.
* **Update**: [Cpython](/architecture/cpython.md): `sysconfig` refers to the C++ compiler by name rather than by its build host path, and compiler wrappers recorded in `sysconfig` are reported with a warning.

## 2026-10-09

* **Update**: [Configuration](/configuration/portable-python-yml.md): `{module}-configure` substitutes `$lib_dir` and `$lib64_dir` (not `$deps_lib`), and its value is split into separate args.
* **Creation**: Added the [type checker findings](/typecheck-findings.md) report.
* **Update**: The changelog moved out of the bundle, to `CHANGELOG.md` at the repo root (shipped in the sdist, like `README.rst`); [release process](/release.md) and the index point there.
* **Update**: [CI/CD](/guides/ci-cd.md): the `linters` job and the release gate run the type checkers.
* **Update**: `BuildSetup` takes a `PythonSpec` (via `required_python_spec()`) in [BuildSetup](/architecture/build-setup.md), and `m_telltale` is a space-separated `str` in [telltale detection](/concepts/telltale-detection.md).

## 2026-10-08

* **Update**: Listed the type checker tox envs (`tox -e <typechecker>`) in [local development](/guides/local-development.md).

## 2026-08-20

* **Update**: Bumped SQLite to 3.53.4 and gettext-tiny to 0.3.3, and recorded the stay-put rationale for LibFFI, OpenSSL and Readline in their `version` property comments (per the [bump components playbook](/guides/bump-components.md)).

## 2026-06-23

* **Creation**: Added the [release process](/release.md) playbook and the changelog.
* **Creation**: Added the [bump component versions](/guides/bump-components.md) guide.
* **Update**: Pulled two verified facts in from the project wiki — the relativization tools (`patchelf` / `install_name_tool`) and `--prefix` / `--enable-shared` support ([PythonInspector](/architecture/python-inspector.md)), and the `#sha256=` download-checksum URL fragment ([configuration](/configuration/portable-python-yml.md)). Skipped the wiki's `sources:` download-url design — it's an unimplemented draft.
* **Update**: Trimmed the CLI pages — dropped the per-command option tables (which mirror `--help`) for purpose + non-obvious gotchas + examples, pointing at `--help` for the full flag list.
* **Update**: Reshaped the six architecture `type: Class` pages — dropped the `# Schema` member tables (which mirrored code and risked drift) for a condensed mental-model + "worth knowing" framing; the code stays authoritative for the API.
* **Update**: Removed the `resource:` frontmatter field from all concept files — unrendered, unreferenced by any tooling, and brittle (GitHub URLs). Source is pointed to inline in the prose instead. The bundle now contains no `github.com` repo links.
* **Update**: Removed the `# Citations` sections from all concept files — they duplicated the `resource:` frontmatter and inline source mentions, and added brittle GitHub-URL boilerplate that nothing referenced. Source pointers now live only in `resource:` and inline prose.
* **Update**: Inverted the `docs/` ↔ `CLAUDE.md` relationship — `CLAUDE.md` is now a thin pointer into the bundle. Folded the test-harness and code-style notes into [local development](/guides/local-development.md), and removed all back-references to `CLAUDE.md` from `docs/`.
* **Update**: Promoted `docs/` to the authoritative documentation; folded in and removed the root `ARCHITECTURE.md`, `CONFIGURATION.md`, and `DEVELOP.md`.
* **Creation**: Added guides for [CI/CD](/guides/ci-cd.md), [adding a config option](/guides/add-a-config-option.md), [fixing a portability issue](/guides/fix-a-portability-issue.md), and [bumping python support](/guides/bump-python-support.md).
* **Update**: Dropped the default-version column from the [external modules reference](/modules/external-modules.md) to avoid drift; it now points at `cfg_version()` in source and [`build-report`](/cli/build-report.md).
* **Creation**: Added the [ppp-marker prefix](/concepts/ppp-marker.md) concept.
* **Update**: Centralized the `ppp-marker` explanation there; build layout, PPG, Cpython, and configuration now link to it instead of repeating it.
* **Creation**: Established the portable-python knowledge bundle in OKF format.
* **Creation**: Added the [Overview](/overview.md).
* **Creation**: Added the [Concepts](/concepts/index.md) section (portability, static linking, telltale detection, folder masking, build layout).
* **Creation**: Added the [Architecture](/architecture/index.md) section covering the core classes (`PPG`, `BuildSetup`, `ModuleBuilder`, `PythonBuilder`, `Cpython`, `Config`, `PythonInspector`).
* **Creation**: Added the [CLI](/cli/index.md) reference for all subcommands.
* **Creation**: Added the [External Modules](/modules/index.md) reference.
* **Creation**: Added the [Configuration](/configuration/index.md) section.
* **Creation**: Added the [Guides](/guides/index.md) section (building, adding a module, local development).
