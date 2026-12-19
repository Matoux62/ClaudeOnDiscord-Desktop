# Architecture

Python 3.12 for the logic. Plain HTML, CSS and JavaScript modules for the interface, with no framework and no build step, displayed by WebView2 through pywebview.

## Layout

```
run.py                        entry point (source and PyInstaller)
src/claude_on_discord/
  app.py                      command line, logging, single instance
  application.py              wires everything together, window and tray lifecycle
  config.py                   constants, file locations, themes and models
  core/                       knows nothing about Discord or the interface
    settings.py               validated settings
    credentials.py            token and API keys (Windows Credential Manager)
    prompts.py                prompt library
    names.py                  nicknames
    pricing.py                API prices and cost of a call
    usage.py                  call history (SQLite) and statistics
    events.py                 event channel from the bot to the interface
    jsonfile.py               safe JSON reads and writes
  bot/
    controller.py             Discord connection, replies, review, timeouts
    brain.py                  calls to the Claude API
    text.py                   message formatting, name detection
  system/
    windows.py                startup, single instance, title bar
    tray.py                   icon near the clock
  ui/
    api.py                    methods the page can call
    web/                      the page: css/, js/, js/pages/ (one file per screen)
tests/                        pytest
tools/make_icon.py            draws the app icon
packaging/                    PyInstaller, Inno Setup, build.ps1
```

## Threads

| Thread | Role |
|---|---|
| main | WebView2 window |
| `bot` | asyncio loop that lives as long as the app: Discord and the Claude API |
| page calls | pywebview creates one per call to `Api` |
| tray, signals | icon near the clock, requests from a second launch |

There are only two ways across:

- **Interface to bot**: the public methods of `BotController` schedule a coroutine on the loop and wait for its result (`_call`).
- **Bot to interface**: `EventHub.emit`. The page calls `poll(last_number)` every 400 ms. Events are numbered, so when the page is too far behind, `reset` tells it to load the full state again (`snapshot`).

Settings, prompts, keys and nicknames are shared objects protected by a lock. The bot reads them again for every message, so changes apply immediately.

## Life of a reply

1. `on_message` calls `_maybe_auto_reply`: is the channel turned on, and does the message mention, answer or name the bot?
2. There is one reply at a time per channel. Meanwhile, only the latest mention is kept.
3. `_react` reads the history and builds a `Context`: the last N messages, older messages from the bot so it does not repeat itself, and the members it may time out.
4. `ClaudeBrain.reply` checks the monthly limit, calls the API, records tokens and cost, and publishes the call for the inspector.
5. If review is on, the reply waits for the user's decision.
6. The timeout, if any, is applied, then the message is sent without notifying anyone.

Every call to Claude is independent: the system prompt and a single message. Opus 5.5 and Sonnet 5.5 use the server-side fallback: if the model declines, another one answers, and each attempt is counted at its own price.

## Connection

`_run_session` keeps the bot online. A network error triggers a new attempt after 5 to 60 seconds, which matters when Windows starts before the Wi-Fi is ready. A rejected token stops everything, since retrying would not help. If Discord refuses the privileged intents, the bot drops them one by one and says so.

## Security

- **Secrets** enter through the page and never come back: `CredentialStore.public()` only returns the last 4 characters.
- **Discord messages** are written by strangers and displayed in a page that can control the app. They only go through text nodes (`h()` in `dom.js`), never `innerHTML`, and the Content Security Policy blocks external and inline scripts.
- **Timeouts** are requested by Claude and decided by the code: only members who just wrote, 1 or 5 minutes, at most one every 15 seconds, never an administrator. No prompt can widen these limits.
- **Links**: the page can only open the addresses listed in `_LINKS` and the http(s) links found in messages, always in the browser.

## Windows

- **Startup**: a value under `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`, with `--background`. It is written again at each launch, so it follows the app if it moves. If the user disabled it in Task Manager, the app says so and does not work around it.
- **Command line**: `--background` starts with the window hidden, `--quit` closes the running app (used by the installer), `--purge` deletes the credentials (used by the uninstaller).
- **Shutdown**: closing the window usually hides it, but Windows is always allowed to shut down (`_allow_windows_shutdown`).

## How to

- **Add a theme**: a block in `css/themes.css`, then its name in `config.THEMES` and `js/theme.js`. The tests check that it is readable.
- **Add a setting**: default value and validator in `core/settings.py`, control in `js/pages/settings.js`.
- **Add a model**: `config.CLAUDE_MODELS`, its price in `core/pricing.py`, and `_FALLBACK_MODELS` in `bot/brain.py` if it supports the fallback.
- **Release a version**: `__version__` in `__init__.py`, `CHANGELOG.md`, then `packaging/build.ps1`.
