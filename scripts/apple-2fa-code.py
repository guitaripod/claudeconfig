#!/usr/bin/env python3
"""Prints the Apple Account verification code that reached this Mac by text message, for asc's
`ASC_WEB_2FA_CODE_COMMAND`, so an Apple web session signs in with nobody at the keyboard.

Apple first sends its code to trusted devices as a pop-up, which no script can read. asc runs this
command, and when no text has come within the first wait it prints a code that is wrong on purpose:
asc then asks Apple for the phone fallback, an SMS the iPhone forwards to Messages on this Mac
(Text Message Forwarding), and runs the command again, which this time waits for that text.

With `--texted` it waits for the text and nothing else, for a sign-in that asked Apple for one up front
(`ASC_WEB_2FA_METHOD=sms`, asc 5.16 and later), which needs no wrong code and is what `libra login` does.

Reads `~/Library/Messages/chat.db` read-only, so the process running it needs Full Disk Access.
Only texts that arrived after the sign-in began count, and only ones that name Apple.
"""
from __future__ import annotations

import os
import re
import sqlite3
import sys
import time
from pathlib import Path

DATABASE = Path.home() / "Library/Messages/chat.db"
STATE = Path(os.environ.get("TMPDIR", "/tmp")) / "apple-2fa-code.began"
APPLE_EPOCH = 978307200
FIRST_WAIT = 25
FALLBACK_WAIT = 150
ATTEMPT_LIFETIME = 600
WRONG_ON_PURPOSE = "000000"
CODE = re.compile(rb"(?<!\d)(\d{6})(?!\d)")


def newest_code(since: float) -> str | None:
    """The code in the newest text from Apple that arrived after `since`, a Unix time."""
    connection = sqlite3.connect(f"file:{DATABASE}?mode=ro", uri=True)
    try:
        rows = connection.execute(
            "select text, attributedBody from message where is_from_me = 0 and date > ? "
            "order by date desc limit 20",
            (int((since - APPLE_EPOCH) * 1_000_000_000),),
        ).fetchall()
    finally:
        connection.close()
    for text, body in rows:
        words = text.encode() if text else (body or b"")
        if b"Apple" not in words and b"apple.com" not in words:
            continue
        found = CODE.search(words)
        if found:
            return found.group(1).decode()
    return None


def wait_for_code(since: float, seconds: float) -> str | None:
    """Looks for the code once a second until it arrives or `seconds` pass."""
    deadline = time.time() + seconds
    while time.time() < deadline:
        code = newest_code(since)
        if code:
            return code
        time.sleep(1)
    return None


def began() -> float | None:
    """When the sign-in this run belongs to began, if an earlier run of it left that behind."""
    try:
        moment = float(STATE.read_text())
    except (OSError, ValueError):
        return None
    return moment if time.time() - moment < ATTEMPT_LIFETIME else None


def print_texted() -> int:
    """Prints the code of the text Apple was just asked for."""
    code = wait_for_code(time.time() - 5, FALLBACK_WAIT)
    if code is None:
        print("no Apple code arrived by text message", file=sys.stderr)
        return 1
    print(code)
    return 0


def main() -> int:
    if "--texted" in sys.argv[1:]:
        return print_texted()
    earlier = began()
    if earlier is None:
        start = time.time() - 5
        STATE.write_text(str(start))
        code = wait_for_code(start, FIRST_WAIT)
        if code is None:
            print(WRONG_ON_PURPOSE)
            return 0
    else:
        code = wait_for_code(earlier, FALLBACK_WAIT)
    STATE.unlink(missing_ok=True)
    if code is None:
        print("no Apple code arrived by text message", file=sys.stderr)
        return 1
    print(code)
    return 0


if __name__ == "__main__":
    sys.exit(main())
