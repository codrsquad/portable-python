# portable-python — repo context

portable-python is a command line tool and a library. It compiles CPython into an archive that works
from any folder, on Linux and macOS, and tells whether an existing python installation is portable.

## Docs — read before diving into the code

- **[`docs/`](./docs/index.md)** — how the repo works inside, start there.
- **[`guide/`](./guide/index.md)** and [`README.md`](./README.md) — for users. Update them when changing
  what users see: a command, an option, the output, a setting. `tox -e guide` checks that it builds.

## Working notes

- Tests: `.venv/bin/pytest`, or `tox`, which is what CI calls. They only do dry runs: a change to how
  something compiles also needs a [real build](./docs/contributing.md#try-a-real-build).
- Look in `runez` before writing a helper for files, running programs, logging or versions.
- Before adding or changing an external module, read [`docs/modules.md`](./docs/modules.md). Before
  bumping one, read [`docs/bump-components.md`](./docs/bump-components.md).
- Before changing what happens after `make install`, read
  [`docs/relocatable.md`](./docs/relocatable.md).
- Before adding or reading a setting, read [`docs/config.md`](./docs/config.md): a value for a platform
  wins over a general one, whatever the file.
- `rg 🐞` lists the known issues. Found something wrong that you won't fix now? Mark it, see
  [known issues](./docs/contributing.md#known-issues).
- Keep the top section of [`CHANGELOG.md`](./CHANGELOG.md) current, with what users will notice.
