#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = [
#     "google-api-python-client",
#     "google-auth-oauthlib",
# ]
# ///
"""
Unsubscribe from every YouTube channel on your account via the YouTube Data API v3.

Safe by default:
  * Always writes a backup of your subscriptions (JSON + CSV) before doing anything.
  * Dry run unless you pass --confirm.
  * Stops cleanly when the daily API quota runs out; just re-run tomorrow and it
    picks up where it left off (it re-lists whatever subscriptions remain).

Setup (one time) -- see README.md for full details:
  1. Install dependencies (venv + requirements.txt, or just use `uv run`).
  2. In Google Cloud Console: create a project, enable "YouTube Data API v3".
  3. OAuth consent screen: External, add your Google account as a Test user.
  4. Credentials -> Create OAuth client ID -> "Desktop app" -> download JSON,
     save it next to this script as client_secret.json.

Usage:
  python youtube-unsubscribe-all.py              # dry run: backup + list what would be removed
  python youtube-unsubscribe-all.py --confirm    # actually unsubscribe
  python youtube-unsubscribe-all.py --confirm --limit 50   # only remove 50 this run
"""

import argparse
import csv
import json
import os
import sys
import time
from datetime import datetime

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

SCOPES = ["https://www.googleapis.com/auth/youtube"]
CLIENT_SECRET_FILE = "client_secret.json"
TOKEN_FILE = "token.json"

# Quota: default 10,000 units/day. subscriptions.list = 1/page, delete = 50 each.
DELETE_COST = 50
DAILY_QUOTA = 10_000


def get_service():
    creds = None
    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists(CLIENT_SECRET_FILE):
                sys.exit(f"Missing {CLIENT_SECRET_FILE}. See setup notes at the top of this file.")
            flow = InstalledAppFlow.from_client_secrets_file(CLIENT_SECRET_FILE, SCOPES)
            # Opens a browser; if you have Brand Accounts, pick the channel you want to clean up.
            creds = flow.run_local_server(port=0)
        with open(TOKEN_FILE, "w") as f:
            f.write(creds.to_json())
    return build("youtube", "v3", credentials=creds)


def fetch_all_subscriptions(youtube):
    subs, page_token = [], None
    while True:
        resp = youtube.subscriptions().list(
            part="id,snippet",
            mine=True,
            maxResults=50,
            pageToken=page_token,
            order="alphabetical",
        ).execute()
        for item in resp.get("items", []):
            subs.append({
                "subscription_id": item["id"],
                "channel_id": item["snippet"]["resourceId"]["channelId"],
                "channel_title": item["snippet"]["title"],
                "subscribed_at": item["snippet"].get("publishedAt", ""),
            })
        page_token = resp.get("nextPageToken")
        if not page_token:
            return subs


def backup(subs):
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    json_path = f"subscriptions_backup_{stamp}.json"
    csv_path = f"subscriptions_backup_{stamp}.csv"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(subs, f, indent=2, ensure_ascii=False)
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(subs[0].keys()) if subs else ["subscription_id"])
        writer.writeheader()
        writer.writerows(subs)
    return json_path, csv_path


def is_quota_error(err: HttpError) -> bool:
    try:
        reasons = [e.get("reason") for e in json.loads(err.content)["error"]["errors"]]
    except Exception:
        return False
    return any(r in ("quotaExceeded", "dailyLimitExceeded", "rateLimitExceeded") for r in reasons)


def main():
    ap = argparse.ArgumentParser(description="Unsubscribe from all YouTube channels.")
    ap.add_argument("--confirm", action="store_true", help="Actually unsubscribe (otherwise dry run).")
    ap.add_argument("--limit", type=int, default=None, help="Max unsubscribes this run.")
    ap.add_argument("--delay", type=float, default=0.2, help="Seconds between delete calls.")
    args = ap.parse_args()

    youtube = get_service()
    print("Fetching subscriptions...")
    subs = fetch_all_subscriptions(youtube)
    print(f"Found {len(subs)} subscriptions.")
    if not subs:
        return

    json_path, csv_path = backup(subs)
    print(f"Backup written: {json_path}, {csv_path}")

    targets = subs[: args.limit] if args.limit else subs
    max_per_day = DAILY_QUOTA // DELETE_COST
    if len(targets) > max_per_day:
        print(f"Note: default quota allows ~{max_per_day} unsubscribes/day; "
              f"expect this to take {-(-len(targets) // max_per_day)} days of runs.")

    if not args.confirm:
        print("\nDRY RUN — would unsubscribe from:")
        for s in targets:
            print(f"  - {s['channel_title']}")
        print("\nRe-run with --confirm to actually unsubscribe.")
        return

    removed = 0
    for i, s in enumerate(targets, 1):
        try:
            youtube.subscriptions().delete(id=s["subscription_id"]).execute()
            removed += 1
            print(f"[{i}/{len(targets)}] Unsubscribed: {s['channel_title']}")
        except HttpError as e:
            if is_quota_error(e):
                print(f"\nQuota exhausted after {removed} unsubscribes. "
                      "Quota resets at midnight Pacific; re-run then to continue.")
                break
            if e.resp.status == 404:
                print(f"[{i}/{len(targets)}] Already gone: {s['channel_title']}")
                continue
            print(f"[{i}/{len(targets)}] Failed ({e.resp.status}): {s['channel_title']}")
        time.sleep(args.delay)

    print(f"\nDone. Unsubscribed from {removed} channel(s).")


if __name__ == "__main__":
    main()
