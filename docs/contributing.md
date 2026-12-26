# Contributing

Contributions are welcome. Versions come from git tags, via `setuptools-scm`.

```shell
uv sync
.venv/bin/portable-python build-report
.venv/bin/pytest tests
```

[runez](https://github.com/codrsquad/runez) provides most of what's needed for files, running programs,
logging, versions and the command line. Look there before writing a helper.

## Tests

Tests don't compile anything. Most use `--dryrun`, and look at what would be done, via the `cli` fixture
from `runez`. HTTP calls are blocked in `tests/conftest.py`. Coverage should stay at 100%.

`tox` runs everything, `tox list` shows what else there is:

- `tox -e reformat` fixes the format of code and markdown.
- `tox -e guide -- serve` shows the [guide](../guide/index.md) in a browser, as it will be published.
- `tox -e links` checks all links. Add `-- --offline` to leave out those to the web.
- `tox -e ty`, or any other type checker, checks types. `basedpyright` isn't run in CI: it's too noisy.

## Try a real build

Dry runs don't tell if something compiles. The `portable-python.yml` in this repo is made for trying
things out: it keeps one build folder per version, and reads your own settings from `pp-dev.yml`, which
git ignores.

With `PP_X_DEBUG` set, folders aren't emptied, and modules that can't be compiled don't stop the build.
`PP_X_DEBUG=direct-finalize` compiles nothing: it only runs what comes after, on an existing build.

`portable-python` can also run in a debugger, start it from `.venv/bin/portable-python`.

## Build for Linux

The `Dockerfile` has all that's needed. In the container, `portable-python` runs the code of this repo:

```shell
docker build -t portable-python-jammy .
docker run -it -v ./:/src/ portable-python-jammy
portable-python build 3.15.3
```

## Supported Python versions

Two things have a version range: the Python that portable-python runs on, and those that it can build.

- **Runs on**: `requires-python`, the classifiers and the type checker settings in `pyproject.toml`, the
  `envlist` in `tox.ini`, and the matrix in `.github/workflows/tests.yml`.
- **Can build**: `CPythonFamily.min_version`, in `versions.py`. It only limits what `list` shows,
  `build` tries any version.
- **🐞 Known issue:** `min_version` is still 3.9, which gets no more updates since October 2025. There's
  also code left for older ones: search for `"3.7"` and `"3.8"`, and see `PGO_TESTS` in `cpython.py`.

## Known issues

Something wrong that isn't fixed yet is marked with a 🐞, where one would need to know about it: in the
guide if users are affected, or else in these docs or in the code. `rg 🐞` finds them all. Remove the
marker with the fix.

What can't work because of a library or a platform isn't a 🐞. It's in the docstring of the
[external module](./modules.md).

## CI

GitHub workflows only call `tox` environments, except for uploading coverage to Coveralls. A
[release](./release.md) runs the tests and linters again, then publishes to PyPI. No token is stored
anywhere: PyPI trusts the `release` environment of this repo.
