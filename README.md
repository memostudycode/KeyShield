![KeyShield Cover](.assets/KeyShield_cover.png)

# KeyShield

**Proactive Local Protection Against API Key Leakage for AI Developers**

![API Keys: protection](https://img.shields.io/badge/API%20Keys-protection-red?style=flat-square&color=pink) ![Python: 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue?style=flat-square&logo=python) ![Feature: Pop-up & Terminal Warning](https://img.shields.io/badge/Feature-Pop--up%20%26%20Terminal%20Warning-purple?style=flat-square) ![GUI: Tkinter](https://img.shields.io/badge/GUI-Tkinter-green?style=flat-square)

---

- Read [README.md](README.md) for project overview
- Read [README_detailed.md](README_detailed.md) for technical documentation
- Read [TRY_ME.md](TRY_ME.md) to quick start
- Read [NEWS.md](NEWS.md) for ongoing insights

---

## Description

Lightweight local security tool that warns about API-like values in changed files and can block commits containing secrets in staged Git content.

## Technology & Category Tags

**Tags:** Security, Developer Tools, AI/ML, DevSecOps, Open Source

**Tech Stack:** Python, FastAPI, watchdog, tkinter, regex

## Problem

Individual AI developers face significant security risks with API key management:

- **Post-hoc scanning tools** only detect secrets after they've been committed and pushed online - by then, credentials may already be harvested
- **Credential theft tools** in the wild can rapidly scrape, validate, and misuse exposed keys from public repositories
- **No lightweight local solutions** exist that continuously monitor file changes without invasive keyboard logging

## Solution

KeyShield provides **proactive, local prevention** rather than retrospective detection:

- **File Monitor** - Watches files and displays a warning when a recognized key pattern is found. It does not block edits, pushes, or uploads.
- **Git Pre-Commit Hook** - Blocks a commit when recognized key patterns occur in staged file content.

**Key principle**: KeyShield only scans file content and never records or monitors keyboard input.

## Key Features

- **Multi-LLM API Key Recognition** - Detects keys from OpenAI, Anthropic, OpenRouter, Groq, xAI, Fireworks AI, Google, Cohere, Hugging Face, Mistral, Together AI, Perplexity, Replicate, and Tavily
- **File-Monitor Alerts** - Terminal and native Windows popup warnings with file path, provider type, and masked secret
- **Git Pre-Commit Blocking** - Automatically blocks commits containing exposed secrets
- **Zero Persistence** - No database, no login, never stores or logs your secrets
- **Lightweight & Fast** - Minimal dependencies, instant detection on file save

---

## Quick Start

**For a complete hands-on testing guide, see [TRY_ME.md](TRY_ME.md)**

### Installation

```bash
# Clone the repository
git clone <repository-url>
cd KeyShield

# Create a virtual environment (recommended)
python -m venv .venv

# Activate the virtual environment
# On Windows:
.venv\Scripts\activate
# On Linux/Mac:
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### Run Real-Time Monitor

```bash
python -m app.monitor
```

The monitor watches source files under the current directory, excluding common generated and dependency directories. It warns on file saves and atomic replacements; it does not prevent the change.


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

Now every `git commit` will be automatically scanned for secrets before proceeding.

### Demo Application

**Platform:** Local deployment (FastAPI + uvicorn)

**Access:** Run `uvicorn app.main:app --host 127.0.0.1 --port 8000` and open `http://127.0.0.1:8000`

The web UI sends pasted text to the local FastAPI process for masking. By default, the service listens only on this computer.

---

### Running Results

**Desktop Alert Popup:**

![Alert Screenshot](.assets/alert_screenshot.png)

![Alert Screenshot 2](.assets/alert_screenshot_2.png)

**Web UI with Sample Keys:**

![KeyShield Web UI](.assets/keyshield_web_ui.png)


### KeyShield's Unique Selling Proposition

1. **Proactive vs Reactive**: Detects secrets before they leave local environment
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
- **Security Impact**: Reduce API key leakage incidents by 80% for individual developers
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
- Only detects known API key patterns
- The monitor warns only; the pre-commit hook blocks commits only when installed
- Manual intervention is required to mask files in place

## Documentation

For detailed technical documentation, API reference, testing instructions, and project structure, see [README_detailed.md](README_detailed.md)


For a quick hands-on testing guide, see [TRY_ME.md](TRY_ME.md)

video isn't available yet.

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
