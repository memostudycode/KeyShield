<p align="center"><strong>English</strong> · <a href="README.zh-CN.md">简体中文</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.es.md">Español</a> · <a href="README.fr.md">Français</a></p>

![KeyShield](.assets/KeyShield_cover.png)

<p align="center">
  <a href="https://github.com/memostudycode/KeyShield/releases/latest"><img alt="GitHub release" src="https://img.shields.io/github/v/release/memostudycode/KeyShield?style=flat-square&logo=github&color=7357cc"></a>
  <img alt="Python 3.10+" src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white">
  <a href="README_detailed.md#git-pre-commit-hook-setup"><img alt="Git pre-commit" src="https://img.shields.io/badge/Git-pre--commit-e44834?style=flat-square&logo=git&logoColor=white"></a>
  <a href="LICENSE"><img alt="Apache 2.0" src="https://img.shields.io/badge/License-Apache_2.0-13856b?style=flat-square"></a>
</p>

# KeyShield

**Catch API keys in your code before you commit them.**

- 🔔 **On save**, the local monitor shows a desktop alert with the file path, provider, and masked key.
- 🛑 **Before a commit**, the optional [Git hook](README_detailed.md#git-pre-commit-hook-setup) checks staged content and blocks the commit if it finds a match.
- 🔎 **On pull requests**, the optional [GitHub Actions workflow](README_detailed.md#github-actions-pull-request-scan) checks changed files and reports findings without printing keys.

KeyShield looks for [known key formats](README_detailed.md#supported-providers), so it can miss keys or flag harmless text. The monitor only warns you. It never edits files or blocks pushes.

## Quick start

With Git and Python 3.10+ installed, clone the repository and create a virtual environment:

```sh
git clone https://github.com/memostudycode/KeyShield.git
cd KeyShield
python -m venv .venv
```

Activate the environment in your terminal:

- Windows PowerShell: `.\.venv\Scripts\Activate.ps1`
- macOS or Linux (bash/zsh): `source .venv/bin/activate`

Install KeyShield in the same terminal. If you open a new terminal later, repeat the activation step from the `KeyShield` folder.

```sh
python -m pip install .
```

From the folder you want to watch, run `keyshield-monitor`. You’ll need Tkinter and a desktop session. [Try it with a fake key](TRY_ME.md#test-1-real-time-file-monitor-venv-required).

To mask text locally, run `keyshield-web` and open [127.0.0.1:8000](http://127.0.0.1:8000).

[Demo](TRY_ME.md) · [Technical guide](README_detailed.md) · [News](NEWS.md) · [Contributing](CONTRIBUTING.md) · [Code of conduct](CODE_OF_CONDUCT.md) · [Support](SUPPORT.md) · [Report a vulnerability](SECURITY.md)

---

🏁 I built KeyShield for the **2026 AMD Developer Hackathon: ACT III**. The hook even blocked my own demo commit because it spotted the fake keys.

[Hackathon README](https://github.com/memostudycode/KeyShield/blob/9bd617c0b067ca097197222f71e2a50d9abeb73b/README.md) · [Original slides](https://github.com/memostudycode/KeyShield/blob/9bd617c0b067ca097197222f71e2a50d9abeb73b/KeyShield_Slide_Deck.pdf)
