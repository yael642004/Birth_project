"""
group_phrase_service.py
========================
שירותי "קבוצות מילים" ו"ביטויים לשוניים" - הדרישות הנוספות מהאפיון
שטרם מומשו:

  ▪ "מתן אפשרות למשתמש להגדיר קבוצות של מילים... ולהציג את המופעים
     שלהן בטקסט"
  ▪ "מתן אפשרות למשתמש לאחסן ביטויים לשוניים... 'ביטוי לשוני' הוא
     בעצם רצף סדור של מלים... לחפש אם הוא נמצא בטקסט..."
  ▪ "עבור קבוצת מילים שהוגדרה - אפשרות להציג אינדקס רק למילים
     באותה קבוצה"

מבוסס על הטבלאות שכבר קיימות בסכימה: WORD_GROUP, GROUP_WORD,
PHRASE, PHRASE_WORD, PHRASE_OCCURRENCE - ומשתמש ב-WORD_OCCURRENCE
הקיים (מהפרסר) כדי לזהות איפה מילות הקבוצה/הביטוי מופיעות בפועל,
בלי לסרוק טקסט מחדש.
"""

import oracledb
from typing import Optional, List, Dict, Any

# שימוש חוזר ב-helper שממיר שורות ל-dict-ים ומעצב תאריכים (DD/MM/YYYY
# במקום ברירת המחדל המכוערת של Flask ל-datetime), כדי לא לשכפל אותו כאן
from server.services.query_service import _rows_to_dicts

# משתמשים באותה טוקניזציה בדיוק שהפרסר משתמש בה, כדי שביטוי מרובה-
# מילים יפורק בדיוק לאותם טוקנים שכבר נמצאים בטבלת WORDS (ולא ניצור
# בטעות "מילה" חדשה שלא תואמת את מה שכבר נטען).
from server.services.Birth_parser import tokenize_words, normalize


# ======================================================================
# עזר משותף: get-or-create למילה בודדת (לפי טקסט חופשי, לא רק מהפרסר)
# ======================================================================

def get_existing_word(cursor, word_text: str) -> int:
    """מוודא שהמילה אכן קיימת במאגר התעודות. אם לא, זורק שגיאה שעוצרת את הפעולה."""
    normalized = normalize(word_text)
    cursor.execute("SELECT WORD_ID FROM WORDS WHERE NORMALIZED_TEXT = :1", [normalized])
    row = cursor.fetchone()
    if not row:
        raise ValueError(f"המילה '{word_text}' לא קיימת במאגר. ניתן להשתמש רק במילים המופיעות בתעודות הלידה.")
    return row[0]

# ======================================================================
# 1. קבוצות מילים - CRUD
# ======================================================================

def create_word_group(cursor, group_name: str, description: Optional[str] = None) -> int:
    group_id_var = cursor.var(int)
    cursor.execute(
        """
        INSERT INTO WORD_GROUP (GROUP_NAME, DESCRIPTION)
        VALUES (:1, :2)
        RETURNING GROUP_ID INTO :3
        """,
        [group_name, description, group_id_var],
    )
    return group_id_var.getvalue()[0]

def add_word_to_group(cursor, group_id: int, word_text: str) -> None:
    # כאן אנו דורשים שהמילה תהיה קיימת. אם לא - תיזרק השגיאה מ-get_existing_word
    word_id = get_existing_word(cursor, word_text)
    
    cursor.execute(
        "SELECT 1 FROM GROUP_WORD WHERE GROUP_ID = :1 AND WORD_ID = :2",
        [group_id, word_id],
    )
    if cursor.fetchone():
        return  # כבר קיים בקבוצה

    cursor.execute(
        "INSERT INTO GROUP_WORD (GROUP_ID, WORD_ID) VALUES (:1, :2)",
        [group_id, word_id],
    )

def remove_word_from_group(cursor, group_id: int, word_text: str) -> None:
    normalized = normalize(word_text)
    cursor.execute(
        """
        DELETE FROM GROUP_WORD
        WHERE GROUP_ID = :1
          AND WORD_ID = (SELECT WORD_ID FROM WORDS WHERE NORMALIZED_TEXT = :2)
        """,
        [group_id, normalized],
    )

def list_word_groups(cursor) -> List[Dict[str, Any]]:
    cursor.execute("""
        SELECT wg.GROUP_ID, wg.GROUP_NAME, wg.DESCRIPTION, COUNT(gw.WORD_ID) AS WORD_COUNT
        FROM WORD_GROUP wg
        LEFT JOIN GROUP_WORD gw ON gw.GROUP_ID = wg.GROUP_ID
        GROUP BY wg.GROUP_ID, wg.GROUP_NAME, wg.DESCRIPTION
        ORDER BY wg.GROUP_NAME
    """)
    return _rows_to_dicts(cursor)

def list_words_in_group(cursor, group_id: int) -> List[Dict[str, Any]]:
    cursor.execute("""
        SELECT w.WORD_ID, w.WORD_TEXT, w.NORMALIZED_TEXT
        FROM WORDS w
        JOIN GROUP_WORD gw ON gw.WORD_ID = w.WORD_ID
        WHERE gw.GROUP_ID = :1
        ORDER BY w.WORD_TEXT
    """, [group_id])
    return _rows_to_dicts(cursor)

def get_group_index(cursor, group_id: int, certificate_id: Optional[int] = None) -> List[Dict[str, Any]]:
    query = """
        SELECT wo.OCCURRENCE_ID, wo.CERTIFICATE_ID, bc.FILE_PATH, w.WORD_TEXT, wo.WORD_POSITION,
               wo.LINE_NUM, wo.PAGE_NUM, wo.SENTENCE_NUM, wo.PARAGRAPH_NUM
        FROM WORD_OCCURRENCE wo
        JOIN WORDS w ON w.WORD_ID = wo.WORD_ID
        JOIN GROUP_WORD gw ON gw.WORD_ID = w.WORD_ID
        JOIN BIRTH_CERTIFICATE bc ON bc.CERTIFICATE_ID = wo.CERTIFICATE_ID
        WHERE gw.GROUP_ID = :group_id
    """
    params: Dict[str, Any] = {"group_id": group_id}
    if certificate_id is not None:
        query += " AND wo.CERTIFICATE_ID = :cert_id"
        params["cert_id"] = certificate_id
    query += " ORDER BY wo.CERTIFICATE_ID, wo.WORD_POSITION"
    cursor.execute(query, params)
    return _rows_to_dicts(cursor)

# ======================================================================
# 2. ביטויים לשוניים - הגדרה
# ======================================================================

def create_phrase(cursor, phrase_text: str) -> int:
    cursor.execute("SELECT PHRASE_ID FROM PHRASE WHERE PHRASE_TEXT = :1", [phrase_text])
    row = cursor.fetchone()
    if row:
        return row[0]

    words = tokenize_words(phrase_text)
    if not words:
        raise ValueError(f"לא ניתן לפרק את הביטוי למילים: {phrase_text!r}")

    # מוודאים שכל המילים בביטוי קיימות במסד הנתונים
    word_ids = []
    for w in words:
        word_ids.append(get_existing_word(cursor, w))

    phrase_id_var = cursor.var(int)
    cursor.execute(
        """
        INSERT INTO PHRASE (PHRASE_TEXT, WORD_COUNT)
        VALUES (:1, :2)
        RETURNING PHRASE_ID INTO :3
        """,
        [phrase_text, len(words), phrase_id_var],
    )
    phrase_id = phrase_id_var.getvalue()[0]

    for position, word_id in enumerate(word_ids, start=1):
        cursor.execute(
            "INSERT INTO PHRASE_WORD (PHRASE_ID, WORD_ID, POSITION) VALUES (:1, :2, :3)",
            [phrase_id, word_id, position],
        )

    return phrase_id

def list_phrases(cursor) -> List[Dict[str, Any]]:
    cursor.execute("""
        SELECT PHRASE_ID, PHRASE_TEXT, WORD_COUNT, CREATED_DATE
        FROM PHRASE
        ORDER BY CREATED_DATE DESC
    """)
    return _rows_to_dicts(cursor)

# ======================================================================
# 3. ביטויים לשוניים - זיהוי מופעים בטקסט
# ======================================================================

def find_phrase_occurrences(cursor, phrase_id: int, persist: bool = True) -> List[Dict[str, Any]]:
    cursor.execute(
        "SELECT POSITION, WORD_ID FROM PHRASE_WORD WHERE PHRASE_ID = :1 ORDER BY POSITION",
        [phrase_id],
    )
    phrase_words = cursor.fetchall()
    if not phrase_words:
        return []

    first_word_id = phrase_words[0][1]
    word_count = len(phrase_words)

    cursor.execute(
        """
        SELECT CERTIFICATE_ID, WORD_POSITION, LINE_NUM, SENTENCE_ID
        FROM WORD_OCCURRENCE
        WHERE WORD_ID = :1
        """,
        [first_word_id],
    )
    candidates = cursor.fetchall()

    found = []
    for cert_id, start_position, line_num, sentence_id in candidates:
        is_match = True
        for offset in range(1, word_count):
            expected_word_id = phrase_words[offset][1]
            cursor.execute(
                """
                SELECT 1 FROM WORD_OCCURRENCE
                WHERE CERTIFICATE_ID = :1 AND WORD_POSITION = :2 AND WORD_ID = :3
                """,
                [cert_id, start_position + offset, expected_word_id],
            )
            if not cursor.fetchone():
                is_match = False
                break

        if is_match:
            found.append({
                "certificate_id": cert_id,
                "start_position": start_position,
                "line_num": line_num,
                "sentence_id": sentence_id,
            })

    if persist:
        for occ in found:
            cursor.execute(
                """
                SELECT 1 FROM PHRASE_OCCURRENCE
                WHERE PHRASE_ID = :1 AND CERTIFICATE_ID = :2 AND START_POSITION = :3
                """,
                [phrase_id, occ["certificate_id"], occ["start_position"]],
            )
            if cursor.fetchone():
                continue
            cursor.execute(
                """
                INSERT INTO PHRASE_OCCURRENCE
                    (PHRASE_ID, CERTIFICATE_ID, START_POSITION, LINE_NUM, SENTENCE_ID)
                VALUES (:1, :2, :3, :4, :5)
                """,
                [phrase_id, occ["certificate_id"], occ["start_position"], occ["line_num"], occ["sentence_id"]],
            )

    return found

def get_phrase_occurrences(cursor, phrase_id: int) -> List[Dict[str, Any]]:
    cursor.execute("""
        SELECT po.POCCURRENCE_ID, po.CERTIFICATE_ID, bc.FILE_PATH,
               po.START_POSITION, po.LINE_NUM, po.SENTENCE_ID
        FROM PHRASE_OCCURRENCE po
        JOIN BIRTH_CERTIFICATE bc ON bc.CERTIFICATE_ID = po.CERTIFICATE_ID
        WHERE po.PHRASE_ID = :1
        ORDER BY po.CERTIFICATE_ID, po.START_POSITION
    """, [phrase_id])
    return _rows_to_dicts(cursor)


def delete_phrase(cursor, phrase_id: int) -> bool:
    cursor.execute("DELETE FROM PHRASE_OCCURRENCE WHERE PHRASE_ID = :1", [phrase_id])
    cursor.execute("DELETE FROM PHRASE WHERE PHRASE_ID = :1", [phrase_id])
    return cursor.rowcount > 0


def search_text_for_phrase(cursor, phrase_text: str) -> List[Dict[str, Any]]:
    cursor.execute("SELECT PHRASE_ID FROM PHRASE WHERE PHRASE_TEXT = :1", [phrase_text])
    row = cursor.fetchone()
    if row:
        phrase_id = row[0]
        return find_phrase_occurrences(cursor, phrase_id, persist=True)
    else:
        # כאן זורקים את השגיאה שתקפוץ בחלון למשתמש כשהביטוי לא מוגדר
        raise ValueError("לא מוגדר כביטוי, הגדר את הביטוי ואז חפש את הופעותיו.")