"""
reload_from_processed.py
==========================
עוזר חד-פעמי: מעביר בחזרה מ-server/data/processed ל-server/data/inbox
את כל קבצי ה-.txt שכבר נטענו בעבר, ואז מריץ מיד את Birth_parser.main()
כדי לעבד אותם מחדש - שימושי אחרי תיקון בפרסר (כמו תיקון הטוקנייזר
לתאריך/שעה) שדורש טעינה חוזרת של כל התעודות הקיימות.

הרצה (מתיקיית השורש של הפרויקט, אחרי שהרצת את reload_cleanup.sql):
    python reload_from_processed.py

לפני ההרצה: ודאי ש-server/app.py (וה-watcher שבתוכו) לא רץ במקביל,
כדי ששני תהליכים לא ינסו לעבד את אותם קבצים בו-זמנית.
"""

import os
import shutil
import sys

SERVER_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "server")
DATA_DIR = os.path.join(SERVER_DIR, "data")
INBOX_DIR = os.path.join(DATA_DIR, "inbox")
PROCESSED_DIR = os.path.join(DATA_DIR, "processed")


def move_processed_back_to_inbox() -> int:
    if not os.path.isdir(PROCESSED_DIR):
        print(f"תיקיית processed לא נמצאה: {PROCESSED_DIR}")
        return 0

    os.makedirs(INBOX_DIR, exist_ok=True)
    txt_files = [f for f in os.listdir(PROCESSED_DIR) if f.lower().endswith(".txt")]

    for filename in txt_files:
        shutil.move(os.path.join(PROCESSED_DIR, filename), os.path.join(INBOX_DIR, filename))
        print(f"↩️  הועבר בחזרה ל-inbox: {filename}")

    return len(txt_files)


if __name__ == "__main__":
    moved = move_processed_back_to_inbox()
    if moved == 0:
        print("לא נמצאו קבצים ב-processed להעברה - אין מה לעבד מחדש.")
        sys.exit(0)

    print(f"\nהועברו {moved} קבצים בחזרה ל-inbox. מריץ עיבוד מחדש...\n")

    # שימוש חוזר בפונקציית הטעינה האצווה הקיימת - אותה לוגיקה בדיוק
    # שרצה מה-watcher/מה-CLI, כדי לא לשכפל קוד חיבור/עיבוד.
    from server.services.Birth_parser import main as run_batch_load
    run_batch_load()