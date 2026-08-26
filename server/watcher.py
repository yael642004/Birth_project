"""
server/watcher.py
===================
מקביל ל-Watcher עם chokidar ב-server.js אצלם: תיקיית server/data/inbox
נסרקת ברקע, וכל קובץ .txt חדש שמופיע בה מעובד אוטומטית ועובר
ל-processed/errors בהתאם לתוצאה - בלי תלות בממשק המשתמש.

מומש עם polling פשוט בת'רד נפרד (בלי תלות בחבילה חיצונית כמו
watchdog), כי מדובר בתיקייה מקומית על דיסק ולא בעומס גבוה - polling
כל 2 שניות מספיק ליציבות כאן.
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
    for _dir in (INBOX_DIR, PROCESSED_DIR, ERRORS_DIR):
        os.makedirs(_dir, exist_ok=True)

    txt_files = [f for f in os.listdir(INBOX_DIR) if f.lower().endswith(".txt")]
    if not txt_files:
        return

    with get_cursor() as (connection, cursor):
        for filename in txt_files:
            file_path = os.path.join(INBOX_DIR, filename)
            print(f"👀 [watcher] מעבד קובץ מ-inbox: {filename}")
            try:
                result = bp.load_certificate_file(connection, cursor, file_path)
                target_dir = ERRORS_DIR if result["status"] == "error" else PROCESSED_DIR
                shutil.move(file_path, os.path.join(target_dir, filename))
                print(f"   -> {result['status']}")
            except Exception as exc:  # noqa: BLE001 - רוצים להמשיך גם אם קובץ אחד נכשל
                print(f"   💥 שגיאה קריטית בעיבוד {filename}: {exc}")
                shutil.move(file_path, os.path.join(ERRORS_DIR, filename))


def _watch_loop():
    print(f"👉 [watcher] עוקב אחרי תיקייה: {INBOX_DIR}")
    while True:
        _process_pending_files()
        time.sleep(POLL_SECONDS)


def start_watcher():
    """מפעיל את הלולאה בת'רד daemon כדי שלא תעכב את כיבוי השרת."""
    thread = threading.Thread(target=_watch_loop, daemon=True)
    thread.start()
