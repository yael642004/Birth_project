"""
Word groups and linguistic phrases services - additional requirements from the specification
not yet implemented:

  ▪ "Allowing the user to define groups of words... and display their occurrences in the text"
  ▪ "Allowing the user to store linguistic phrases... a 'linguistic phrase' is basically
     an ordered sequence of words... to search if it exists in the text..."
  ▪ "For a defined word group - option to display an index only for words in that group"

Based on tables already existing in the schema: WORD_GROUP, GROUP_WORD,
PHRASE, PHRASE_WORD, PHRASE_OCCURRENCE - and uses the existing
WORD_OCCURRENCE (from the parser) to identify where group words/phrases actually appear,
without rescanning text.
"""

import oracledb
from typing import Optional, List, Dict, Any

# Reusing the helper that converts rows to dicts and formats dates (DD/MM/YYYY
# instead of Flask's ugly default for datetime), to avoid duplicating it here
from server.services.query_service import _rows_to_dicts

# Using the exact same tokenization that the parser uses, so that a multi-word
# phrase is broken down into the exact same tokens already in the WORDS table (preventing
# the accidental creation of a new "word" that doesn't match what was already loaded).
from server.services.Birth_parser import tokenize_words, normalize

# Shared helper: get-or-create for a single word (by free text, not just from parser)

def get_existing_word(cursor, word_text: str) -> int:
    """Ensures the word actually exists in the certificates repository. If not, raises an error that halts the operation."""
    normalized = normalize(word_text)
    cursor.execute("SELECT WORD_ID FROM WORDS WHERE NORMALIZED_TEXT = :1", [normalized])
    row = cursor.fetchone()
    if not row:
        raise ValueError(f"The word '{word_text}' does not exist in the repository. Only words appearing in birth certificates can be used.")
    return row[0]

# 1. Word Groups - CRUD

def create_word_group(cursor, group_name: str, description: Optional[str] = None) -> int:
    """
    Creates a new word group in the database and returns its assigned ID.
    Args: cursor: Database cursor object.
        group_name (str): The name of the word group.
        description (Optional[str]): An optional description of the group.
    Returns:  int: The unique identifier (GROUP_ID) of the newly created word group.
    """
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
    Adds a specified word to an existing word group. Validates that the word exists first.
    Args: cursor: Database cursor object.
        group_id (int): The ID of the target word group.
        word_text (str): The textual representation of the word to add.
    """
    # Here we require the word to exist. If not - the error from get_existing_word will be raised
    word_id = get_existing_word(cursor, word_text)
    
    cursor.execute(
        "SELECT 1 FROM GROUP_WORD WHERE GROUP_ID = :1 AND WORD_ID = :2",
        [group_id, word_id],
    )
    if cursor.fetchone():
        return  # Already exists in the group

    cursor.execute(
        "INSERT INTO GROUP_WORD (GROUP_ID, WORD_ID) VALUES (:1, :2)",
        [group_id, word_id],
    )

def remove_word_from_group(cursor, group_id: int, word_text: str) -> None:
    """
    Removes a word from a specific word group based on its normalized text.
    Args: cursor: Database cursor object.
        group_id (int): The ID of the word group.
        word_text (str): The word text to remove.
    """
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
    """
    Retrieves all word groups along with their associated word counts.
    Args:cursor: Database cursor object.
    Returns: List[Dict[str, Any]]: A list of dictionaries representing the word groups.
    """
    cursor.execute("""
        SELECT wg.GROUP_ID, wg.GROUP_NAME, wg.DESCRIPTION, COUNT(gw.WORD_ID) AS WORD_COUNT
        FROM WORD_GROUP wg
        LEFT JOIN GROUP_WORD gw ON gw.GROUP_ID = wg.GROUP_ID
        GROUP BY wg.GROUP_ID, wg.GROUP_NAME, wg.DESCRIPTION
        ORDER BY wg.GROUP_NAME
    """)
    return _rows_to_dicts(cursor)

def list_words_in_group(cursor, group_id: int) -> List[Dict[str, Any]]:
    """
    Retrieves all individual words belonging to a specified group ID.
    Args: cursor: Database cursor object.
        group_id (int): The ID of the word group.   
    Returns: List[Dict[str, Any]]: A list of dictionaries containing word details.
    """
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
    Generates an occurrence index for all words contained within a specified word group.
    Args: cursor: Database cursor object.
        group_id (int): The ID of the word group.
        certificate_id (Optional[int]): Optional filter to limit results to a specific certificate.   
    Returns: List[Dict[str, Any]]: A list of occurrence records matching the group words.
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

# 2. Linguistic Phrases - Definition

def create_phrase(cursor, phrase_text: str) -> int:
    """
    Creates a new linguistic phrase or returns the existing phrase ID if it already exists.
    Tokenizes the input text and maps each word to its database identifier. 
    Args: cursor: Database cursor object.
        phrase_text (str): The raw text of the phrase.     
    Returns: int: The unique identifier (PHRASE_ID) of the phrase.
    """
    cursor.execute("SELECT PHRASE_ID FROM PHRASE WHERE PHRASE_TEXT = :1", [phrase_text])
    row = cursor.fetchone()
    if row:
        return row[0]

    words = tokenize_words(phrase_text)
    if not words:
        raise ValueError(f"Could not tokenize phrase into words: {phrase_text!r}")

    # Ensure all words in the phrase exist in the database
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
    """
    Retrieves all defined linguistic phrases ordered by creation date.
    Args:cursor: Database cursor object.
    Returns:List[Dict[str, Any]]: A list of phrase records.
    """
    cursor.execute("""
        SELECT PHRASE_ID, PHRASE_TEXT, WORD_COUNT, CREATED_DATE
        FROM PHRASE
        ORDER BY CREATED_DATE DESC
    """)
    return _rows_to_dicts(cursor)

# 3. Linguistic Phrases - Occurrence Identification in Text

def find_phrase_occurrences(cursor, phrase_id: int, persist: bool = True) -> List[Dict[str, Any]]:
    """
    Searches for sequential occurrences of a multi-word phrase across text occurrences.
    Optionally persists discovered occurrences to the database table.
    Args: cursor: Database cursor object.
        phrase_id (int): The ID of the phrase to search for.
        persist (bool): Whether to save found occurrences to PHRASE_OCCURRENCE.
    Returns:List[Dict[str, Any]]: A list of found occurrence positions and metadata.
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
    # Complex matching logic: verifies that subsequent words follow sequentially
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
    """
    Retrieves all stored occurrences of a specific phrase from the database.
    
    Args: cursor: Database cursor object.
        phrase_id (int): The ID of the phrase.
    Returns: List[Dict[str, Any]]: A list of phrase occurrence records.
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
    Deletes a phrase and its associated occurrence records from the database.
    Args: cursor: Database cursor object.
        phrase_id (int): The ID of the phrase to delete.
    Returns: bool: True if deletion was successful, False otherwise.
    """
    cursor.execute("DELETE FROM PHRASE_OCCURRENCE WHERE PHRASE_ID = :1", [phrase_id])
    cursor.execute("DELETE FROM PHRASE WHERE PHRASE_ID = :1", [phrase_id])
    return cursor.rowcount > 0


def search_text_for_phrase(cursor, phrase_text: str) -> List[Dict[str, Any]]:
    """
    Searches for a phrase text in the database. If defined, finds and persists its occurrences.
    Raises an error if the phrase has not been defined yet.
    Args: cursor: Database cursor object.
        phrase_text (str): The text of the phrase to search for.
    Returns: List[Dict[str, Any]]: A list of occurrence dictionaries.
    """
    cursor.execute("SELECT PHRASE_ID FROM PHRASE WHERE PHRASE_TEXT = :1", [phrase_text])
    row = cursor.fetchone()
    if row:
        phrase_id = row[0]
        return find_phrase_occurrences(cursor, phrase_id, persist=True)
    else:
        # Here we throw the error that will pop up in a window for the user when the phrase is not defined
        raise ValueError("Not defined as a phrase, define the phrase and then search for its occurrences.")