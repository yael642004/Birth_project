"""
server/config/db.py
====================
נקודה יחידה לפרטי החיבור ל-Oracle ולפתיחת חיבור/קורסור.

זה המקבילה שלנו ל-server/config/db.js בפרויקט הדוגמה (שם: Pool של
pg שקורא DATABASE_URL מ-.env). אצלנו, במקום מחרוזת חיבור אחת,
Oracle עובד נוח יותר עם משתנים נפרדים (USER / PASSWORD / DSN),
ולכן כך גם בנוי קובץ ה-.env.

לעולם אין לשמור כאן סיסמה קשיחה - הערכים תמיד מגיעים ממשתני סביבה
(ראו .env.example לתבנית). קובץ ה-.env עצמו לא אמור לעלות ל-git.
"""

import os
import oracledb
from dotenv import load_dotenv

load_dotenv()

DB_USER = os.environ.get("ORACLE_USER", "concordance_user")
DB_PASSWORD = os.environ.get("ORACLE_PASSWORD", "")
DB_HOST = os.environ.get("ORACLE_HOST", "localhost")
DB_PORT = os.environ.get("ORACLE_PORT", "1521")
DB_SERVICE = os.environ.get("ORACLE_SERVICE", "XE")
DB_DSN = f"{DB_HOST}:{DB_PORT}/{DB_SERVICE}"


def get_connection():
    """
    פותח חיבור חדש ל-Oracle. כל בקשת HTTP בשרת פותחת ידית משלה
    ב-controller (דרך get_cursor למטה) וסוגרת אותה בסיום - אין חיבור
    גלובלי אחד שמוחזק פתוח בין בקשות, כדי שהשרת יהיה יציב גם תחת
    כמה בקשות שמגיעות יחד.
    """
    return oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)


class get_cursor:
    """
    Context manager נוח לשימוש בתוך controller:

        with get_cursor() as (connection, cursor):
            rows = query_service.search_certificates(cursor, ...)
            connection.commit()

    סוגר את הקורסור ואת החיבור אוטומטית גם אם נזרקת שגיאה באמצע.
    """

    def __enter__(self):
        self.connection = get_connection()
        self.cursor = self.connection.cursor()
        return self.connection, self.cursor

    def __exit__(self, exc_type, exc_val, exc_tb):
        try:
            self.cursor.close()
        finally:
            self.connection.close()
        return False
