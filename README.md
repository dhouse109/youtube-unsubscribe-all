# youtube-unsubscribe-all

A Python script that unsubscribes your YouTube account from **every** channel it follows, using the YouTube Data API v3.

It's built to be safe to run:

- **Backup first.** Every run saves your current subscriptions to `subscriptions_backup_<timestamp>.json` and `.csv` before it does anything else.
- **Dry run by default.** Without `--confirm`, it only lists what it would remove.
- **Quota-aware.** When the daily API quota runs out, it stops cleanly. Run it again the next day and it continues with whatever subscriptions are left.

> ⚠️ There is no bulk "undo." If you change your mind, you re-subscribe by hand, using the backup CSV as your list.

## How long it takes

Each unsubscribe costs 50 API quota units, and a Google Cloud project gets 10,000 units a day by default. That's about **200 unsubscribes a day**. The quota resets at midnight Pacific Time. If you have 600 subscriptions, plan on three daily runs.

## One-time Google Cloud setup

1. Go to the [Google Cloud Console](https://console.cloud.google.com/) and create a project (or pick an existing one).
2. Under **APIs & Services → Library**, find **YouTube Data API v3** and click **Enable**.
3. Under **APIs & Services → OAuth consent screen**, choose **External** and fill in the required fields. Under **Test users**, add the Google account that owns the YouTube channel.
4. Under **APIs & Services → Credentials**, choose **Create credentials → OAuth client ID** with application type **Desktop app**.
5. Download the client JSON and save it in this folder as **`client_secret.json`**.

`client_secret.json` is listed in `.gitignore`, so it won't be committed.

## Install and run

Clone the repo and work from its folder. The script looks for `client_secret.json` and writes `token.json` and the backups in the current directory.

```bash
git clone https://github.com/dhouse109/youtube-unsubscribe-all.git
cd youtube-unsubscribe-all
# put client_secret.json here
```

Then pick one of the two options below.

### Option A: Python virtual environment (venv)

Use this on most systems. You **need** it on Debian 12+, Ubuntu 23.04+, ChromeOS Linux (Crostini) and other distros that mark the system Python as "externally managed." On those, a plain `pip install` fails like this:

```
error: externally-managed-environment
× This environment is externally managed
```

Don't work around that with `--break-system-packages`. Create a virtual environment instead:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

.venv/bin/python youtube-unsubscribe-all.py            # dry run
.venv/bin/python youtube-unsubscribe-all.py --confirm  # actually unsubscribe
```

Or activate it first so you can use plain `python`:

```bash
source .venv/bin/activate
python youtube-unsubscribe-all.py
```

> If `python3 -m venv` fails on Debian/Ubuntu, install the venv package first: `sudo apt install python3-venv` (or `python3-full`).

On Windows, the venv paths are `.venv\Scripts\pip` and `.venv\Scripts\python`.

### Option B: uv (no venv to manage)

If you have [uv](https://docs.astral.sh/uv/) installed (check with `uv --version`), you can skip the setup steps. The script declares its own dependencies in a header, so uv installs them into its cache and runs it:

```bash
uv run youtube-unsubscribe-all.py            # dry run
uv run youtube-unsubscribe-all.py --confirm  # actually unsubscribe
```

This also works on externally managed systems, because uv never touches the system Python.

## Usage

| Command | What it does |
|---|---|
| `youtube-unsubscribe-all.py` | Dry run: signs in, saves a backup, lists every channel it would remove. |
| `youtube-unsubscribe-all.py --confirm` | Unsubscribes from everything (until the daily quota runs out). |
| `youtube-unsubscribe-all.py --confirm --limit 50` | Unsubscribes from at most 50 channels this run. |
| `youtube-unsubscribe-all.py --confirm --delay 1` | Waits 1 second between unsubscribes (default 0.2). |

Put `.venv/bin/python` or `uv run` in front of each command, depending on which option you chose.

A good first run: do the dry run, check the list and the backup files, then run with `--confirm`.

## Signing in and `token.json`

You don't create `token.json` yourself:

1. On the first run, there's no `token.json` yet, so the script uses `client_secret.json` to open a Google sign-in page in your browser.
2. You sign in and approve access. If your Google account has several channels (Brand Accounts), **pick the channel you want to clean up**.
3. The script saves the login to `token.json`. Later runs reuse it and refresh it automatically, without opening the browser.

Things to know:

- **Treat `token.json` like a password.** It grants access to your YouTube account. It's in `.gitignore`; never share it.
- **To switch channels or sign in again,** delete `token.json` and run the script again.
- **Testing-mode tokens expire.** While your OAuth consent screen is in "Testing," Google can expire the refresh token after about 7 days. If you get an auth error on a later run, delete `token.json` and sign in again.

### ChromeOS (Crostini) note

The sign-in link opens in ChromeOS's browser. Google then sends you back to a `localhost` address on a random high port, and ChromeOS forwards it to the Linux container, so sign-in works normally. If no browser opens, copy the URL the script prints into Chrome.

## Troubleshooting

| Problem | Fix |
|---|---|
| `Missing client_secret.json` | Download the OAuth client JSON (setup step 4–5) and save it in the folder you're running from, named exactly `client_secret.json`. |
| `error: externally-managed-environment` | Use Option A (venv) or Option B (uv). |
| `Error 403: access_denied` during sign-in | Add your Google account as a **Test user** on the OAuth consent screen. |
| "Quota exhausted after N unsubscribes" | That's the daily limit. Run the script again after midnight Pacific Time. |
| Auth errors on a later run | Delete `token.json` and sign in again. |

## License

[MIT](LICENSE)
