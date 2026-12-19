# Releasing `agent-trace`

Releases are published to PyPI via GitHub Actions **Trusted Publishing (OIDC)** — no API tokens are stored in the repository.

## One-Time Setup (Manual)

1. **Create GitHub Environments** (Repository → Settings → Environments):
   - `testpypi` (optional manual dry-run environment)
   - `pypi` (add required reviewers / deployment branch or tag protection for `v*`)
2. **Register Trusted Publisher on PyPI** (https://pypi.org/manage/account/publishing/):
   - PyPI Project Name: `agent-trace`
   - Owner: `boumazough`
   - Repository: `agent-trace`
   - Workflow name: `release.yml`
   - Environment name: `pypi`
3. *(Optional)* Repeat on **TestPyPI** (https://test.pypi.org/manage/account/publishing/) with environment name `testpypi`.

## TestPyPI Dry Run (Manual Dispatch)

From GitHub → Actions → **Release** → **Run workflow** (keeps `publish_testpypi = true`).

## Cutting a Release

1. Update `version` in `pyproject.toml`, `src/agent_trace/__init__.py`, and `CHANGELOG.md`.
2. Merge release PR to `main` and confirm CI is green.
3. Tag and push:
   ```bash
   git checkout main
   git pull origin main
   git tag -a v0.1.0 -m "agent-trace 0.1.0"
   git push origin v0.1.0
   ```
4. Watch the **Release** workflow build, test, and publish to PyPI.
