"""
query_service.py
================
שכבת שירותי השאילתה (Query Services) לפרויקט קונקורדנציה - תעודות לידה.

מממש את השירותים הנדרשים מתוך מסמך האפיון:
  1. שליפת תעודות לפי נתונים מובנים (בית חולים / עיר / טווח תאריכים) וגם לפי מילה
  2. הצגת כל המילים בטקסט - הכל, או מסוננת לפי תעודה/ות ספציפיות
  3. הצגת ההקשר של מילה (KWIC - Key Word In Context), עם דפדוף בין כל המופעים
     - קורא את הטקסט האמיתי מהקובץ הפיזי (לא רק טווחי שורות מהמסד)
  4. אינדקס מלא לכל מילה - בשני סוגי מיקום: (LINE_NUM+PAGE_NUM) וגם (SENTENCE_NUM+PARAGRAPH_NUM)
  5. איתור מילה לפי מיקום (למשל: "מה המילה בשורה 5 בתעודה X")
  6. סטטיסטיקות - מס' תווים/מילים למשפט/פסקה/תעודה, ורשימת שכיחות מילים

כל פונקציה מקבלת cursor פתוח (oracledb) ומחזירה נתונים - אין ניהול connection כאן,
כדי שאפשר יהיה לקרוא לשירותים האלה גם מ-CLI, גם מ-GUI, וגם מבדיקות (pytest).
"""

import os
import datetime
import oracledb
from typing import Optional, List, Dict, Any


def _rows_to_dicts(cursor) -> List[Dict[str, Any]]:
    """
    ממירה תוצאות שאילתה ל-list של dict-ים, בשימוש חוזר בכל השירותים
    בקובץ הזה במקום לשכפל cols=[...]; return [dict(zip(...))...] בכל
    פונקציה בנפרד.

    כמו כן מעצבת כל עמודת תאריך/שעה (datetime.date/datetime.datetime
    שמוחזרת מ-oracledb, למשל ISSUE_DATE) כמחרוזת DD/MM/YYYY - אחרת
    Flask's jsonify מסדר אובייקטי datetime בברירת המחדל שלו לפורמט
    RFC-822 באנגלית ("Sat, 06 Jan 2024 00:00:00 GMT"), שגם לא קריא
    בעברית וגם ארוך מדי לעמודת טבלה (מוצג חתוך בממשק).
    """
    cols = [d[0] for d in cursor.description]
    rows = []
    for raw_row in cursor.fetchall():
        row = {}
        for col, value in zip(cols, raw_row):
            if isinstance(value, datetime.datetime):
                value = (
                    value.strftime("%d/%m/%Y %H:%M")
                    if (value.hour or value.minute or value.second)
                    else value.strftime("%d/%m/%Y")
                )
            elif isinstance(value, datetime.date):
                value = value.strftime("%d/%m/%Y")
            row[col] = value
        rows.append(row)
    return rows


def reconstruct_certificate_from_index(cursor, certificate_id: int) -> Dict[str, Any]:
    """
    מרכיב מחדש את הטקסט של אישור הלידה מתוך אינדקס המילים בלבד,
    תוך התחשבות בחלוקה לפסקאות ולשורות שנשמרה במסד הנתונים.

    מחזירה dict עם "text" (המחרוזת המלאה, לתצוגה כמו קודם) וגם
    "lines" - רשימת {"line_num", "text"} אחת לכל שורה שהוצגה, עם
    ה-LINE_NUM האמיתי מה-DB. בלי זה, לקוח שרוצה לקפוץ/להדגיש שורה
    ספציפית (למשל מתוך "הקשר המילה") נאלץ לנחש אותה בחיפוש טקסטואלי
    חופשי על כל המסמך - מה שמדגיש כל מופע של המילה בטעות, לא רק את
    זה שממנו הגיע הקישור.
    """
    cursor.execute("""
        SELECT wo.PARAGRAPH_NUM, wo.LINE_NUM, w.WORD_TEXT
        FROM WORD_OCCURRENCE wo
        JOIN WORDS w ON wo.WORD_ID = w.WORD_ID
        WHERE wo.CERTIFICATE_ID = :1
        ORDER BY wo.PARAGRAPH_NUM, wo.LINE_NUM, wo.WORD_POSITION
    """, [certificate_id])

    rows = cursor.fetchall()
    if not rows:
        return {"text": "לא נמצאו נתונים עבור תעודה זו.", "lines": []}

    reconstructed_lines = []      # להצגה כטקסט מלא (כמו קודם)
    line_entries = []             # {"line_num", "text"} - אחת לכל שורה אמיתית
    current_line_words = []

    # אתחול המשתנים לפי המילה הראשונה
    current_para = rows[0][0]
    current_line = rows[0][1]

    def _flush_line():
        text = " ".join(current_line_words)
        reconstructed_lines.append(text)
        line_entries.append({"line_num": current_line, "text": text})

    for para, line, word in rows:
        # אם התחלנו פסקה חדשה
        if para != current_para:
            _flush_line()  # סגירת השורה הקודמת
            reconstructed_lines.append("")  # שורת רווח להפרדה בין פסקאות
            current_line_words = [word]
            current_para = para
            current_line = line

        # אם התחלנו שורה חדשה באותה פסקה
        elif line != current_line:
            _flush_line()
            current_line_words = [word]
            current_line = line

        # המשך של אותה שורה
        else:
            current_line_words.append(word)

    # הוספת השורה האחרונה שנשארה
    if current_line_words:
        _flush_line()

    return {"text": "\n".join(reconstructed_lines), "lines": line_entries}

# ======================================================================
# 1. שליפת תעודות - לפי נתונים מובנים וגם לפי מילה
# ======================================================================

def search_certificates(
    cursor,
    hospital_name: Optional[str] = None,
    city: Optional[str] = None,
    date_from: Optional[str] = None,   # 'DD/MM/YYYY'
    date_to: Optional[str] = None,     # 'DD/MM/YYYY'
    word: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    שליפת תעודות לידה לפי כל שילוב של: שם בית חולים, עיר, טווח תאריכים, ומילה
    שמופיעה בתוך התעודה. כל הפרמטרים אופציונליים - אם לא סופק כלום, מחזיר הכל.
    """
    conditions = []
    params: Dict[str, Any] = {}

    base_query = """
        SELECT DISTINCT bc.CERTIFICATE_ID, bc.FILE_PATH, bc.ISSUE_DATE,
               h.HOSPITAL_NAME, h.CITY, m.FULL_NAME AS MOTHER_NAME
        FROM BIRTH_CERTIFICATE bc
        JOIN HOSPITAL h ON bc.HOSPITAL_ID = h.HOSPITAL_ID
        JOIN MOTHER m ON bc.MOTHER_ID = m.MOTHER_ID
    """

    if word:
        base_query += """
        JOIN WORD_OCCURRENCE wo ON wo.CERTIFICATE_ID = bc.CERTIFICATE_ID
        JOIN WORDS w ON w.WORD_ID = wo.WORD_ID
        """
        # LIKE-סיומת ולא שוויון מדויק: בעברית מילות יחס/יידוע (ה/ו/ב/כ/ל/מ/ש)
        # נדבקות למילה בלי רווח ("שהגב'"), ונשמרות כטוקן אחד. חיפוש שוויון
        # מדויק על "הגב" לא היה מוצא את "שהגב" - LIKE '%'||מילה כן.
        conditions.append("w.NORMALIZED_TEXT LIKE :word")
        params["word"] = f"%{word.lower()}"

    if hospital_name:
        conditions.append("h.HOSPITAL_NAME LIKE :hospital_name")
        params["hospital_name"] = f"%{hospital_name}%"

    if city:
        conditions.append("h.CITY = :city")
        params["city"] = city

    if date_from:
        conditions.append("bc.ISSUE_DATE >= TO_DATE(:date_from, 'DD/MM/YYYY')")
        params["date_from"] = date_from

    if date_to:
        conditions.append("bc.ISSUE_DATE <= TO_DATE(:date_to, 'DD/MM/YYYY')")
        params["date_to"] = date_to

    if conditions:
        base_query += " WHERE " + " AND ".join(conditions)

    base_query += " ORDER BY bc.ISSUE_DATE"

    cursor.execute(base_query, params)
    return _rows_to_dicts(cursor)


# ======================================================================
# 2. הצגת כל המילים בטקסט - הכל, או מסוננת לפי תעודה/ות
# ======================================================================

def list_all_words(cursor, certificate_ids: Optional[List[int]] = None) -> List[Dict[str, Any]]:
    """
    מחזיר רשימת מילים ייחודיות, עם מספר המופעים הכולל שלהן.
    אם certificate_ids לא סופק - מחזיר לפי כל בסיס הנתונים.
    אם סופק - מסנן רק למופעים בתוך אותן תעודות.
    """
    if certificate_ids:
        placeholders = ", ".join(f":id{i}" for i in range(len(certificate_ids)))
        query = f"""
            SELECT w.WORD_ID, w.WORD_TEXT, w.NORMALIZED_TEXT, COUNT(*) AS OCCURRENCE_COUNT
            FROM WORDS w
            JOIN WORD_OCCURRENCE wo ON wo.WORD_ID = w.WORD_ID
            WHERE wo.CERTIFICATE_ID IN ({placeholders})
            GROUP BY w.WORD_ID, w.WORD_TEXT, w.NORMALIZED_TEXT
            ORDER BY w.WORD_TEXT
        """
        params = {f"id{i}": cid for i, cid in enumerate(certificate_ids)}
        cursor.execute(query, params)
    else:
        cursor.execute("""
            SELECT w.WORD_ID, w.WORD_TEXT, w.NORMALIZED_TEXT, COUNT(wo.OCCURRENCE_ID) AS OCCURRENCE_COUNT
            FROM WORDS w
            LEFT JOIN WORD_OCCURRENCE wo ON wo.WORD_ID = w.WORD_ID
            GROUP BY w.WORD_ID, w.WORD_TEXT, w.NORMALIZED_TEXT
            ORDER BY w.WORD_TEXT
        """)

    return _rows_to_dicts(cursor)


# ======================================================================
# 3. הקשר של מילה (KWIC) - שליפת השורות מקובץ הטקסט הפיזי
# ======================================================================

def get_word_context(cursor, word: str, base_dir: str = "", context_lines: int = 1) -> List[Dict[str, Any]]:
    """
    מאתר את הקשר המילה ישירות מתוך בסיס הנתונים (ללא תלות בקבצים פיזיים),
    על ידי הרכבה מחדש של המשפטים מתוך טבלת מופעי המילים.
    """
    cursor.execute("""
        SELECT wo.OCCURRENCE_ID, wo.CERTIFICATE_ID, wo.SENTENCE_NUM, wo.PARAGRAPH_NUM,
               wo.LINE_NUM, bc.FILE_PATH
        FROM WORD_OCCURRENCE wo
        JOIN WORDS w ON w.WORD_ID = wo.WORD_ID
        JOIN BIRTH_CERTIFICATE bc ON bc.CERTIFICATE_ID = wo.CERTIFICATE_ID
        WHERE w.NORMALIZED_TEXT LIKE :word
        ORDER BY wo.CERTIFICATE_ID, wo.SENTENCE_NUM
    """, {"word": f"%{word.lower()}"})
    occurrences = cursor.fetchall()

    results = []
    for occ_id, cert_id, sent_num, para_num, line_num, file_path in occurrences:
        # טווח המשפטים שאנחנו רוצים להציג כ"הקשר"
        lo, hi = sent_num - context_lines, sent_num + context_lines
        
        # שליפת המילים מאותם משפטים כדי להרכיב את הטקסט
        cursor.execute("""
            SELECT w.WORD_TEXT, wo.SENTENCE_NUM
            FROM WORD_OCCURRENCE wo
            JOIN WORDS w ON w.WORD_ID = wo.WORD_ID
            WHERE wo.CERTIFICATE_ID = :cert_id
              AND wo.SENTENCE_NUM BETWEEN :lo AND :hi
            ORDER BY wo.WORD_POSITION
        """, {"cert_id": cert_id, "lo": lo, "hi": hi})
        
        words_in_context = cursor.fetchall()
        
        if not words_in_context:
            continue
            
        # הרכבת המילים למשפט מחובר
        extracted_text = " ".join([row[0] for row in words_in_context])

        results.append({
            "occurrence_id": occ_id,
            "certificate_id": cert_id,
            "file_path": file_path,
            "sentence_num": sent_num,
            "paragraph_num": para_num,
            "target_line_num": line_num,
            "actual_text": extracted_text,
            "context_sentence_range": [{"start_sentence": lo, "end_sentence": hi}]
        })

    return results


# ======================================================================
# 4. אינדקס מלא - שני סוגי מיקום: (שורה+עמוד) וגם (משפט+פסקה)
# ======================================================================

def get_word_index(cursor, word: str, certificate_id: Optional[int] = None) -> List[Dict[str, Any]]:
    """
    מחזיר את כל המיקומים של מילה נתונה, בשני ייצוגי מיקום שונים
    בו-זמנית (כפי שנדרש באפיון):
      - מיקום פיזי:  LINE_NUM + PAGE_NUM
      - מיקום מבני:  SENTENCE_NUM + PARAGRAPH_NUM
    ניתן לסנן לתעודה ספציפית, או להשאיר ריק לכל בסיס הנתונים.
    """
    query = """
        SELECT wo.OCCURRENCE_ID, wo.CERTIFICATE_ID, bc.FILE_PATH, wo.WORD_POSITION,
               wo.LINE_NUM, wo.PAGE_NUM,
               wo.SENTENCE_NUM, wo.PARAGRAPH_NUM
        FROM WORD_OCCURRENCE wo
        JOIN WORDS w ON w.WORD_ID = wo.WORD_ID
        JOIN BIRTH_CERTIFICATE bc ON bc.CERTIFICATE_ID = wo.CERTIFICATE_ID
        WHERE w.NORMALIZED_TEXT LIKE :word
    """
    params = {"word": f"%{word.lower()}"}
    if certificate_id is not None:
        query += " AND wo.CERTIFICATE_ID = :cert_id"
        params["cert_id"] = certificate_id
    query += " ORDER BY wo.CERTIFICATE_ID, wo.WORD_POSITION"

    cursor.execute(query, params)
    return _rows_to_dicts(cursor)


# ======================================================================
# 5. איתור מילה לפי מיקום  (למשל: "מה המילה בשורה 5, תעודה 12")
# ======================================================================

def find_word_by_position(
    cursor,
    certificate_id: int,
    line_num: Optional[int] = None,
    sentence_num: Optional[int] = None,
    paragraph_num: Optional[int] = None,
    word_position: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """
    השירות ההופכי ל-get_word_index: נותנים מיקום (לפי שורה, או לפי
    משפט/פסקה, או לפי מיקום גלובלי), ומקבלים אילו מילים נמצאות שם.
    אפשר לשלב כמה קריטריונים יחד לצמצום התוצאה.
    """
    conditions = ["wo.CERTIFICATE_ID = :cert_id"]
    params: Dict[str, Any] = {"cert_id": certificate_id}

    if line_num is not None:
        conditions.append("wo.LINE_NUM = :line_num")
        params["line_num"] = line_num
    if sentence_num is not None:
        conditions.append("wo.SENTENCE_NUM = :sentence_num")
        params["sentence_num"] = sentence_num
    if paragraph_num is not None:
        conditions.append("wo.PARAGRAPH_NUM = :paragraph_num")
        params["paragraph_num"] = paragraph_num
    if word_position is not None:
        conditions.append("wo.WORD_POSITION = :word_position")
        params["word_position"] = word_position

    query = f"""
        SELECT wo.WORD_POSITION, w.WORD_TEXT, wo.LINE_NUM, wo.PAGE_NUM,
               wo.SENTENCE_NUM, wo.PARAGRAPH_NUM
        FROM WORD_OCCURRENCE wo
        JOIN WORDS w ON w.WORD_ID = wo.WORD_ID
        WHERE {" AND ".join(conditions)}
        ORDER BY wo.WORD_POSITION
    """
    cursor.execute(query, params)
    return _rows_to_dicts(cursor)


# ======================================================================
# 6. סטטיסטיקות - תווים/מילים למשפט/פסקה/תעודה, ושכיחות מילים
# ======================================================================

def get_certificate_statistics(cursor, certificate_id: int) -> Dict[str, Any]:
    """
    סטטיסטיקה על תעודה בודדת: מספר מילים כולל, מספר משפטים, מספר
    פסקאות, ומספר תווים כולל (מחושב מסכום אורכי WORD_TEXT - קירוב
    סביר בלי לשמור את הטקסט המלא במסד הנתונים, כפי שנדרש באפיון).
    """
    cursor.execute("""
        SELECT COUNT(*) AS WORD_COUNT,
               COALESCE(SUM(LENGTH(w.WORD_TEXT)), 0) AS CHAR_COUNT
        FROM WORD_OCCURRENCE wo
        JOIN WORDS w ON w.WORD_ID = wo.WORD_ID
        WHERE wo.CERTIFICATE_ID = :cert_id
    """, {"cert_id": certificate_id})
    word_count, char_count = cursor.fetchone()

    cursor.execute(
        "SELECT COUNT(*) FROM SENTENCE WHERE CERTIFICATE_ID = :cert_id",
        {"cert_id": certificate_id},
    )
    sentence_count = cursor.fetchone()[0]

    cursor.execute(
        "SELECT COUNT(*) FROM PARAGRAPH_T WHERE CERTIFICATE_ID = :cert_id",
        {"cert_id": certificate_id},
    )
    paragraph_count = cursor.fetchone()[0]

    return {
        "certificate_id": certificate_id,
        "word_count": word_count,
        "char_count": char_count,
        "sentence_count": sentence_count,
        "paragraph_count": paragraph_count,
        "avg_words_per_sentence": round(word_count / sentence_count, 2) if sentence_count else 0,
    }


def get_word_frequency(cursor, top_n: int = 20, certificate_id: Optional[int] = None) -> List[Dict[str, Any]]:
    """
    רשימת שכיחות מילים: המילים הנפוצות ביותר, לכל בסיס הנתונים או
    לתעודה ספציפית.
    """
    query = """
        SELECT w.WORD_TEXT, COUNT(*) AS FREQUENCY
        FROM WORD_OCCURRENCE wo
        JOIN WORDS w ON w.WORD_ID = wo.WORD_ID
    """
    params: Dict[str, Any] = {}
    if certificate_id is not None:
        query += " WHERE wo.CERTIFICATE_ID = :cert_id"
        params["cert_id"] = certificate_id

    query += """
        GROUP BY w.WORD_TEXT
        ORDER BY FREQUENCY DESC
        FETCH FIRST :top_n ROWS ONLY
    """
    params["top_n"] = top_n

    cursor.execute(query, params)
    return _rows_to_dicts(cursor)


# ======================================================================
# הדגמה קצרה (הרצה ישירה של הקובץ) - לא חובה, נוח לבדיקה ידנית
# ======================================================================

if __name__ == "__main__":
    # פרטי החיבור נטענים מ-server/.env (ראו server/config/db.py) ולא
    # כתובים כאן בקוד - עקבי עם הכלל שכבר חל על שאר הפרויקט (ראו
    # הערת האבטחה ב-db.py וב-Birth_parser.main()).
    from server.config.db import DB_USER, DB_PASSWORD, DB_DSN

    with oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN) as connection:
        with connection.cursor() as cursor:
            print("=== כל התעודות ===")
            for row in search_certificates(cursor):
                print(row)

            print("\n=== 10 המילים הנפוצות ביותר ===")
            for row in get_word_frequency(cursor, top_n=10):
                print(row)