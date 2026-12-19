# Claude on Discord

> This is a vibe-coded project: the code was written by Claude, guided and tested by a human.

A Windows app that runs a Claude-powered Discord bot in your text channels. It starts with your PC, stays near the clock and is controlled from a desktop window.

![Home page](docs/screenshots/home.png)

| Page | What you do there |
|---|---|
| **Home** | See the bot status, today's numbers and the replies waiting for review |
| **Channels** | Read a channel live, write as the bot, reply, delete its messages, make Claude react, choose where it replies to mentions |
| **Prompts** | Write as many personalities as you want, switch between them, try them without sending anything |
| **Usage** | Follow cost, calls and tokens per day, key, model and channel, and set a monthly limit |
| **Activity** | Read the log and the details of every call to Claude |
| **Keys** | Manage the Discord token and several Claude API keys |
| **Settings** | Pick one of 8 themes and an accent color, the Windows startup and the bot behavior |

<details>
<summary>More screenshots</summary>

![Channels page](docs/screenshots/channels.png)
![Prompts page](docs/screenshots/prompts.png)
![Usage page](docs/screenshots/usage.png)
![Activity page](docs/screenshots/activity.png)
![Settings page with the Paper theme](docs/screenshots/settings.png)

</details>

## Install

Run `setup.exe` and choose:

- **Install for me only**: installed in your user profile, no administrator rights needed.
- **Install for all users**: installed in `C:\Program Files`, with administrator rights.

The installer is not signed, so Windows may show "Windows protected your PC". Click **More info**, then **Run anyway**.

Requires 64-bit Windows 10 (1809) or later.

## First steps

The Home page guides you through the setup.

1. **Discord token.** [Developer Portal](https://discord.com/developers/applications), your application, **Bot**, **Reset Token**. On the same page, turn on **Message Content Intent** and **Server Members Intent**.
2. **Claude API key.** Create one in the [Claude Console](https://platform.claude.com/settings/keys).
3. **Connect**, then **invite** the bot to your server.
4. In **Channels**, pick a channel and turn on **Reply to mentions**.

Coming from the old version with voice? The **Keys** page offers to import its token and API key, and **Settings** can import its prompts and nicknames.

## Good to know

- **Closing the window does not stop the bot.** To quit, right-click the icon near the clock. You can change this in Settings.
- **When does it reply?** In the channels you turned on, when someone mentions it, replies to it or writes its name. If several mentions arrive while it is writing, it then answers the latest one.
- **Costs are estimates**, based on public prices and on the calls made by this app only. The billed amount is in the Claude Console.
- **The monthly limit** blocks new calls once it is reached. A call already in progress still finishes, so the total can end up slightly above it.
- **Timeouts.** Claude can mute someone who insults it for 1 or 5 minutes, if the bot has the "Time out members" permission. Never the owner, an administrator or someone with a higher role. You can turn this off.
- **Network down?** The bot retries on its own, every 5 to 60 seconds.

## Your data

| What | Where |
|---|---|
| Token and API keys | Windows Credential Manager, never in a file |
| Settings, prompts, nicknames, usage history, log | `%APPDATA%\ClaudeOnDiscord` |

Channel messages sent to Claude are only kept in memory while the app runs. The `app.log` file does contain the bot's replies. The uninstaller offers to delete everything.

## Troubleshooting

| Problem | Solution |
|---|---|
| Discord rejected the token | Use **Reset Token** in the Developer Portal, then replace it in **Keys** |
| Discord hides message text | Turn on **Message Content Intent** in the Developer Portal, then reconnect the bot |
| The bot cannot read or write in a channel | Give it the View Channel, Read Message History and Send Messages permissions |
| The API credit has run out | Add credit in the Claude Console |
| It does not start with Windows | Check that it is enabled in Task Manager, **Startup apps** |

## Develop

Requires Python 3.12.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt

.venv\Scripts\python run.py
.venv\Scripts\python -m pytest
.venv\Scripts\python -m ruff check .
```

From source, the app keeps its data in the `data` folder. Set the `CLAUDE_ON_DISCORD_DATA` environment variable to another folder to run a separate profile, with its own credentials and settings.

Build `release\setup.exe`, which needs [Inno Setup 6](https://jrsoftware.org/isinfo.php) (`winget install JRSoftware.InnoSetup`):

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build.ps1
```

How it works inside: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). What changed: [CHANGELOG.md](CHANGELOG.md).

## License

[MIT](LICENSE)
