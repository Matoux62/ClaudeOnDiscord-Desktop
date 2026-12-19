# Claude on Discord

A Windows desktop app to run and control a Claude-powered Discord bot in your text channels.

## Run from source

Requires Windows 10 or 11 (64-bit) and Python 3.12.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt

.venv\Scripts\python run.py
```

Run the checks:

```powershell
.venv\Scripts\python -m pytest
.venv\Scripts\python -m ruff check .
```

The app keeps its data in the `data` folder. Set the `CLAUDE_ON_DISCORD_DATA` environment variable to another
folder to run a separate profile, with its own credentials and settings.

Build `release\setup.exe`, which needs [Inno Setup 6](https://jrsoftware.org/isinfo.php)
(`winget install JRSoftware.InnoSetup`):

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build.ps1
```
