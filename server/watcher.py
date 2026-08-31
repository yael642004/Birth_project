"""
Equivalent to a Chokidar watcher in Node.js: scans the server/data/inbox 
directory in the background, automatically processing any new .txt file 
and moving it to processed/errors based on the result, independently of the UI.

Implemented with a simple polling loop in a separate thread (without relying 
on external packages like watchdog), as it handles a local disk directory 
under low load — a 2-second polling interval is sufficient for stability here[cite: 1].
"""

import os
import shutil
import threading
import time

from server.config.db import get_cursor
from server.services import Birth_parser as bp

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
INBOX_DIR = os.path.join(DATA_DIR, "inbox")
PROCESSED_DIR = os.path.join(DATA_DIR, "processed")
ERRORS_DIR = os.path.join(DATA_DIR, "errors")

POLL_SECONDS = 2


def _process_pending_files():
    """ Scans the inbox directory for pending text files, processes each one through 
    the parser service, and relocates them to the appropriate target folder[cite: 1]. """
    for _dir in (INBOX_DIR, PROCESSED_DIR, ERRORS_DIR):
        os.makedirs(_dir, exist_ok=True)

    txt_files = [f for f in os.listdir(INBOX_DIR) if f.lower().endswith(".txt")]
    if not txt_files:
        return

    with get_cursor() as (connection, cursor):
        for filename in txt_files:
            file_path = os.path.join(INBOX_DIR, filename)
            print(f" [watcher] Processing file from inbox: {filename}")
            try:
                result = bp.load_certificate_file(connection, cursor, file_path)
                target_dir = ERRORS_DIR if result["status"] == "error" else PROCESSED_DIR
                shutil.move(file_path, os.path.join(target_dir, filename))
                print(f"   -> {result['status']}")
            except Exception as exc:  # noqa: BLE001 - want to continue even if a single file fails
                print(f" Critical error processing {filename}: {exc}")
                shutil.move(file_path, os.path.join(ERRORS_DIR, filename))


def _watch_loop():
    """Continuous background loop that polls the inbox folder at regular intervals[cite: 1]. """
    print(f"[watcher] Monitoring directory: {INBOX_DIR}")
    while True:
        _process_pending_files()
        time.sleep(POLL_SECONDS)


def start_watcher():
    """Starts the watcher loop in a daemon thread so it does not block server shutdown[cite: 1]."""
    thread = threading.Thread(target=_watch_loop, daemon=True)
    thread.start()