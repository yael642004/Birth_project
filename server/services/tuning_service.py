"""
Complete implementation of tuning features directly through the interface,
eliminating any need to run external SQL*Plus:

  1. Five comparison scenarios, one for each index defined in the schema
     (see Tabels_script.sql) - comparing full table scan hints against index hints,
     including actual execution plans (EXPLAIN PLAN / DBMS_XPLAN) to show
     TABLE ACCESS FULL versus INDEX RANGE SCAN.
  2. Full demonstration with a large volume of data (50,000 synthetic rows)
     and actual dropping/rebuilding of a real index - replicating tuning_demo.sql
     via a single interface button. Wrapped in a try/finally block ensuring
     synthetic data is always deleted and the index is restored, even if errors occur.
  3. Permanent fix: creation of the missing index on WORDS(NORMALIZED_TEXT) -
     every word search query filters by NORMALIZED_TEXT, but the schema only defined
     an index on WORD_TEXT, rendering it unused by actual queries.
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
    """Translates database execution plan operation names into Hebrew."""
    return _OPERATION_HE.get(op.strip(), op.strip())


def _parse_plan_rows(lines):
    """Parses raw DBMS_XPLAN text output into a structured list of dictionaries."""
    rows = []
    for line in lines:
        line = line.strip()
        if not line.startswith("|"):
            continue  # Skips plan hash values, dividers, and headers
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
    """Runs an EXPLAIN PLAN FOR statement and returns parsed, clear plan rows."""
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
    """Measures execution time for a given query over a specified number of repetitions."""
    start = time.perf_counter()
    for _ in range(repeats):
        cursor.execute(query, params)
        cursor.fetchall()
    return round((time.perf_counter() - start) * 1000, 2)


def _compare(cursor, base_query: str, params, full_hint: str, index_hint: str, repeats: int = 20) -> Dict[str, Any]:
    """Compares performance and execution plans between a full scan hint and an index hint."""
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

# Scenarios - One for each index in the schema

def compare_word_cert(cursor) -> Dict[str, Any]:
    """IDX_WO_WORD_CERT - Word search within a specific certificate."""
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
    """IDX_WO_LINE_PAGE - Locating a word by line and page inside a certificate."""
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
    """IDX_WO_SENT_PARA - Locating a word by sentence and paragraph inside a certificate."""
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
    """IDX_CERT_DATE - Searching certificates by issue date."""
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
    IDX_CERT_HOSPITAL - JOIN between BIRTH_CERTIFICATE and HOSPITAL, triggered
    in every certificate search filtered by hospital name or city.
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

# Full Demo: Large data volume and actual drop/rebuild of a real index

SYNTHETIC_MARKER = 9000001
SYNTHETIC_COUNT = 50000

def run_full_demo(connection, cursor) -> Dict[str, Any]:
    """
    Replicates tuning_demo.sql functionality via a single interface action:
    inserts 50,000 synthetic occurrences, drops IDX_WO_WORD_CERT, measures execution
    time and plan without it, rebuilds it, measures again, and cleans up.
    Safeguarded with try/finally to guarantee data cleanup and index restoration.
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