![KeyShield Cover](.assets/KeyShield_cover.png)

# KeyShield

[![Latest release](https://img.shields.io/github/v/release/memostudycode/KeyShield)](https://github.com/memostudycode/KeyShield/releases/latest)

**Proactive Local Protection Against API Key Leakage for AI Developers**

![API Keys: protection](https://img.shields.io/badge/API%20Keys-protection-red?style=flat-square&color=pink) ![Python: 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue?style=flat-square&logo=python) ![Feature: Pop-up & Terminal Warning](https://img.shields.io/badge/Feature-Pop--up%20%26%20Terminal%20Warning-purple?style=flat-square) ![GUI: Tkinter](https://img.shields.io/badge/GUI-Tkinter-green?style=flat-square)

---

- Read [README.md](README.md) for project overview
- Read [README_detailed.md](README_detailed.md) for technical documentation
- Read [TRY_ME.md](TRY_ME.md) to quick start
- Read [NEWS.md](NEWS.md) for ongoing insights

---

## Description

Lightweight security tool that detects supported API-key patterns in local files and staged Git content, with optional read-only GitHub Actions scanning for pull request changes.

## Technology & Category Tags

**Tags:** Security, Developer Tools, AI/ML, DevSecOps, Open Source

**Tech Stack:** Python, FastAPI, watchdog, tkinter, regex

## Problem

Individual AI developers face significant security risks with API key management:

- **Post-hoc scans** can find exposed secrets only after a commit or push, when credentials may already have been accessible
- **Credential theft tools** in the wild can rapidly scrape, validate, and misuse exposed keys from public repositories
- **No lightweight local solutions** exist that continuously monitor file changes without invasive keyboard logging

## Solution

KeyShield provides **proactive, local prevention** rather than retrospective detection:

- **File Monitor** - Watches files and displays a warning when a recognized key pattern is found. It does not block edits, pushes, or uploads.
- **Git Pre-Commit Hook** - Blocks a commit when recognized key patterns occur in staged file content.

**Key principle**: KeyShield only scans file content and never records or monitors keyboard input.

## Key Features

- **Known API-Key Pattern Recognition** - Checks patterns associated with OpenAI, Anthropic, OpenRouter, Groq, xAI, Fireworks AI, Google, Cohere, Hugging Face, Mistral, Together AI, Perplexity, Replicate, and Tavily
- **File-Monitor Alerts** - Terminal and native Windows popup warnings with file path, provider type, and masked secret
- **Git Pre-Commit Blocking** - Automatically blocks commits containing exposed secrets
- **GitHub Actions PR Scanning** - Optionally scans eligible changed text files using the read-only GitHub API integration; reports finding metadata without exposing secret values
- **Zero Persistence** - No database, no login, never stores or logs your secrets
- **Lightweight & Fast** - Minimal dependencies, instant detection on file save

### Detection Scope

KeyShield recognizes specific token shapes; it is not a universal credential scanner.

- Most provider-prefix patterns require a 20-character-or-longer alphanumeric body with estimated Shannon entropy of at least 3.5 bits per character.
- Provider-specific checks include Anthropic's `sk-ant-api03-` format, Google's 35-character `AIza` body, Hugging Face's 34-character `hf_` body, and 40-character Cohere values in a `cohere` or `CO_API_KEY` assignment.
- Token boundaries prevent hyphenated prose such as `sk-learn-is-great-tool` from being treated as a key.
- These heuristics can miss new or unusual credentials and may flag random-looking identifiers. See [README_detailed.md](README_detailed.md) for format details.

---

## Quick Start

**For a complete hands-on testing guide, see [TRY_ME.md](TRY_ME.md)**

### Installation

```bash
# Clone the repository
git clone https://github.com/memostudycode/KeyShield.git
cd KeyShield

# Create a virtual environment (recommended)
python -m venv .venv

# Activate the virtual environment
# On Windows:
.venv\Scripts\activate
# On Linux/Mac:
source .venv/bin/activate

# Install KeyShield and its runtime dependencies
python -m pip install .
```

### Run Real-Time Monitor

```bash
keyshield-monitor
```

Run this from the directory you want to watch. Desktop alerts require a graphical
session and Python with Tkinter (e.g. `python3-tk` on Ubuntu). The web UI can
run without either.

The monitor watches source files under the current directory, excluding common generated and dependency directories. It warns on file saves and atomic replacements; it does not prevent the change.

Files the monitor cannot scan are reported with a one-line reason naming only the path — for example `Skipped binary file: <path>`, `Skipped symlinked file: <path>`, `Skipped oversized file (<size>+ bytes): <path>` (over 2 MiB), or `Could not read '<path>': <error>` for unreadable files. Directory and staged-file scans list each skipped entry as `<path> (binary file)`, `<path> (oversized file)`, `<path> (unreadable)`, or `<path> (symlink)` under "Files not scanned:". File contents and secret values are never shown in skip messages. Unsupported extensions and excluded directories are not scanned and are not listed individually, so clean scans stay concise.


### Install and Test the Git Pre-Commit Hook

Install KeyShield into the Python environment that Git will use. A virtual environment is optional:

```powershell
python -m pip install --user .
```

In the repository where you want protection, install the hook. Set `$KeyShieldPath`
to the KeyShield source checkout if the target repository is different:

```powershell
$KeyShieldPath = "C:\path\to\KeyShield"
New-Item -ItemType Directory -Force .git\hooks | Out-Null
Copy-Item "$KeyShieldPath\pre_commit_hook.py" .git\hooks\pre-commit
```

To verify it, stage a temporary file containing a **fake** key. The commit should be blocked:

```powershell
python -c "from pathlib import Path; from secrets import token_urlsafe; Path('.keyshield-hook-test.txt').write_text('OPENAI_API_KEY=' + 'sk-' + token_urlsafe(18) + 'A1')"
git add -- .keyshield-hook-test.txt
git commit -m "test KeyShield pre-commit hook"
```

After confirming the commit was blocked, remove the temporary file and stage its removal:

```powershell
Remove-Item .keyshield-hook-test.txt
git add -u -- .keyshield-hook-test.txt
```

Do not use a real API key for this test.

Commits in the target repository are scanned when the hook is installed and KeyShield
is available in the Python environment that Git invokes. The hook checks staged
content and blocks only recognized patterns.

### Read-only GitHub Pull Request API

The optional `.github/workflows/keyshield-pr-scan.yml` workflow runs on
`pull_request` events when a PR is opened, synchronized, reopened, or marked
ready for review. It uses the automatically generated `GITHUB_TOKEN` to read PR
metadata and the changed-file inventory from the base repository's GitHub REST
API. It scans eligible files in the local PR checkout with KeyShield's existing
detection engine; API patches are never used as file content.

The workflow grants only `contents: read` and `pull-requests: read`. It needs no
personal access token, repository secret, or write permission. API mode reads
the token from `GITHUB_TOKEN`; never pass it as a command-line argument or
commit it. For example, from the trusted KeyShield checkout:

```bash
python -m keyshield.pr_scan \
  --repo-root "$GITHUB_WORKSPACE/pr-target" \
  --repo-owner "$GITHUB_REPOSITORY_OWNER" \
  --repo-name "${GITHUB_REPOSITORY#*/}" \
  --pull-number "$PR_NUMBER"
```

Only added, modified, and renamed UTF-8 text files up to 1 MiB are scanned.
Deleted files, symlinks, binary/non-UTF-8 files, and oversized files are
skipped. `keyshield:ignore` comments suppress matching findings on their line.
The Actions summary reports PR metadata, changed-file and finding counts, and
only each finding's filename, line, and provider—never the detected value.
Unsuppressed findings fail the job. API, metadata, or changed-file inventory
errors also fail the job rather than being reported as a clean scan. The API
client rejects inventories that reach GitHub's 3,000-file cap and limits each
response to 10 MiB.

The workflow checks out the scanner from the PR base separately from the PR
head checkout; PR code is treated only as data and is not executed. The initial
workflow update must run against a base revision that already contains API
mode, otherwise the trusted base scanner will reject the API-mode arguments and
fail closed. See [the detailed workflow setup and security notes](README_detailed.md#github-actions-pull-request-scan).

### Demo Application

**Platform:** Local deployment (FastAPI + uvicorn)

**Access:** Run `keyshield-web` and open `http://127.0.0.1:8000`. Check
`/health` for `{"status":"ok"}`. The command defaults to `app.main:app` and accepts
Uvicorn options, for example `keyshield-web --port 8080`.

The web UI sends pasted text to the local FastAPI process for masking. By default, the service listens only on this computer.

---

### Running Results

**Desktop Alert Popup:**

![Alert Screenshot](.assets/alert_screenshot.png)

![Alert Screenshot 2](.assets/alert_screenshot_2.png)

**Web UI with Sample Keys:**

![KeyShield Web UI](.assets/keyshield_web_ui.png)


### KeyShield's Unique Selling Proposition

1. **Proactive vs Reactive**: Can flag recognized patterns in local files or staged content before a commit
2. **Local Operation**: Runs on the local machine and requires no cloud service
3. **Immediate Feedback**: Desktop popups provide instant awareness
4. **Privacy-First**: No keyboard logging, zero persistence
5. **Developer-Friendly**: Simple setup, minimal dependencies

## Future Prospects

### Scalability
- **Platform Expansion**: Linux/Mac desktop notifications, mobile companion app
- **Provider Expansion**: Add support for cloud providers (AWS, Azure, GCP)
- **Enterprise Features**: Team collaboration, policy enforcement, audit trails
- **CI/CD Integration**: GitHub Actions, GitLab CI, Jenkins plugins

### Impact Potential
- **Security Impact**: Improve early awareness of supported API-key patterns for individual developers
- **Developer Productivity**: Eliminate remediation time spent on leaked credentials
- **Open Source Community**: Foster a security-first culture in AI development
- **Educational Value**: Raise awareness about secret management best practices

### Growth Strategy
- **Phase 1**: Open source MVP with core features (current)
- **Phase 2**: Community building, contributor onboarding, pattern library expansion
- **Phase 3**: Pro tier launch with premium features
- **Phase 4**: Enterprise features and partnerships with LLM providers

## Security & Privacy

- **Zero Persistence**: Secrets are never stored, logged, or cached
- **Local Processing**: The browser sends text to the local FastAPI process; the app does not persist requests
- **No Keyboard Logging**: Only scans file content, never monitors input
- **Masked Output**: API responses only return masked values

## Limitations

- Hackathon MVP prototype
- Currently optimized for Windows (tkinter popups)
- Detects known API-key patterns using heuristics; it is not a guarantee that every credential will be found
- The monitor warns only; the pre-commit hook blocks commits only when installed
- Manual intervention is required to mask files in place

## Documentation

For detailed technical documentation, API reference, testing instructions, and project structure, see [README_detailed.md](README_detailed.md)


For a quick hands-on testing guide, see [TRY_ME.md](TRY_ME.md)

video isn't available yet.

For slide presentation,click https://github.com/memostudycode/KeyShield/blob/main/KeyShield_Slide_Deck.pdf

## Contributing

Contributions are welcome from experienced developers and first-time contributors.
You can help improve detector coverage and reliability, add tests, strengthen the
FastAPI and monitor behavior, improve documentation, or participate in responsible
security research.

Start with [CONTRIBUTING.md](CONTRIBUTING.md) for development setup, testing,
issue discovery, and the fork and pull-request workflow. Please follow
[CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md), and use [SUPPORT.md](SUPPORT.md) to find
the right place for questions or assistance. Suspected vulnerabilities must follow
the private reporting process in [SECURITY.md](SECURITY.md).

Substantial changes should be discussed before implementation. The project
maintainer retains final authority over pull-request acceptance and merging,
project direction, releases, and official contributor responsibilities.

## License

Apache-2.0 LICENSE

## Team

I finished it with my agents team.

![Work Distribution](.assets/work_distribution.png)

## Acknowledgments

Built for AMD Developer Hackathon : ACT III Hackathon in 2026.

![AMD_Developer_Hackathon_ACT_III](.assets/AMD_Developer_Hackathon_ACT_III.png)

## Fun fact

I got blocked by my own KeyShield hook while committing the demo fake secrets for this project. It works exactly as designed!

![Fun fact](.assets/Fun%20fact.png)

**False positive issue caused commit block was tackled.**
