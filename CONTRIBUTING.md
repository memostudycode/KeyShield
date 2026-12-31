# Contributing to KeyShield

Thank you for your interest in improving KeyShield. Contributions from experienced
developers and first-time contributors are welcome.

You can contribute code, tests, documentation, detector coverage, reliability
improvements, or security research. Thoughtful bug reports and constructive reviews
are valuable contributions too.

## Before you start

- Read the [README](README.md) and [detailed project documentation](README_detailed.md).
- Review [SECURITY.md](SECURITY.md) before discussing or reproducing a vulnerability.
- Read [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) and help keep collaboration respectful
  and inclusive.
- Search existing issues before opening a new one. If an issue already exists, add
  useful context instead of creating a duplicate.
- For a substantial change, discuss it in an issue first. This gives the maintainer
  and the community an opportunity to clarify scope, behavior, and testing needs before
  implementation.

## Finding or proposing issues

Use GitHub Issues to find work or propose ideas:

- Use the bug report template for reproducible problems.
- Use the feature request template for proposed behavior or enhancements.
- If no suitable issue or template exists, open an issue with a clear description and
  enough detail for others to reproduce or evaluate it.

Do not include API keys, credentials, private data, or sensitive reproduced content
in issue reports. Use clearly fake values in examples and test data.

## Development setup

KeyShield requires Python 3.10 or newer.

```bash
git clone https://github.com/<your-github-username>/KeyShield.git
cd KeyShield

python -m venv .venv
```

Activate the virtual environment:

```bash
# Linux or macOS
source .venv/bin/activate

# Windows Command Prompt
.venv\Scripts\activate.bat

# Windows PowerShell
.venv\Scripts\Activate.ps1
```

Install the project and its test and lint dependencies:

```bash
python -m pip install -e ".[test,lint]"
```

Runtime-only setup is also described in [TRY_ME.md](TRY_ME.md). The existing
development configuration defines package dependencies in `pyproject.toml`.

## Running tests and lint checks

Run the complete pytest suite:

```bash
python -m pytest -q
```

Run the Ruff check used by the test workflow:

```bash
python -m ruff check app keyshield tests pre_commit_hook.py
```

For targeted test runs:

```bash
python -m pytest -q tests/test_detector.py
python -m pytest -q tests/test_detector.py -k "anthropic"
python -m pytest -q tests/test_api.py tests/test_github_api.py tests/test_pr_scan.py
```

Tests use fake values generated at runtime. Do not add real credentials or
key-shaped literals to tests or documentation. The hands-on setup and fake-key
examples are available in [TRY_ME.md](TRY_ME.md).

## Fork and branch workflow

1. Fork the repository from GitHub.
2. Clone your fork and add the project repository as `upstream` if you intend to keep
   your fork synchronized.
3. Create a focused branch from the default branch:

   ```bash
   git checkout -b docs/short-description
   ```

   Use a short branch name that describes the change, such as `fix-detector-match`,
   `test-pr-scan`, or `docs-security-guide`.
4. Make the smallest coherent set of changes and add or update tests when behavior
   changes.
5. Run the relevant pytest and Ruff checks locally.
6. Commit the change with a descriptive message and push the branch to your fork.
7. Open a pull request against the project repository's default branch.

Keep unrelated changes out of a pull request. Rebase or update the branch as
requested during review, without rewriting published project history unless the
maintainer asks for it.

## Pull request expectations

A pull request should:

- explain the problem or opportunity;
- describe the implementation and testing performed;
- link relevant issues;
- include focused tests for new or corrected behavior;
- avoid real secrets and sensitive test data;
- document user-visible or developer-facing behavior changes; and
- remain reasonably scoped for review.

Complete the checklist in the pull request template. Draft pull requests are welcome
when early feedback would help, especially for substantial changes.

## Review and maintainer authority

Maintainers may request changes, additional tests, documentation, or scope reduction.
Pull requests may receive comments or updates before they are ready to merge.

The project maintainer retains final authority over accepting or rejecting pull
requests, merging changes, project direction, releases, and official contributor
responsibilities. No response or review comment should be interpreted as a guarantee
of acceptance or assignment.

## Ways to help

Useful areas include:

- detector correctness and provider coverage;
- false-positive and false-negative tests;
- reliability and error handling;
- FastAPI and file-monitor testing;
- pre-commit and GitHub Actions behavior;
- documentation, examples, and accessibility;
- security analysis and responsible vulnerability research; and
- issue triage and pull request review.

Security reports must follow [SECURITY.md](SECURITY.md), not an ordinary public issue.
