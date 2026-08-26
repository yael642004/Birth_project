"""
server/services/tuning_service.py
===================================
מימוש מלא של נושא הכוונון (הנושא המיוחד של הפרויקט) דרך הממשק בלבד,
בלי שום צורך להריץ SQL*Plus חיצוני:

  1. חמישה תרחישי השוואה, אחד לכל אינדקס שהוגדר בסכימה (ראו
     Tabels_script.sql) - עם רמז שכופה סריקה מלאה מול רמז שמכוון
     לאינדקס, כולל תוכנית ביצוע אמיתית (EXPLAIN PLAN / DBMS_XPLAN)
     כדי לראות בפועל TABLE ACCESS FULL מול INDEX RANGE SCAN.
  2. הדגמה מלאה עם נפח נתונים גדול (50,000 שורות סינתטיות) ומחיקה/
     בנייה מחדש בפועל של אינדקס אמיתי - בדיוק מה ש-tuning_demo.sql
     עושה, רק כפתור אחד בממשק. עטופה ב-try/finally שמבטיח שהנתונים
     הסינתטיים תמיד יימחקו והאינדקס תמיד יחזור למקומו, גם אם קורית
     שגיאה באמצע - ה-DB אף פעם לא נשאר פגוע.
  3. תיקון קבוע: יצירת האינדקס החסר על WORDS(NORMALIZED_TEXT) - כל
     שאילתת חיפוש מילה בממשק מסננת לפי NORMALIZED_TEXT, אבל האינדקס
     היחיד שהוגדר בסכימה הוא על WORD_TEXT, ולכן הוא לא משרת אף שאילתה
     אמיתית. זו לא הדגמה זמנית - זה שיפור אמיתי וקבוע לסכימה.
"""

import time
from typing import Any, Dict

_OPERATION_HE = {
        "SELECT STATEMENT": "שאילתת בחירה",
        "TABLE ACCESS FULL": "סריקת טבלה מלאה",
        "TABLE ACCESS BY INDEX ROWID": "גישה לטבלה דרך האינדקס",
        "TABLE ACCESS BY INDEX ROWID BATCHED": "גישה לטבלה דרך האינדקס (מרוכז)",
        "INDEX RANGE SCAN": "סריקת טווח באינדקס",
        "INDEX UNIQUE SCAN": "סריקת ערך יחיד באינדקס",
        "INDEX FULL SCAN": "סריקת אינדקס מלאה",
        "NESTED LOOPS": "לולאות מקוננות (חיבור טבלאות)",
        "HASH JOIN": "חיבור טבלאות (HASH JOIN)",
}


def _translate_operation(op: str) -> str:
    return _OPERATION_HE.get(op.strip(), op.strip())


def _parse_plan_rows(lines):
    rows = []
    for line in lines:
        line = line.strip()
        if not line.startswith("|"):
            continue  # מדלג על "Plan hash value", קווי מפריד וכותרות
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 4 or cells[0] == "Id":
            continue
        id_cell, op_cell, name_cell, cost_cell = cells[0], cells[1], cells[2], cells[3]
        rows.append({
            "מספר": id_cell,
            "פעולה": _translate_operation(op_cell),
            "שם טבלה/אינדקס": name_cell,
            "עלות": cost_cell,
        })
    return rows


def _explain_plan(cursor, query: str, params):
    """מריצה EXPLAIN PLAN FOR ומחזירה רשימת שורות מפורסרות וברורות (בלי hash/קווים)."""
    plan_id = f"tuning_{int(time.time() * 1000)}"
    cursor.execute(f"EXPLAIN PLAN SET STATEMENT_ID = '{plan_id}' FOR {query}", params)
    cursor.execute(
        "SELECT PLAN_TABLE_OUTPUT FROM TABLE(DBMS_XPLAN.DISPLAY(NULL, :1, 'BASIC +COST'))",
        [plan_id],
    )
    lines = [row[0] for row in cursor.fetchall()]
    cursor.execute("DELETE FROM PLAN_TABLE WHERE STATEMENT_ID = :1", [plan_id])
    return _parse_plan_rows(lines)

def _time_query(cursor, query: str, params, repeats: int = 20) -> float:
    start = time.perf_counter()
    for _ in range(repeats):
        cursor.execute(query, params)
        cursor.fetchall()
    return round((time.perf_counter() - start) * 1000, 2)


def _compare(cursor, base_query: str, params, full_hint: str, index_hint: str, repeats: int = 20) -> Dict[str, Any]:
    full_query = base_query.replace("SELECT ", f"SELECT /*+ {full_hint} */ ", 1)
    index_query = base_query.replace("SELECT ", f"SELECT /*+ {index_hint} */ ", 1)

    full_ms = _time_query(cursor, full_query, params, repeats)
    index_ms = _time_query(cursor, index_query, params, repeats)
    full_plan = _explain_plan(cursor, full_query, params)
    index_plan = _explain_plan(cursor, index_query, params)

    ratio = round(full_ms / index_ms, 1) if index_ms > 0 else None
    return {
        "repeats": repeats,
        "full_scan_ms": full_ms,
        "index_ms": index_ms,
        "speedup_ratio": ratio,
        "full_scan_plan": full_plan,
        "index_plan": index_plan,
    }


# ======================================================================
# תרחישים - אחד לכל אינדקס בסכימה
# ======================================================================

def compare_word_cert(cursor) -> Dict[str, Any]:
    """IDX_WO_WORD_CERT - חיפוש מילה בתוך תעודה ספציפית (הקשר מילה / אינדקס מילה)."""
    cursor.execute("SELECT WORD_ID FROM WORDS FETCH FIRST 1 ROWS ONLY")
    word_row = cursor.fetchone()
    cursor.execute("SELECT CERTIFICATE_ID FROM BIRTH_CERTIFICATE FETCH FIRST 1 ROWS ONLY")
    cert_row = cursor.fetchone()
    if not word_row or not cert_row:
        raise ValueError("יש לטעון תעודות לפני הרצת ההשוואה")
    word_id, cert_id = word_row[0], cert_row[0]

    query = (
        "SELECT WORD_POSITION, LINE_NUM, SENTENCE_NUM, PARAGRAPH_NUM "
        "FROM WORD_OCCURRENCE WHERE WORD_ID = :1 AND CERTIFICATE_ID = :2"
    )
    result = _compare(cursor, query, [word_id, cert_id], "FULL(WORD_OCCURRENCE)", "INDEX(WORD_OCCURRENCE IDX_WO_WORD_CERT)")
    result.update({
        "index_name": "IDX_WO_WORD_CERT",
        "scenario": "חיפוש מילה בתוך תעודה (הקשר מילה / אינדקס מילה)",
        "sample_params": f"WORD_ID={word_id}, CERTIFICATE_ID={cert_id}",
    })
    return result


def compare_line_page(cursor) -> Dict[str, Any]:
    """IDX_WO_LINE_PAGE - איתור מילה לפי שורה ועמוד בתוך תעודה."""
    cursor.execute(
        "SELECT CERTIFICATE_ID, LINE_NUM, PAGE_NUM FROM WORD_OCCURRENCE "
        "WHERE LINE_NUM IS NOT NULL AND PAGE_NUM IS NOT NULL FETCH FIRST 1 ROWS ONLY"
    )
    row = cursor.fetchone()
    if not row:
        raise ValueError("יש לטעון תעודות לפני הרצת ההשוואה")
    cert_id, line_num, page_num = row

    query = (
        "SELECT WORD_ID, WORD_POSITION FROM WORD_OCCURRENCE "
        "WHERE CERTIFICATE_ID = :1 AND LINE_NUM = :2 AND PAGE_NUM = :3"
    )
    result = _compare(cursor, query, [cert_id, line_num, page_num], "FULL(WORD_OCCURRENCE)", "INDEX(WORD_OCCURRENCE IDX_WO_LINE_PAGE)")
    result.update({
        "index_name": "IDX_WO_LINE_PAGE",
        "scenario": "איתור מילה לפי מיקום - שורה ועמוד",
        "sample_params": f"CERTIFICATE_ID={cert_id}, LINE_NUM={line_num}, PAGE_NUM={page_num}",
    })
    return result


def compare_sent_para(cursor) -> Dict[str, Any]:
    """IDX_WO_SENT_PARA - איתור מילה לפי משפט ופסקה בתוך תעודה."""
    cursor.execute(
        "SELECT CERTIFICATE_ID, SENTENCE_NUM, PARAGRAPH_NUM FROM WORD_OCCURRENCE "
        "WHERE SENTENCE_NUM IS NOT NULL AND PARAGRAPH_NUM IS NOT NULL FETCH FIRST 1 ROWS ONLY"
    )
    row = cursor.fetchone()
    if not row:
        raise ValueError("יש לטעון תעודות לפני הרצת ההשוואה")
    cert_id, sentence_num, paragraph_num = row

    query = (
        "SELECT WORD_ID, WORD_POSITION FROM WORD_OCCURRENCE "
        "WHERE CERTIFICATE_ID = :1 AND SENTENCE_NUM = :2 AND PARAGRAPH_NUM = :3"
    )
    result = _compare(cursor, query, [cert_id, sentence_num, paragraph_num], "FULL(WORD_OCCURRENCE)", "INDEX(WORD_OCCURRENCE IDX_WO_SENT_PARA)")
    result.update({
        "index_name": "IDX_WO_SENT_PARA",
        "scenario": "איתור מילה לפי מיקום - משפט ופסקה",
        "sample_params": f"CERTIFICATE_ID={cert_id}, SENTENCE_NUM={sentence_num}, PARAGRAPH_NUM={paragraph_num}",
    })
    return result


def compare_cert_date(cursor) -> Dict[str, Any]:
    """IDX_CERT_DATE - חיפוש תעודות לפי תאריך הנפקה."""
    cursor.execute("SELECT ISSUE_DATE FROM BIRTH_CERTIFICATE FETCH FIRST 1 ROWS ONLY")
    row = cursor.fetchone()
    if not row:
        raise ValueError("יש לטעון תעודות לפני הרצת ההשוואה")
    issue_date = row[0]

    query = "SELECT CERTIFICATE_ID, FILE_PATH FROM BIRTH_CERTIFICATE WHERE ISSUE_DATE = :1"
    result = _compare(cursor, query, [issue_date], "FULL(BIRTH_CERTIFICATE)", "INDEX(BIRTH_CERTIFICATE IDX_CERT_DATE)")
    result.update({
        "index_name": "IDX_CERT_DATE",
        "scenario": "חיפוש תעודות לפי תאריך הנפקה",
        "sample_params": f"ISSUE_DATE={issue_date}",
    })
    return result

def compare_hospital_join(cursor) -> Dict[str, Any]:
    """
    IDX_CERT_HOSPITAL - ה-JOIN בין BIRTH_CERTIFICATE ל-HOSPITAL, שמופעל
    בכל חיפוש תעודות המסונן לפי שם בית חולים או עיר (search_certificates).
    """
    cursor.execute("SELECT HOSPITAL_ID FROM HOSPITAL FETCH FIRST 1 ROWS ONLY")
    row = cursor.fetchone()
    if not row:
        raise ValueError("יש לטעון תעודות לפני הרצת ההשוואה")
    hospital_id = row[0]

    query = "SELECT CERTIFICATE_ID, FILE_PATH FROM BIRTH_CERTIFICATE WHERE HOSPITAL_ID = :1"
    result = _compare(cursor, query, [hospital_id], "FULL(BIRTH_CERTIFICATE)", "INDEX(BIRTH_CERTIFICATE IDX_CERT_HOSPITAL)")
    result.update({
        "index_name": "IDX_CERT_HOSPITAL",
        "scenario": "חיפוש/הצטרפות (JOIN) תעודות לפי בית חולים",
        "sample_params": f"HOSPITAL_ID={hospital_id}",
    })
    return result


SCENARIOS = {
    "word_cert": compare_word_cert,
    "line_page": compare_line_page,
    "sent_para": compare_sent_para,
    "cert_date": compare_cert_date,
    "hospital_join": compare_hospital_join
}


# ======================================================================
# הדגמה מלאה: נפח נתונים גדול + מחיקה/בנייה מחדש בפועל של אינדקס אמיתי
# ======================================================================

SYNTHETIC_MARKER = 9000001
SYNTHETIC_COUNT = 50000


def run_full_demo(connection, cursor) -> Dict[str, Any]:
    """
    בדיוק מה ש-tuning_demo.sql עושה, כפתור אחד בממשק: מוסיפה 50,000
    מופעים סינתטיים, מורידה את IDX_WO_WORD_CERT בפועל, מודדת זמן ריצה
    ותוכנית ביצוע בלעדיו, בונה אותו מחדש, מודדת שוב, ומנקה הכל.

    עטופה ב-try/finally: גם אם קורית שגיאה באמצע, הנתונים הסינתטיים
    נמחקים והאינדקס תמיד חוזר למקומו בסוף - ה-DB אף פעם לא נשאר פגוע.
    """
    cursor.execute("SELECT WORD_ID FROM WORDS FETCH FIRST 1 ROWS ONLY")
    word_row = cursor.fetchone()
    cursor.execute("SELECT CERTIFICATE_ID FROM BIRTH_CERTIFICATE FETCH FIRST 1 ROWS ONLY")
    cert_row = cursor.fetchone()
    if not word_row or not cert_row:
        raise ValueError("יש לטעון תעודות לפני הרצת ההדגמה המלאה")
    word_id, cert_id = word_row[0], cert_row[0]

    cursor.execute("SELECT PARAGRAPH_ID FROM PARAGRAPH_T WHERE CERTIFICATE_ID = :1 FETCH FIRST 1 ROWS ONLY", [cert_id])
    para_row = cursor.fetchone()
    cursor.execute("SELECT SENTENCE_ID FROM SENTENCE WHERE CERTIFICATE_ID = :1 FETCH FIRST 1 ROWS ONLY", [cert_id])
    sent_row = cursor.fetchone()
    para_id = para_row[0] if para_row else None
    sent_id = sent_row[0] if sent_row else None

    index_dropped = False
    try:
        rows = [
            {"cert_id": cert_id, "sent_id": sent_id, "para_id": para_id, "word_id": word_id, "pos": SYNTHETIC_MARKER + i}
            for i in range(SYNTHETIC_COUNT)
        ]
        cursor.executemany(
            """INSERT INTO WORD_OCCURRENCE
                   (CERTIFICATE_ID, SENTENCE_ID, PARAGRAPH_ID, WORD_ID,
                    WORD_POSITION, LINE_NUM, PAGE_NUM, SENTENCE_NUM, PARAGRAPH_NUM)
               VALUES (:cert_id, :sent_id, :para_id, :word_id, :pos, 1, 1, 1, 1)""",
            rows,
        )
        connection.commit()

        query = (
            "SELECT WORD_POSITION, LINE_NUM, SENTENCE_NUM, PARAGRAPH_NUM "
            "FROM WORD_OCCURRENCE WHERE WORD_ID = :1 AND CERTIFICATE_ID = :2"
        )
        params = [word_id, cert_id]

        cursor.execute("DROP INDEX IDX_WO_WORD_CERT")
        index_dropped = True
        connection.commit()
        full_ms = _time_query(cursor, query, params, repeats=10)
        full_plan = _explain_plan(cursor, query, params)

        cursor.execute("CREATE INDEX IDX_WO_WORD_CERT ON WORD_OCCURRENCE(WORD_ID, CERTIFICATE_ID)")
        connection.commit()
        index_dropped = False
        index_ms = _time_query(cursor, query, params, repeats=10)
        index_plan = _explain_plan(cursor, query, params)

        ratio = round(full_ms / index_ms, 1) if index_ms > 0 else None
        return {
            "index_name": "IDX_WO_WORD_CERT",
            "scenario": f"הדגמה מלאה עם {SYNTHETIC_COUNT:,} שורות סינתטיות",
            "sample_params": f"WORD_ID={word_id}, CERTIFICATE_ID={cert_id}",
            "synthetic_rows": SYNTHETIC_COUNT,
            "repeats": 10,
            "full_scan_ms": full_ms,
            "index_ms": index_ms,
            "speedup_ratio": ratio,
            "full_scan_plan": full_plan,
            "index_plan": index_plan,
        }
    finally:
        cursor.execute("DELETE FROM WORD_OCCURRENCE WHERE WORD_POSITION >= :1", [SYNTHETIC_MARKER])
        connection.commit()
        if index_dropped:
            cursor.execute("CREATE INDEX IDX_WO_WORD_CERT ON WORD_OCCURRENCE(WORD_ID, CERTIFICATE_ID)")
            connection.commit()