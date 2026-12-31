![KeyShield Logo](.assets/KeyShield_logo.png)

# KeyShield

KeyShield is a local tool that detects known API-key patterns in source text, masks values pasted into its UI, and can block commits when its pre-commit hook is installed. It does not block pushes or uploads.

![Easy: to use](https://img.shields.io/badge/Easy-to%20use-yellow?style=flat-square) ![API Keys: protection](https://img.shields.io/badge/API%20Keys-protection-red?style=flat-square&color=pink) ![Python: 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue?style=flat-square&logo=python) ![Feature: Pop-up & Terminal Warning](https://img.shields.io/badge/Feature-Pop--up%20%26%20Terminal%20Warning-purple?style=flat-square) ![GUI: Tkinter](https://img.shields.io/badge/GUI-Tkinter-green?style=flat-square)


---

- Read [README.md](README.md) for project overview and market analysis
- Read [README_detailed.md](README_detailed.md) for technical documentation
- Read [TRY_ME.md](TRY_ME.md) to quick start
- Read [NEWS.md](NEWS.md) for ongoing insights

---


## Current Situation

For individual AI developers working with large language models, API keys are critical and sensitive credentials. KeyShield provides a local file warning and an optional Git pre-commit check.

The first category consists of post-hoc scanning tools. They only inspect code repositories after files have been committed and pushed online. These tools work purely as remediation measures rather than preventive safeguards. They cannot intercept risks at the source, on the developer's local machine, before code upload happens. By the time the scan finds exposed keys, the credentials may already have been harvested.

The second category of tools is built to verify whether leaked API credentials remain functional. Beyond that, many high-star open-source utilities focus on credential theft tactics, such as keystroke monitoring to capture secrets as users type them in. Once secret keys are accidentally submitted to public repositories, malicious actors can leverage these popular tools to rapidly scrape, validate and misuse exposed keys, draining API quota or gaining access to private resources. These widely available scripts create substantial security threats for solo developers.

There are very few lightweight solutions that run locally and continuously monitor file changes while coding, without invasive keyboard logging.

KeyShield watches local file changes and warns when known key patterns are detected. The monitor is advisory: it does not block commits, pushes, or uploads. The separate pre-commit hook blocks commits when a known pattern occurs in the staged Git blob. KeyShield scans file content and does not record or monitor keyboard input.

## Competitive Differentiation

KeyShield is a lightweight local file monitor with a separate pre-commit check. File-monitor alerts are advisory; the pre-commit hook only checks the index content included in a commit.

## Features

- **Multi-LLM API Key Recognition**: Detects API keys from OpenAI, Anthropic, OpenRouter, Groq, xAI, Fireworks AI, Google, Cohere, Hugging Face, Mistral, Together AI, Perplexity, Replicate, and Tavily
- **File Monitoring**: Watches common source files and warns about recognized key patterns
- **Git Pre-Commit Hook**: Blocks commits when recognized patterns occur in staged file content
- **Zero Persistence**: No database, no login, and never stores or logs your secrets
- **Provider Patterns**: Provider patterns are maintained in the detector source; they are not user-configurable

## Installation

```bash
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

## Quick Start

**For a complete hands-on testing guide, see [TRY_ME.md](TRY_ME.md)**

### Run Real-Time Monitor

```bash
keyshield-monitor
```

The monitor watches source files under the current directory and warns when it finds a recognized key pattern.

### Install Git Pre-Commit Hook

```bash
cp pre_commit_hook.py .git/hooks/pre-commit
chmod +x .git/hooks/pre-commit  # Linux/Mac only
```

Now every `git commit` will be automatically scanned for secrets before proceeding.

### Manual Text Masking (Optional)

```bash
keyshield-web
```

This starts `app.main:app` on localhost without requiring Tkinter. To specify the
application explicitly, use `keyshield-web app.main:app --host 127.0.0.1 --port 8000`.
For the directory and Git scan endpoints, set `KEYSHIELD_SCAN_ROOT` to the project
directory before starting the server. A wheel installation otherwise defaults to
the directory containing the installed `app` package.

Open `http://127.0.0.1:8000` in a browser to manually paste and mask text. The web UI provides an input box on the left and displays the masked output on the right.

## Running Results

**Desktop Alert Popup:**

![Alert Screenshot](.assets/alert_screenshot.png)

![Alert Screenshot 2](.assets/alert_screenshot_2.png)

**Web UI with Sample Keys:**

![KeyShield Web UI](.assets/keyshield_web_ui.png)

## Real-Time File Monitor

Run the background file monitor to watch for secret detection in real-time:

```bash
python -m app.monitor
```

The monitor will:
- Watch files under the current directory, excluding common generated/dependency directories
- Scan files when they are modified, created, or moved into place
- Display alerts in the terminal when secrets are detected
- Show Windows desktop popup warnings with file path, provider, and masked secret
- Continue running until you press Ctrl+C

The monitor warns only. It does not block file saves, commits, pushes, or uploads.

## Git Pre-Commit Hook Setup

To block commits that contain exposed secrets, install the pre-commit hook:

```bash
# Copy the hook script to your git hooks directory
cp pre_commit_hook.py .git/hooks/pre-commit

# Make it executable (Linux/Mac)
chmod +x .git/hooks/pre-commit

# On Windows, Git will automatically make it executable
```

The pre-commit hook will:
- Automatically run before every `git commit`
- Scan all staged files for API secrets
- Block the commit if secrets are found
- Display terminal error details and Windows popup warnings
- Allow the commit only after secrets are removed or masked

**Note:** Install KeyShield into the Python environment used by Git before copying the hook. For another repository, copy `pre_commit_hook.py` from the KeyShield checkout. It reads staged blobs from the index, not working-tree copies.

## API Endpoints

### POST /api/mask

Masks API keys in the provided text.

**Request:**
```json
{
  "text": "your code with secrets here"
}
```

**Response:**
```json
{
  "masked_text": "key=sk-****",
  "count": 1,
  "findings": [
    {
      "type": "openai",
      "start": 4,
      "end": 31,
      "masked": "sk-****"
    }
  ]
}
```

Successful responses contain masked values only. Validation errors omit submitted input. Inputs over 100,000 characters get a `422` error.

### GET /api/providers

Lists all supported API key providers and their patterns.

**Response:**
```json
[
  {
    "provider": "openai",
    "prefix": "sk-",
    "example": "sk-<example>"
  },
  {
    "provider": "anthropic",
    "prefix": "sk-ant-api03-",
    "example": "sk-ant-api03-<example>"
  },
  {
    "provider": "openrouter",
    "prefix": "sk-or-v1-",
    "example": "sk-or-v1-<example>"
  },
  {
    "provider": "groq",
    "prefix": "gsk_",
    "example": "gsk_<example>"
  }
]
```

### GET /api/monitor/git

Checks staged Git blobs for secrets before commit.

**Response (safe):**
```json
{
  "status": "safe",
  "message": "No secrets found in staged files"
}
```

**Response (secrets found):**
```json
{
  "operation": "git push",
  "secrets_found": [
    {
      "file_path": "config.py",
      "provider": "openai",
      "masked_value": "sk-****",
      "line_number": null
    }
  ],
  "affected_files": ["config.py"]
}
```

### GET /api/monitor/scan

Scans current directory for secrets.

**Response format:** Same as `/api/monitor/git`

### GET /health

Health check endpoint.

**Response:**
```json
{
  "status": "ok"
}
```

## Detection Rules

KeyShield uses source-maintained regex patterns to detect API keys. These are detection heuristics; provider examples often show only an environment variable or placeholder and do not guarantee a fixed token format.

- General provider patterns require a recognized prefix followed by at least 20 alphanumeric characters with estimated Shannon entropy of at least 3.5 bits per character
- Anthropic API keys must match the documented `sk-ant-api03-` format; Google AI/Gemini keys use a 35-character body, and Hugging Face tokens use a 34-character alphanumeric body
- Cohere keys are unprefixed 40-character values and are detected only when associated with a `cohere` or `CO_API_KEY` assignment
- Payload boundaries are enforced, so hyphenated prose such as `sk-learn-is-great-tool` is not treated as a key
- These rules reduce common false positives but cannot identify every credential or distinguish every random-looking identifier; use an independent scanner before publishing sensitive repositories
- `# keyshield:ignore` suppresses findings on that file line; use it only for reviewed, intentionally key-shaped examples
- New provider patterns require changing the detector source

## Supported Providers

- **OpenAI**: `sk-` and `sk-proj-` prefixes
- **Anthropic**: validated `sk-ant-api03-` format
- **OpenRouter**: `sk-or-v1-` prefix (recognized before the generic `sk-` rule)
- **Groq**: `gsk_` prefix
- **xAI**: `xai-` prefix
- **Fireworks AI**: `fw_` prefix
- **Tavily**: `tvly-` prefix
- **Google AI/Gemini**: `AIza` followed by exactly 35 key characters
- **Cohere**: 40-character alphanumeric value in a `cohere` or `CO_API_KEY` assignment
- **Hugging Face**: `hf_` followed by exactly 34 alphanumeric characters
- **Mistral AI**: `md-` prefix
- **Together AI**: `together_` prefix
- **Perplexity**: `pplx-` prefix
- **Replicate**: [Replicate documents 40 characters total](https://replicate.com/docs/topics/security/api-tokens), including `r8_`. KeyShield checks for exactly 37 alphanumeric characters after the prefix and applies its usual entropy and boundary checks.

## Monitoring System

KeyShield provides a file-monitor warning and an optional commit check:

### File Monitor (advisory)
The background file monitor watches for file changes:

**How it works:**
- Monitors source files under the current directory, excluding common generated/dependency directories
- Scans files when modified, created, or moved into place
- Displays alerts in the terminal when secrets are detected
- Shows Windows desktop popup warnings with:
  - Warning title
  - Full file path
  - Secret provider type
  - Masked secret key

**To run:**
```bash
python -m app.monitor
```

### Git Pre-Commit Hook
The pre-commit hook checks content that will be included in a commit:

**How it works:**
- Automatically triggers before every `git commit`
- Reads and scans staged Git blobs, including files with non-ASCII names
- Blocks the commit if secrets are found
- Displays terminal error details
- Shows Windows desktop popup warnings
- Allows commit only after secrets are removed

**To install:**
```bash
cp pre_commit_hook.py .git/hooks/pre-commit
chmod +x .git/hooks/pre-commit  # Linux/Mac only
```

**Note:** The hook blocks commits, not pushes. Install it separately in every repository where you want it to run.
Binary staged files are skipped and reported; review those files separately if they could contain credentials.

### GitHub Actions Pull Request Scan

The optional `.github/workflows/keyshield-pr-scan.yml` workflow runs for opened,
synchronized, reopened, and ready-for-review `pull_request` events. It uses
GitHub's REST API for PR metadata and the changed-file inventory, then scans
eligible local checkout files with KeyShield's existing detector. API patches
are not used as scan content.

The workflow needs only `contents: read` and `pull-requests: read`. GitHub
provides the short-lived `GITHUB_TOKEN`; no personal access token or repository
secret is required, and no write permission is granted. The token is passed to
the scanner through the `GITHUB_TOKEN` environment variable, not a command-line
argument.

```yaml
permissions:
  contents: read
  pull-requests: read
```

The scanner considers only added, modified, and renamed files that are valid
UTF-8 text and no larger than 1 MiB. Deleted files, symlinks, binary or
non-UTF-8 files, and oversized files are skipped. It honors same-line
`keyshield:ignore` comments. The Actions summary contains PR metadata, changed
file and finding counts, and each finding's filename, line number, and
provider—never the detected value.

The job fails when it finds an unsuppressed secret. API failures, inconsistent
PR metadata, invalid changed-file entries, and response-limit or pagination-cap
failures also fail the job; none are treated as an empty inventory or a clean
scan. The API client reads each response incrementally with a 10 MiB cap and
fails closed if GitHub's changed-file endpoint reaches its 3,000-file limit.

To enable this in another repository:

1. Copy `.github/workflows/keyshield-pr-scan.yml` into that repository.
2. Change the **Check out trusted scanner at PR base** step to check out a
   trusted, pinned KeyShield revision rather than the target repository's PR
   base, for example:

   ```yaml
   with:
     repository: memostudycode/KeyShield
     ref: <PINNED_COMMIT>
     path: trusted-scanner
     persist-credentials: false
   ```

3. Keep the PR checkout in a separate directory and run the scanner from the
   trusted checkout, passing the PR checkout as `--repo-root`. Keep the
   workflow on `pull_request` with the minimum permissions shown above; do not
   use `pull_request_target`, add secrets, or grant write permissions. The
   scanner checks out trusted scanner code separately and treats the PR head
   only as file data; it does not execute PR-provided code. For fork PRs, use
   the base repository's owner, name, PR number, and `GITHUB_TOKEN` to read the
   inventory—do not send the token to the fork.

This scanner recognizes the provider patterns KeyShield supports; it is not a
general-purpose secret scanner. Binary and non-UTF-8 files are intentionally
not scanned. Binary detection uses NUL/control-byte and UTF-8 validity checks;
printable binary content cannot always be distinguished from text. A clean
result therefore means no supported, unsuppressed pattern was found in the
eligible changed files, not that the PR is guaranteed to contain no secrets.

Because the scanner must already exist in the trusted base revision, the first
PR that introduces this workflow and scanner cannot use them as trusted code.
It must fail closed rather than fall back to scanner files from that PR; later
PRs can use the merged scanner from their base revision. See the
[workflow configuration](.github/workflows/keyshield-pr-scan.yml).

### Hosted fork validation record

The controlled fork-originated test used [PR #14](https://github.com/memostudycode/KeyShield/pull/14)
against the workflow-integration branch before it was merged. PR #14 remains
closed and was not reopened.

- [Scanner Actions run](https://github.com/memostudycode/KeyShield/actions/runs/50593664288):
  expected failure after scanning 7 changed files and reporting one synthetic
  finding in `.e2e-fixtures/keyshield-scan/finding.txt` at line 1 (`openai`).
  The output contained only the filename, line, and provider; the credential
  value was not printed, and `GITHUB_TOKEN` was masked.
- [Test matrix run](https://github.com/memostudycode/KeyShield/actions/runs/50593664334):
  pytest and Ruff passed on Python 3.10, 3.11, 3.12, 3.13, and 3.14.

## Testing

For a quick hands-on testing guide with step-by-step instructions, see [TRY_ME.md](TRY_ME.md)

### Unit Tests

```bash
python -m pytest -q
```

Test fixtures build fake keys at runtime, so the repo contains no key-shaped literals for a secret scanner to flag.

## Project Backbone Structure

```
app/
├── __init__.py          # Package marker
├── detector.py          # Regex detection + masking (pure function, no I/O)
├── main.py              # FastAPI: GET / (UI), GET /health, POST /api/mask, monitoring endpoints
├── monitor.py           # Real-time file operation monitoring with popup warnings
└── static/
    └── index.html       # Single-page UI, vanilla JS
tests/
├── test_api.py          # API endpoint tests
├── test_detector.py     # Detector unit tests
└── test_monitor.py      # Monitor unit tests
pre_commit_hook.py       # Git pre-commit hook script
```

## Technical Details

### Detector Module (`keyshield/detector.py`)
- Pure functions with no I/O for easy testing
- Source-maintained provider patterns
- Returns masked text and findings with original text offsets
- Never includes raw secrets in output

### Monitor Module (`app/monitor.py`)
- Real-time file watching using watchdog library
- Scans files on modification using FileSystemEventHandler
- Displays terminal alerts when secrets are detected
- Shows Windows desktop popup warnings using tkinter
- Gracefully handles non-git repositories
- Desktop alerts require Tkinter (e.g. `python3-tk` on Ubuntu) and a graphical session

### Pre-Commit Hook (`pre_commit_hook.py`)
- Python script that installs as git pre-commit hook
- Scans all staged files before commit
- Blocks commit if secrets are found
- Displays terminal error details
- Shows Windows desktop popup warnings
- Returns exit code 1 to block commit when secrets detected

### API Module (`app/main.py`)
- FastAPI service with Pydantic validation
- Input size limits to prevent abuse
- Health check endpoint
- No logging of user input text

## Security Considerations

- **Zero Persistence**: Secrets are never stored, logged, or cached
- **Local Processing**: The web UI sends text to the local FastAPI process, which does not persist request content
- **Masked Output**: API responses only return masked values
- **Input Validation**: Maximum input size of 100,000 characters
- **Advisory Monitor**: The file monitor warns; only the pre-commit hook blocks commits

## Limitations

- This is a hackathon MVP prototype
- Monitoring is based on file-system events (not full syscall interception)
- Detection uses known patterns and is not a substitute for an independent secret scanner
- Only detects known API key patterns
- False positives possible with code that looks like keys
- Manual intervention required to actually mask files in place
- Desktop popups require tkinter (built-in on most Python installations)
- Currently optimized for Windows (Linux/Mac popup support planned)
- The monitor skips binary files and files larger than 2 MiB
- A directory scan stops after 30 seconds and reports an incomplete result if files remain

## Future Enhancements

- Add more provider patterns as needed
- Support for custom user-defined patterns
- Configuration file for monitor settings
- Cross-platform desktop notifications (Linux/Mac support)
- Integration with CI/CD pipelines

## Attachments

For slide presentation,click https://github.com/memostudycode/KeyShield/blob/main/KeyShield_Slide_Deck.pdf

## License

MIT License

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
