"""
Query services layer for the birth certificate concordance project.

Implements the services required by the specification document:
  1. Certificate retrieval by structured data (hospital / city / date range) and by word.
  2. Display of all words in the text - globally, or filtered by specific certificate(s).
  3. Word context (KWIC - Key Word In Context) with navigation across occurrences.
  4. Full index for every word in two location types: (LINE_NUM + PAGE_NUM) and (SENTENCE_NUM + PARAGRAPH_NUM).
  5. Word lookup by position (e.g., "what is the word on line 5 in certificate X").
  6. Statistics - character/word counts for sentences/paragraphs/certificates, and word frequency lists.
"""

import os
import datetime
import oracledb
from typing import Optional, List, Dict, Any


def _rows_to_dicts(cursor) -> List[Dict[str, Any]]:
    """
    Converts query results into a list of dictionaries, reused across all services
    in this module instead of duplicating column mapping logic.

    Also formats any datetime or date values (such as ISSUE_DATE from oracledb)
    into 'DD/MM/YYYY' format for clean front-end display.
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
    Reconstructs the birth certificate text solely from the word index,
    accounting for paragraph and line breakdowns stored in the database.

    Returns a dict with 'text' (full string for view rendering) and 'lines'
    (a list of {"line_num", "text"} mappings) to allow precise UI highlighting.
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

    reconstructed_lines = []
    line_entries = []
    current_line_words = []

    current_para = rows[0][0]
    current_line = rows[0][1]

    def _flush_line():
        text = " ".join(current_line_words)
        reconstructed_lines.append(text)
        line_entries.append({"line_num": current_line, "text": text})

    for para, line, word in rows:
        if para != current_para:
            _flush_line()
            reconstructed_lines.append("")
            current_line_words = [word]
            current_para = para
            current_line = line
        elif line != current_line:
            _flush_line()
            current_line_words = [word]
            current_line = line
        else:
            current_line_words.append(word)

    if current_line_words:
        _flush_line()

    return {"text": "\n".join(reconstructed_lines), "lines": line_entries}


def search_certificates(
    cursor,
    hospital_name: Optional[str] = None,
    city: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    word: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Retrieves birth certificates matching any combination of hospital name, city, date range, and word content."""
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
        conditions.append("w.NORMALIZED_TEXT = :word")
        params["word"] = word.lower()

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


def list_all_words(cursor, certificate_ids: Optional[List[int]] = None) -> List[Dict[str, Any]]:
    """Returns a list of unique words with total occurrence counts, optionally filtered by specific certificate IDs."""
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


def get_word_context(cursor, word: str, base_dir: str = "", context_lines: int = 1) -> List[Dict[str, Any]]:
    """Retrieves KWIC (Key Word In Context) details by rebuilding sentence context from occurrence mappings."""
    cursor.execute("""
        SELECT wo.OCCURRENCE_ID, wo.CERTIFICATE_ID, wo.SENTENCE_NUM, wo.PARAGRAPH_NUM,
               wo.LINE_NUM, bc.FILE_PATH
        FROM WORD_OCCURRENCE wo
        JOIN WORDS w ON w.WORD_ID = wo.WORD_ID
        JOIN BIRTH_CERTIFICATE bc ON bc.CERTIFICATE_ID = wo.CERTIFICATE_ID
        WHERE w.NORMALIZED_TEXT = :word
        ORDER BY wo.CERTIFICATE_ID, wo.SENTENCE_NUM
    """, {"word": word.lower()})
    occurrences = cursor.fetchall()

    results = []
    for occ_id, cert_id, sent_num, para_num, line_num, file_path in occurrences:
        lo, hi = sent_num - context_lines, sent_num + context_lines
        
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


def get_word_index(cursor, word: str, certificate_id: Optional[int] = None) -> List[Dict[str, Any]]:
    """Returns dual-location mapping (physical line/page and structural sentence/paragraph) for a given word."""
    query = """
        SELECT wo.OCCURRENCE_ID, wo.CERTIFICATE_ID, bc.FILE_PATH, wo.WORD_POSITION,
               wo.LINE_NUM, wo.PAGE_NUM,
               wo.SENTENCE_NUM, wo.PARAGRAPH_NUM
        FROM WORD_OCCURRENCE wo
        JOIN WORDS w ON w.WORD_ID = wo.WORD_ID
        JOIN BIRTH_CERTIFICATE bc ON bc.CERTIFICATE_ID = wo.CERTIFICATE_ID
       WHERE w.NORMALIZED_TEXT = :word
    """
    params = {"word": word.lower()}
    if certificate_id is not None:
        query += " AND wo.CERTIFICATE_ID = :cert_id"
        params["cert_id"] = certificate_id
    query += " ORDER BY wo.CERTIFICATE_ID, wo.WORD_POSITION"

    cursor.execute(query, params)
    return _rows_to_dicts(cursor)


def find_word_by_position(
    cursor,
    certificate_id: int,
    line_num: Optional[int] = None,
    sentence_num: Optional[int] = None,
    paragraph_num: Optional[int] = None,
    word_position: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """Inverse of get_word_index: locates words situated at specific physical or structural positions."""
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


def get_certificate_statistics(cursor, certificate_id: int) -> Dict[str, Any]:
    """Calculates granular text metrics for an individual certificate."""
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
    """Generates top-N word frequency ranking across the entire database or a specific certificate."""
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