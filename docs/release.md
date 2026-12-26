# Release

Pushing a version tag publishes to PyPI, there's nothing else to run.

1. Compare the top section of `CHANGELOG.md` with what changed: `git diff <last tag>..main`. Name it
   after the version. If it needs work, merge that first.

2. Pick the version: a patch for fixes, component bumps and docs, a minor one for new features, a major
   one if something that worked no longer does.

3. On a clean and up to date `main`:

   ```shell
   git tag v2.3.2
   git push origin v2.3.2
   ```

Agents: ask which version, suggest a patch, and get an OK on these two commands before running them.

The [guide](../guide/index.md) is published from `main`, not by a release.
