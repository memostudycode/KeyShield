# KeyShield - Quick Test Guide

This guide helps you quickly test all KeyShield features in under 5 minutes.

## NOTICE

All secret keys and credentails shown in demos are **FAKE TEST VALUES ONLY**.

## Prerequisites

- Python 3.10 or higher installed
- Git installed (for pre-commit hook test)

## Venv setup (for Task 1,3,4)

```bash
# Navigate to KeyShield directory
cd KeyShield
# Create and activate virtual environment
python -m venv .venv
.venv\Scripts\activate  # Windows
# source .venv/bin/activate  # Linux/Mac

# Install KeyShield and its runtime dependencies
python -m pip install .
```

---

## Test 1: Real-Time File Monitor (.venv required)

**Objective**: See desktop popup warning when saving a file with API key

### Steps:

1. **Start the monitor** in Terminal 1:
```bash
keyshield-monitor
```

You should see:
```
KeyShield file monitor started.
Watching: <current directory>
Press Ctrl+C to exit.
```

2. **In a second terminal**, open the watched folder and run this command. It creates and saves `test_file.py` with a synthetic key. Use a folder where that file does not already exist.
```bash
python -c "with open('test_file.py', 'x') as f: f.write('API_KEY = ' + repr('sk-' + 'A1b2C3d4E5f6G7h8I9j0KlMn'))"
```

3. **Expected Result**:
   - Terminal shows alert with file path and masked secret
   - **Desktop popup window appears** with warning details

4. **Clean up** only if the command created the file:
```bash
rm test_file.py
```

5. **Stop monitor**: Press `Ctrl+C` in Terminal 1

---

## Test 2: Git Pre-Commit Hook

**Objective**: See commit blocking when secrets are detected

1. **Install the pre-commit hook**:

```powershell
New-Item -ItemType Directory -Force .git\hooks | Out-Null
Copy-Item .\pre_commit_hook.py .git\hooks\pre-commit
```

Make sure Python is installed and available on your `PATH`. A virtual environment is not required.

2. **Create a file with a generated fake key**:

```bash
python -c "from pathlib import Path; from secrets import token_urlsafe; Path('secret_config.py').write_text('OPENAI_KEY = ' + repr('sk-' + token_urlsafe(18) + 'A1') + '\n')"
```

3. **Stage the file**:

```bash
git add secret_config.py
```

4. **Try to commit**:

```bash
git commit -m "Add config with secrets"
```

5. **Expected Result**:

- Commit is **blocked**
- Terminal shows error with affected files
- **Desktop popup appears** with warning

6. **Remove the secret** and retry:

```bash
# Edit secret_config.py to remove secrets
OPENAI_KEY = "sk-****"
GOOGLE_KEY = "AIza****"

git add secret_config.py
git commit -m "Add config (masked)"
```

7. **Expected Result**: Commit succeeds

8. **Clean up**:

```bash
rm secret_config.py
git reset --soft HEAD~1
```

---

## Test 3: Web UI - Manual Text Masking (.venv required)

**Objective**: Use the web interface to mask text

### Steps:

1. **Start the web server**:
```bash
keyshield-web
```

2. **Open browser**: Navigate to `http://127.0.0.1:8000`. The web UI works without
   Tkinter. To check startup separately, visit `http://127.0.0.1:8000/health` and
   look for `{"status":"ok"}`.

3. **Test masking**:
   - To test detection, generate a temporary fake token:
     ```bash
     python -c "from secrets import token_urlsafe; print('My API key is ' + 'sk-' + token_urlsafe(18) + 'A1')"
     ```
   - Paste the generated line in the left box. Do not use a real API key.
     ```
     My API key is sk-<fake-value>
     ```
   - Click "Mask" or see automatic masking
   - Right box shows: `My API key is sk-****`

4. **Test with multiple providers**:
   ```
   OpenAI: sk-<fake-value>
   Anthropic: sk-ant-api03-<fake-value>
   OpenRouter: sk-or-v1-<fake-value>
   Groq: gsk_<fake-value>
   xAI: xai-<fake-value>
   Fireworks AI: fw_<fake-value>
   Google: AIza<fake-value>
   HuggingFace: hf_<fake-value>
   ```
   The `<fake-value>` markers are placeholders, not detectable tokens. To test detection, replace them with generated fake values; never use real keys.
   - All should be masked with `****`

5. **Stop server**: Press `Ctrl+C`

---

## Test 4: API Endpoints (additional feature) (.venv required)

### Test via curl:

```bash
# Test masking endpoint
curl -X POST http://localhost:8000/api/mask \
  -H "Content-Type: application/json" \
  -d '{"text": "key=sk-<fake-value>"}'

# Expected response:
# {"masked_text":"key=sk-****","count":1,"findings":[...]}

# Test providers endpoint
curl http://localhost:8000/api/providers

# Expected response: List of all supported providers
```

---

## Supported API Key Patterns

Try these in any test:

- **OpenAI**: `sk-<fake-value>`
- **Anthropic**: `sk-ant-api03-` plus the documented 93-character body and `AA` suffix
- **OpenRouter**: `sk-or-v1-<fake-value>`
- **Groq**: `gsk_<fake-value>`
- **xAI**: `xai-<fake-value>`
- **Fireworks AI**: `fw_<fake-value>`
- **Google**: `AIza` followed by exactly 35 fake characters
- **Cohere**: a 40-character value assigned to `CO_API_KEY` (or in a `cohere` key assignment)
- **Hugging Face**: `hf_` plus exactly 34 alphanumeric characters
- **Mistral**: `md-<fake-value>`
- **Together**: `together_<fake-value>`
- **Perplexity**: `pplx-<fake-value>`
- **Replicate**: `r8_<fake-value>`
- **Tavily**: `tvly-<fake-value>`

Note: General fake key bodies must be at least 20 characters and contain a digit. Google AI key bodies must be exactly 35 characters.

---

## Troubleshooting

**Popup not appearing?**
- Run `keyshield-monitor` in a graphical desktop session with Tkinter installed
  for the active Python interpreter (e.g. `python3-tk` on Ubuntu).
- Try running: `python -c "import tkinter; print('OK')"`

**Monitor not detecting file changes?**
- Ensure you're editing files in the monitored directory
- Check that file extensions are not excluded (.tmp, .cache, .pyc)
- Wait 1-2 seconds after saving for detection

**Pre-commit hook not working?**

- Ensure .git/hooks/pre-commit is a current copy of pre_commit_hook.py
- Check Python is available to Git in your system PATH
- Verify the hook can locate the repository root and that keyshield/detector.py exists there; no activated virtual environment is required

---


## Clean Up After Testing

```bash
# Remove test files
rm -f test_file.py secret_config.py

# Deactivate virtual environment (only for Terminal A running Task 1,3,4)
deactivate

# Task 2 does not require a virtual environment
# Remove pre-commit hook (only for Terminal B running Task 2)
rm -f .git/hooks/pre-commit

```

---

## What You Should See

✅ **Real-time alert**: Desktop popup appears immediately when saving file with secret

✅ **Commit blocking**: Git commit fails with error when secrets are staged

✅ **Text masking**: Web UI masks all detected API keys with `****`

✅ **Zero persistence**: No secrets are stored or logged anywhere

## Next Steps

- Read [README.md](README.md) for project overview and market analysis
- Read [README_detailed.md](README_detailed.md) for technical documentation
- Check `tests/` directory for unit tests

---

**Total Testing Time**: ~5 minutes

**Difficulty**: Beginner-friendly

**Again**: Only Task 1,3,4 require virtual environment.Virtual enviroment in Task 2 is not required.
