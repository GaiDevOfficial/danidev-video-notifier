#!/usr/bin/env python3
"""Danidev new-video notifier.

Polls the YouTube RSS feed of the Danidev channel and shows a desktop
notification for every video it has not seen before. Standard library only.

Usage:
    python3 danidev_notifier.py                 # keep running, check every 10 minutes
    python3 danidev_notifier.py --interval 5    # check every 5 minutes
    python3 danidev_notifier.py --once          # check once and exit (for cron)
    python3 danidev_notifier.py --test          # send a test notification and exit

On the first run the current videos are remembered without notifying, so you
only get alerts for uploads that happen after the notifier starts.
"""

import argparse
import html
import json
import logging
import shutil
import subprocess
import time
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

CHANNEL_NAME = "Danidev"
# Channel ID behind https://www.youtube.com/@Danidev/videos
CHANNEL_ID = "UCIabPXjvT5BVTxRDPCBBOOQ"
FEED_URL = "https://www.youtube.com/feeds/videos.xml?channel_id={}"
USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) danidev-video-notifier"
NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "yt": "http://www.youtube.com/xml/schemas/2015",
}
DEFAULT_STATE_FILE = Path(__file__).resolve().parent / "state.json"

log = logging.getLogger("danidev-notifier")


def fetch_videos(channel_id):
    """Return the channel's latest videos from the RSS feed, newest first."""
    request = urllib.request.Request(
        FEED_URL.format(channel_id), headers={"User-Agent": USER_AGENT}
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        root = ET.fromstring(response.read())

    videos = []
    for entry in root.findall("atom:entry", NS):
        video_id = entry.findtext("yt:videoId", namespaces=NS)
        if not video_id:
            continue
        title = entry.findtext("atom:title", namespaces=NS) or "(untitled)"
        link = entry.find("atom:link", NS)
        url = link.get("href") if link is not None else ""
        videos.append({
            "id": video_id,
            "title": title,
            "url": url or f"https://www.youtube.com/watch?v={video_id}",
        })
    return videos


def load_seen(state_file):
    """Return the set of video IDs already seen, or None if there is no usable state."""
    if not state_file.exists():
        return None
    try:
        data = json.loads(state_file.read_text(encoding="utf-8"))
        return set(data["seen"])
    except (OSError, ValueError, KeyError, TypeError) as exc:
        log.warning("Could not read %s (%s); treating this as a first run", state_file, exc)
        return None


def save_seen(state_file, seen):
    tmp = state_file.with_name(state_file.name + ".tmp")
    tmp.write_text(json.dumps({"seen": sorted(seen)}, indent=2), encoding="utf-8")
    tmp.replace(state_file)


def notify(title, body):
    """Show a desktop notification through notify-send (libnotify)."""
    log.info("Notification: %s | %s", title, body.replace("\n", " "))
    if not shutil.which("notify-send"):
        log.warning("notify-send is not installed (package libnotify); only logging")
        return
    # Arguments go straight to the program (no shell). Escape markup, since
    # notification servers may interpret the text as simple HTML.
    try:
        subprocess.run(
            ["notify-send", "--app-name=Danidev Notifier",
             html.escape(title, quote=False), html.escape(body, quote=False)],
            check=True, timeout=10,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        log.warning("notify-send failed: %s", exc)


def check_for_new_videos(args, seen):
    """Run one check. Returns the updated seen set, or None if the check failed."""
    try:
        videos = fetch_videos(args.channel_id)
    except Exception as exc:  # network errors, HTTP errors, bad XML: retry next round
        log.warning("Check failed: %s", exc)
        return None

    if seen is None:
        log.info("First run: remembering %d current video(s), no notifications", len(videos))
        return {video["id"] for video in videos}

    new_videos = [video for video in videos if video["id"] not in seen]
    # Notify oldest first so several uploads show up in publishing order.
    for video in reversed(new_videos):
        notify(
            f"New video from {CHANNEL_NAME}",
            f"{video['title']}\n{video['url']}",
        )
    if not new_videos:
        log.info("No new videos")
    return seen | {video["id"] for video in videos}


def run(args):
    seen = load_seen(args.state_file)
    while True:
        result = check_for_new_videos(args, seen)
        if result is not None:
            if result != seen:
                save_seen(args.state_file, result)
            seen = result
        if args.once:
            return
        time.sleep(args.interval * 60)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Notify when Danidev uploads a new video.")
    parser.add_argument("--interval", type=float, default=10,
                        help="minutes between checks (default: 10)")
    parser.add_argument("--once", action="store_true",
                        help="check once and exit")
    parser.add_argument("--test", action="store_true",
                        help="send a test notification and exit")
    parser.add_argument("--channel-id", default=CHANNEL_ID,
                        help="YouTube channel ID (default: Danidev's)")
    parser.add_argument("--state-file", type=Path, default=DEFAULT_STATE_FILE,
                        help="where seen video IDs are stored")
    return parser.parse_args(argv)


def main(argv=None):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args(argv)

    if args.test:
        notify(f"{CHANNEL_NAME} notifier", "Test notification: notifications are working.")
        return 0

    log.info("Watching %s (channel %s), checking every %g min", CHANNEL_NAME,
             args.channel_id, args.interval)
    try:
        run(args)
    except KeyboardInterrupt:
        log.info("Stopped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
