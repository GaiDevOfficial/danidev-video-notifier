# Danidev video notifier

A small background script that checks whether Danidev (https://www.youtube.com/@Danidev/videos)
has uploaded a new video, and shows a desktop notification when he has.

- Uses the channel's public YouTube RSS feed, so no API key or account is needed.
- Standard library only (Python 3.8+). No `pip install`.
- Remembers the videos it has seen in `state.json`, next to the script.
- Notifications use `notify-send` (package `libnotify`), which is standard on most Linux desktops.

## Run it

```bash
cd ~/Work/Projects/tools/danidev-video-notifier

python3 danidev_notifier.py --test       # check that notifications work
python3 danidev_notifier.py              # run forever, checking every 10 minutes
python3 danidev_notifier.py --interval 5 # check every 5 minutes instead
python3 danidev_notifier.py --once       # single check, for cron
```

On the first run it only records the current videos, so you do not get an alert
for an old upload. Alerts start with the next upload. To re-test, delete `state.json`.

Stop the foreground version with Ctrl+C.

## Run it in the background (systemd user service)

Create `~/.config/systemd/user/danidev-notifier.service`:

```ini
[Unit]
Description=Danidev new video notifier

[Service]
ExecStart=/usr/bin/python3 /home/belmegabor/Work/Projects/tools/danidev-video-notifier/danidev_notifier.py
Restart=on-failure
RestartSec=30

[Install]
WantedBy=default.target
```

Then:

```bash
systemctl --user daemon-reload
systemctl --user enable --now danidev-notifier.service
journalctl --user -u danidev-notifier.service -f    # live log
systemctl --user stop danidev-notifier.service      # stop it
```

## Files

- `danidev_notifier.py`: the script
- `state.json`: video IDs already seen (created on first run; delete it to reset)

## Notes

- The channel ID (`UCIabPXjvT5BVTxRDPCBBOOQ`) is hard-coded and can be overridden with `--channel-id`.
- The RSS feed lists the 15 most recent uploads. At a 10-minute interval that is far more than
  a channel uploads between checks.
