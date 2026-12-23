# Versioning & Git Workflow

- **Branching:** `main` tracks verified releases. Develop new features/fixes on `feat/<name>` or `fix/<name>` branches and merge into `main` only after `pytest` and `scripts/run_acceptance.py` pass.
- **Tagging:** Tag every pushable milestone with SemVer (`vMAJOR.MINOR.PATCH`), e.g.:
  ```powershell
  git tag -a v0.1.0 -m "Release v0.1.0"
  git -c http.sslBackend=openssl push origin main --tags
  ```
- **Changelog:** Update `CHANGELOG.md` and `VERSION` before tagging a new release.
- **Before pushing:**
  1. Run `python scripts/run_acceptance.py` and `python -m pytest tests/ -v`.
  2. Confirm `git status` shows no `.env`, `certs/`, `*.db`, `data/`, or `*.pt` files.
  3. Commit changes clearly, bump `VERSION` if releasing, and tag before pushing.
