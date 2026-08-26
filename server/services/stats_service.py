"""
stats_service.py
=================
משלים את שירות הסטטיסטיקות הנדרש באפיון:

  "נתונים סטטיסטיים: מספר תווים במילה, במשפט, בעמוד, בפרק, בקובץ;
   מספר מילים במשפט, בפרק וכו'; רשימות שכיחות למלים."

ברמת התעודה הבודדת ורשימות השכיחות זה כבר קיים ב-query_service.py
(get_certificate_statistics, get_word_frequency) - כאן משלימים את
הרמות הפרטניות יותר שטרם היו מכוסות: מילה בודדת, משפט בודד, פסקה
בודדת, עמוד בודד, וכן תמונת מצב גלובלית על כל בסיס הנתונים.
"""

from typing import Dict, Any

# שימוש חוזר בפונקציות שכבר קיימות ותקינות, כדי לא לשכפל לוגיקה
from server.services.query_service import get_certificate_statistics, get_word_frequency  # noqa: F401


# ======================================================================
# 1. מספר תווים במילה בודדת
# ======================================================================

def get_word_char_count(cursor, word: str) -> Dict[str, Any]:
    """מספר התווים במילה נתונה ומספר ההופעות שלה."""
    cursor.execute(
        """
        SELECT w.WORD_TEXT, LENGTH(w.WORD_TEXT) AS CHAR_COUNT, COUNT(wo.OCCURRENCE_ID) AS WORD_COUNT
        FROM WORDS w
        LEFT JOIN WORD_OCCURRENCE wo ON wo.WORD_ID = w.WORD_ID
        WHERE w.NORMALIZED_TEXT = :1
        GROUP BY w.WORD_TEXT
        """,
        [word.lower()],
    )
    row = cursor.fetchone()
    if not row or not row[0]:
        return {"word": word, "found": False, "char_count": 0, "word_count": 0}
    
    return {"word": row[0], "found": True, "char_count": row[1], "word_count": row[2]}


# ======================================================================
# 2. מספר מילים/תווים במשפט בודד
# ======================================================================

def get_sentence_statistics(cursor, sentence_id: int) -> Dict[str, Any]:
    cursor.execute("""
        SELECT COUNT(*) AS WORD_COUNT, COALESCE(SUM(LENGTH(w.WORD_TEXT)), 0) AS CHAR_COUNT
        FROM WORD_OCCURRENCE wo
        JOIN WORDS w ON w.WORD_ID = wo.WORD_ID
        WHERE wo.SENTENCE_ID = :1
    """, [sentence_id])
    word_count, char_count = cursor.fetchone()

    cursor.execute(
        "SELECT CERTIFICATE_ID, PARAGRAPH_ID, SENTENCE_NUM, START_LINE, END_LINE "
        "FROM SENTENCE WHERE SENTENCE_ID = :1",
        [sentence_id],
    )
    meta = cursor.fetchone()

    return {
        "sentence_id": sentence_id,
        "certificate_id": meta[0] if meta else None,
        "paragraph_id": meta[1] if meta else None,
       # "sentence_num": meta[2] if meta else None, אני רוצה להוריד את השורה הכפולה בסטטיסטיקה
        "word_count": word_count,
        "char_count": char_count,
    }


# ======================================================================
# 3. מספר מילים/תווים/משפטים בפסקה בודדת
# ======================================================================

def get_paragraph_statistics(cursor, paragraph_id: int) -> Dict[str, Any]:
    cursor.execute("""
        SELECT COUNT(*) AS WORD_COUNT, COALESCE(SUM(LENGTH(w.WORD_TEXT)), 0) AS CHAR_COUNT
        FROM WORD_OCCURRENCE wo
        JOIN WORDS w ON w.WORD_ID = wo.WORD_ID
        WHERE wo.PARAGRAPH_ID = :1
    """, [paragraph_id])
    word_count, char_count = cursor.fetchone()

    cursor.execute(
        "SELECT COUNT(*) FROM SENTENCE WHERE PARAGRAPH_ID = :1", [paragraph_id]
    )
    sentence_count = cursor.fetchone()[0]

    cursor.execute(
        "SELECT CERTIFICATE_ID, PARAGRAPH_NUM FROM PARAGRAPH_T WHERE PARAGRAPH_ID = :1",
        [paragraph_id],
    )
    meta = cursor.fetchone()

    return {
        "paragraph_id": paragraph_id,
        "certificate_id": meta[0] if meta else None,
        # "paragraph_num": meta[1] if meta else None, אני רוצה להוריד את השורה הכפולה בסטטיסטיקה
        "word_count": word_count,
        "char_count": char_count,
        "sentence_count": sentence_count,
        "avg_words_per_sentence": round(word_count / sentence_count, 2) if sentence_count else 0,
    }


# ======================================================================
# 4. מספר מילים/תווים בעמוד בודד (בתוך תעודה)
# ======================================================================

def get_page_statistics(cursor, certificate_id: int, page_num: int = 1) -> Dict[str, Any]:
    """
    בתעודות לידה כל תעודה היא עמוד אחד (PAGE_NUM=1 קבוע), אבל השירות
    כללי - אם בעתיד ייטענו מסמכים מרובי-עמודים, הוא כבר תומך בכך.
    """
    cursor.execute("""
        SELECT COUNT(*) AS WORD_COUNT, COALESCE(SUM(LENGTH(w.WORD_TEXT)), 0) AS CHAR_COUNT
        FROM WORD_OCCURRENCE wo
        JOIN WORDS w ON w.WORD_ID = wo.WORD_ID
        WHERE wo.CERTIFICATE_ID = :1 AND wo.PAGE_NUM = :2
    """, [certificate_id, page_num])
    word_count, char_count = cursor.fetchone()

    return {
        "certificate_id": certificate_id,
        "page_num": page_num,
        "word_count": word_count,
        "char_count": char_count,
    }


# ======================================================================
# 5. תמונת מצב גלובלית - כל בסיס הנתונים
# ======================================================================

def get_global_statistics(cursor) -> Dict[str, Any]:
    """סטטיסטיקה מצטברת על כל בסיס הנתונים - שימושי להצגה במצגת/הדגמה."""
    cursor.execute("SELECT COUNT(*) FROM BIRTH_CERTIFICATE")
    certificate_count = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM PARAGRAPH_T")
    paragraph_count = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM SENTENCE")
    sentence_count = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM WORDS")
    unique_word_count = cursor.fetchone()[0]

    cursor.execute("""
        SELECT COUNT(*) AS TOTAL_WORD_OCCURRENCES,
               COALESCE(SUM(LENGTH(w.WORD_TEXT)), 0) AS TOTAL_CHAR_COUNT
        FROM WORD_OCCURRENCE wo
        JOIN WORDS w ON w.WORD_ID = wo.WORD_ID
    """)
    total_occurrences, total_char_count = cursor.fetchone()

    return {
        "certificate_count": certificate_count,
        "paragraph_count": paragraph_count,
        "sentence_count": sentence_count,
        "unique_word_count": unique_word_count,
        "total_word_occurrences": total_occurrences,
        "total_char_count": total_char_count,
        "avg_words_per_certificate": (
            round(total_occurrences / certificate_count, 2) if certificate_count else 0
        ),
        "avg_sentences_per_certificate": (
            round(sentence_count / certificate_count, 2) if certificate_count else 0
        ),
    }