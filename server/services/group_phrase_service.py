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

def get_or_create_word(cursor, word_text: str) -> int:
    """
    מאתר מילה קיימת בטבלת WORDS לפי הטקסט המנורמל, או יוצר אותה אם
    היא עוד לא קיימת (למשל מילה שהמשתמש רוצה להוסיף לקבוצה, אך היא
    טרם הופיעה בפועל באף תעודה שנטענה).
    """
    normalized = normalize(word_text)
    cursor.execute("SELECT WORD_ID FROM WORDS WHERE NORMALIZED_TEXT = :1", [normalized])
    row = cursor.fetchone()
    if row:
        return row[0]

    word_id_var = cursor.var(int)
    cursor.execute(
        """
        INSERT INTO WORDS (WORD_TEXT, NORMALIZED_TEXT)
        VALUES (:1, :2)
        RETURNING WORD_ID INTO :3
        """,
        [word_text, normalized, word_id_var],
    )
    return word_id_var.getvalue()[0]


# ======================================================================
# 1. קבוצות מילים - CRUD
# ======================================================================

def create_word_group(cursor, group_name: str, description: Optional[str] = None) -> int:
    """יוצר קבוצת מילים חדשה. שם הקבוצה חייב להיות ייחודי (UNIQUE בסכימה)."""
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
    """
    מוסיף מילה לקבוצה. אם המילה כבר משויכת לקבוצה - לא עושה כלום
    (כדי לא ליפול על שגיאת PK כפול).
    """
    word_id = get_or_create_word(cursor, word_text)
    cursor.execute(
        "SELECT 1 FROM GROUP_WORD WHERE GROUP_ID = :1 AND WORD_ID = :2",
        [group_id, word_id],
    )
    if cursor.fetchone():
        return  # כבר קיים בקבוצה - אין צורך להוסיף שוב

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
    """
    "אינדקס רק למילים באותה קבוצה" - בדיוק כמו query_service.get_word_index,
    אבל מוגבל למילים ששייכות לקבוצה נתונה, ועם שני סוגי המיקום גם יחד
    (LINE_NUM+PAGE_NUM, וגם SENTENCE_NUM+PARAGRAPH_NUM).
    """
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
    """
    מגדיר ביטוי לשוני חדש: מפרק אותו לטוקנים (באותה טוקניזציה של
    הפרסר), יוצר/מאתר כל מילה בטבלת WORDS, ושומר את הסדר שלהן
    ב-PHRASE_WORD. לא מזהה מופעים בפועל בשלב הזה - זה תפקידה של
    find_phrase_occurrences (שירות נפרד, ראה למטה).

    get-or-create לפי PHRASE_TEXT (שהוא UNIQUE בסכימה): אם המשתמש
    מגדיר ביטוי שכבר קיים בדיוק, מחזירים את ה-PHRASE_ID הקיים במקום
    להיכשל על הפרת אילוץ ייחודיות - עקבי עם כל שאר פונקציות ה-
    get_or_create_* בפרויקט.
    """
    cursor.execute("SELECT PHRASE_ID FROM PHRASE WHERE PHRASE_TEXT = :1", [phrase_text])
    row = cursor.fetchone()
    if row:
        return row[0]

    words = tokenize_words(phrase_text)
    if not words:
        raise ValueError(f"לא ניתן לפרק את הביטוי למילים: {phrase_text!r}")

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

    for position, word_text in enumerate(words, start=1):
        word_id = get_or_create_word(cursor, word_text)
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
# 3. ביטויים לשוניים - זיהוי מופעים בטקסט (האלגוריתם המרכזי)
# ======================================================================

def find_phrase_occurrences(cursor, phrase_id: int, persist: bool = True) -> List[Dict[str, Any]]:
    """
    מוצא את כל המקומות בטקסט (בכל התעודות) שבהם רצף המילים של הביטוי
    מופיע ברצף מדויק - כלומר מילה 1 בביטוי נמצאת במיקום P בתעודה
    מסוימת, מילה 2 במיקום P+1 *באותה תעודה*, וכן הלאה, עד מילה N
    במיקום P+N-1.

    התאמה מדויקת בלבד לפי WORD_ID - בכוונה בלי הרחבת קידומות עבריות
    (בניגוד לחיפוש מילה בקונקורדנציה): ביטוי לשוני מוגדר כרצף סדור
    ומדויק של מילים, ולכן צריך להימצא בדיוק כפי שהוגדר, לא בגרסאות
    עם אותיות נוספות.

    שיטת העבודה: לוקחים את כל המופעים של המילה *הראשונה* בביטוי
    (בד"כ הכי נדיר/ממוקד מבין מילות הביטוי), ובודקים סביב כל מופע
    כזה האם שאר מילות הביטוי מופיעות ברצף במיקומים העוקבים. זה יעיל
    כי לא סורקים את כל WORD_OCCURRENCE - רק את המועמדים הרלוונטיים.

    אם persist=True (ברירת מחדל) - שומר את המופעים שנמצאו ל-
    PHRASE_OCCURRENCE (תוך דילוג על מופעים שכבר נשמרו קודם, כדי לא
    ליצור כפילויות אם הפונקציה מופעלת כמה פעמים).
    """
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
                continue  # כבר נשמר בעבר - לא כופלים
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
    """
    שולף את המופעים השמורים כבר ב-PHRASE_OCCURRENCE (בלי לחשב מחדש),
    יחד עם שם הקובץ - לתצוגה נוחה למשתמש. זה השירות ל"לבקש את
    הופעותיו הנוספות" של ביטוי שכבר אותר.
    """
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
    """
    מוחקת ביטוי לשוני וכל מה שתלוי בו.

    שימי לב: PHRASE_WORD מוגדרת עם ON DELETE CASCADE על PHRASE_ID
    (ראו Tabels_script.sql) ולכן נמחקת אוטומטית. PHRASE_OCCURRENCE
    לעומת זאת *לא* מוגדרת עם CASCADE על PHRASE_ID בסכימה - לכן צריך
    למחוק את המופעים שלה במפורש כאן, לפני מחיקת הביטוי עצמו, אחרת
    המחיקה הייתה נכשלת עם שגיאת מפתח זר (ORA-02292).

    מחזירה True אם נמחקה שורת ביטוי, False אם לא נמצא ביטוי כזה.
    """
    cursor.execute("DELETE FROM PHRASE_OCCURRENCE WHERE PHRASE_ID = :1", [phrase_id])
    cursor.execute("DELETE FROM PHRASE WHERE PHRASE_ID = :1", [phrase_id])
    return cursor.rowcount > 0


def search_text_for_phrase(cursor, phrase_text: str) -> List[Dict[str, Any]]:
    """
    "לחפש אם הוא נמצא בטקסט" - נוחות: מקבל טקסט חופשי (לא PHRASE_ID),
    בודק אם הביטוי כבר מוגדר; אם לא - יוצר אותו; ואז מריץ זיהוי מופעים
    ומחזיר את התוצאה. שירות אחד שמכסה את התרחיש "יש לי ביטוי, תגידי לי
    אם הוא מופיע".
    """
    cursor.execute("SELECT PHRASE_ID FROM PHRASE WHERE PHRASE_TEXT = :1", [phrase_text])
    row = cursor.fetchone()
    if row:
        phrase_id = row[0]
    else:
        phrase_id = create_phrase(cursor, phrase_text)

    return find_phrase_occurrences(cursor, phrase_id, persist=True)