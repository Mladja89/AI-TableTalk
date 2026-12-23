# AI Table Talk

**Throw in an idea. Two AIs argue about it until it gets better.**

Ask one AI about your idea and it will probably love it. Ask two, let them answer each other, and you find out what the idea is really worth.

You can use it in two ways:

- **Throw in an idea.** Claude and Codex argue about it in short messages, like a group chat. It can be a game, an app, a story, a plan, or whether to learn piano or guitar.
- **Add a game you're making.** They show you what's holding it back, look for ways to fix it, and warn you what will go wrong with each one.

You don't need to write code to use it. It runs on your own computer, with your own Claude and Codex accounts. It's an early version, and there's a [download for Windows](https://github.com/Mladja89/AI-TableTalk/releases/latest).

[Throw in an idea](#throw-in-an-idea) · [Fix your own game](#fix-your-own-game) · [Look at the example](#look-at-the-example-first) · [Set it up](#set-it-up) · [Questions](#questions) · [For developers](#for-developers)

![The start page: a box for your idea, next to an example where Claude and Codex argue about Super Mario](docs/start.png)

## Throw in an idea

1. **Write it down.** One sentence is enough.
2. **Watch them argue.** An idea is rarely all bad. So each AI says which part it would keep (green), attacks only the weak part (red), and offers something better. After two messages each, they wait for you.
3. **Jump in.** Write something, or click any sentence to keep or attack it yourself.
4. **Sum it up.** You get what's settled, what's still open, and one thing to try next.

![A discussion: Claude and Codex keep and attack parts of each other's messages about lives in Super Mario](docs/chat.png)

Is your idea a game? After the summary, an AI can turn it into a tiny card game with six turns, so you can play it for two minutes. That's just an extra. You can ignore it.

## Fix your own game

### 1. See what's holding it back

Choose **Add my game** and pick its folder. Claude reads your notes and code and lists the biggest problems, worst first. Each one comes with proof from your own rules and numbers, and shows when in the game it hurts.

![The page of a made-up farm game: three problems, each with its proof, and when in the game it hurts](docs/game.png)

### 2. Get ways out, and what goes wrong with them

Click **Fix this**. Both AIs look for ideas, each on its own. Then each one plays the other's ideas through and looks for what breaks later. You get up to three directions, a fix for the weak spot of each, and a cheap way to test the best one before you build it.

![Three directions for the farm game, each with what goes wrong on day 3, day 10 and day 30, and a fix](docs/directions.png)

Take the well in this made-up farm game. On day 3 it's a great idea, because you can't water everything. By day 30 you own three wells, and water is free again. It's good to know that before you build it.

None of the three fits? Say why, and they look for new ones.

### 3. Or bring your own

- **I have a problem** does the same for something that bugs you, in your own words.
- **I have an idea** lets both AIs play your idea through, each on its own. They tell you what will go wrong and what to change. When both find the same flaw, take it seriously.
- **Just talk** is the quick chat from above, but about your real rules and numbers.

Did Claude misunderstand your game? Click **Something's wrong here** and say so. Both AIs trust your words more than Claude's notes. When your game has changed, let Claude read it again.

## Look at the example first

You don't need an account or any AI, and there's nothing to install.

1. At the top of this page, click **Code**, then **Download ZIP**.
2. Extract the ZIP file.
3. Double-click `index.html`. The Super Mario discussion from the picture starts by itself.

## Set it up

**1. Get the two AIs and sign in to both:**

- [Claude Code](https://claude.com/claude-code)
- [Codex](https://github.com/openai/codex)

You need the versions that run in a terminal, the text window on your computer. Their pages explain how to install them and sign in. After that, AI Table Talk talks to them for you.

**2. Get AI Table Talk.**

- **Windows:** download **AI-Table-Talk-Windows.zip** from the [latest release](https://github.com/Mladja89/AI-TableTalk/releases/latest), extract the whole ZIP and double-click `AI Table Talk.exe`. Windows may warn you, because the app isn't signed. If you want to open it anyway, choose **More info**, then **Run anyway**.
- **Mac or Linux:** there's no ready-made app yet, so it runs in your browser. You also need [Python](https://www.python.org/downloads/) 3.9 or newer. Get the files as described [above](#look-at-the-example-first) and open Terminal. Type `cd ` with a space after it, drag the extracted folder into the window and press Enter. Then type `python3 studio.py` and press Enter. Leave Terminal open while you use the app.

You'd rather not open an unsigned app? The Mac way works on Windows too: install Python, get the files and double-click `Start AI Table Talk.cmd`.

[START HERE.txt](START%20HERE.txt) explains every feature and what to do when something doesn't work.

## Questions

**Is it free?**
The app is. But every answer counts towards the limits of your own Claude and Codex accounts:

| What you do | Answers it takes | How long |
|---|---|---|
| Throw in an idea | 4 short ones | About half a minute |
| Let Claude read your game | 1 long one | Half a minute for a tiny game, a few minutes for a big one |
| Fix a problem in your game | About 7 long ones | A few minutes |
| Check an idea for your game | 3 long ones | A few minutes |

The times come from a few tests on Windows. Yours depend on the idea and on how busy the AIs are. You can do something else in the meantime, and if an answer fails, only that one is asked again.

**Are they right?**
Not always. AIs make mistakes and can sound very sure about them. When they fix a problem in your game, Codex checks the facts at the end, but only against Claude's notes. They're good at finding weak spots. You decide.

**Who can see my idea?**
Your discussions are saved on your own computer. When the AIs answer, the discussion, your notes and any files you picked are sent to Anthropic and OpenAI. When Claude reads your game or looks something up in it, the files it opens go to Anthropic, and its notes go to both. The app sends them to nobody else.

**Can it read or change my files?**
It never changes them. It reads files only if you add some, and there are two ways to do that:

- **You pick the files.** You see exactly what will be sent.
- **Claude looks through your game's folder.** It decides what to open, and afterwards you see the list. It can't open anything outside that folder. Files with names that sound like passwords or keys are blocked, and the app lists them. A harmless file such as `SecretDoor.cs` can be among them. Then just tell the AIs about it.

The app can't recognize every secret, so don't use a folder with private things in it.

**Does it run code written by an AI?**
No. Mini-games are only words and numbers, and the app checks them before you play. Claude gets no tools except looking at files in your game's folder, and Codex can't run commands. Hooks, and extra tools you connected to Codex yourself, may still run.

**Where are my discussions, and can I delete them?**
They're in the folder `.playtable` in your home folder, as plain text. Playtable was the app's first name. To delete one, point at it in the menu and click the bin. It's gone for good, so the app asks first. What was already sent to Anthropic and OpenAI follows their rules.

**Why does Codex answer so quickly?**
To keep the chat moving, the app asks Codex to think less than it can. Your own Codex settings stay as they are.

**Does it work on a Mac or Linux?**
It should, but so far it has only been tested on Windows 11.

## For developers

The app is plain Python with a single HTML page. It needs no packages unless you build the desktop app.

| File | What it does |
|---|---|
| `studio.py` | Local server, saved discussions, and the calls to Claude and Codex |
| `talk.py` | Whose turn it is, what each AI is told, and how its answer is read |
| `design.py` | The steps for a problem or an idea in your own game, and what each AI is told |
| `reader.py` | How Claude reads a game's folder, and what it isn't allowed to do there |
| `index.html` | The whole interface and the example |
| `trials.py` | Checks a mini-game by playing every possible sequence |
| `sources.py`, `gamepack.py` | Read the files you select |
| `desktop.py`, `build_app.py` | The desktop window and its build |

### Test it

Neither command calls a real AI or touches your saved discussions. On a Mac, use `python3` instead of `py`.

- `py tests/fake_ai.py` opens the app with ready-made sample answers, so you can click through everything for free.
- `py tests/test_app.py` runs the automatic tests.

### Build the desktop app

This is for Windows. Open PowerShell in the extracted folder and run these three lines. The second one downloads the building tools from PyPI, Python's official package site.

```
py -m venv .venv
.venv\Scripts\pip install -r requirements-desktop.txt
.venv\Scripts\python build_app.py
```

Your app is now in `dist\AI Table Talk`, and next to it is a ZIP of that folder. Double-click `AI Table Talk.exe`, or right-click it to make a shortcut. Keep all files in that folder together.

Releases are built the same way, but on GitHub's computers. Pushing a version tag such as `v0.1.0` starts `.github/workflows/release.yml`, which tests, builds and publishes the app.

The desktop app and the browser share your saved discussions. Unfinished mini-games stay in the one you played them in.

## Licence

[MIT](LICENSE). You can use, change and share it, as long as you keep the licence text.
