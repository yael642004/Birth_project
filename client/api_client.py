"""
client/api_client.py
======================
Thin HTTP wrapper around the backend server REST API.
All functions here execute requests.get/post to http://localhost:5000/api/...
and return standard Python dictionaries or lists.
"""

import requests

API_BASE_URL = "http://localhost:5000/api"
TIMEOUT = 15


class ApiError(Exception):
    """Raised when the server returns an error response, allowing the GUI to show a clear message."""


def _get(path, params=None):
    """Sends an HTTP GET request to the server and returns the JSON result."""
    # Execute the HTTP GET request with a predefined timeout
    resp = requests.get(f"{API_BASE_URL}{path}", params=params, timeout=TIMEOUT)
    data = resp.json()
    if not resp.ok or not data.get("success", True):
        raise ApiError(data.get("error") or f"Server error ({resp.status_code})")
    return data


def _post(path, json=None, files=None):
    """Sends an HTTP POST request to the server with data or files."""
    # Execute the HTTP POST request with payload or multipart files
    resp = requests.post(f"{API_BASE_URL}{path}", json=json, files=files, timeout=TIMEOUT)
    data = resp.json()
    if not resp.ok or not data.get("success", True):
        raise ApiError(data.get("error") or f"Server error ({resp.status_code})")
    return data


def _delete(path):
    """Sends an HTTP DELETE request to the server to remove a resource."""
    # Execute the HTTP DELETE request for the specified resource path
    resp = requests.delete(f"{API_BASE_URL}{path}", timeout=TIMEOUT)
    data = resp.json()
    if not resp.ok or not data.get("success", True):
        raise ApiError(data.get("error") or f"Server error ({resp.status_code})")
    return data


# --- Certificates ---

def load_file(path: str) -> dict:
    """Uploads a local text file to the server for parsing and database ingestion."""
    with open(path, "rb") as f:
        data = _post("/certificates/load", files={"files": (path.split("/")[-1].split("\\")[-1], f, "text/plain")})
    return data["results"][0]


def search_certificates(hospital_name=None, city=None, date_from=None, date_to=None, word=None):
    """Searches certificates based on metadata filters and text query parameters."""
    params = {
        "hospital": hospital_name, "city": city,
        "date_from": date_from, "date_to": date_to, "word": word,
    }
    return _get("/certificates/search", {k: v for k, v in params.items() if v})["results"]


def get_certificate_statistics(certificate_id: int) -> dict:
    """Retrieves statistical metrics for a specific certificate identifier."""
    return _get(f"/certificates/{certificate_id}/stats")["data"]


def get_reconstructed_certificate(certificate_id: int) -> str:
    """Fetches the full reconstructed text of a certificate from database records."""
    return _get(f"/certificates/{certificate_id}/reconstruct")["data"]["text"]


# --- Words / Context / Index / Position ---

def list_all_words(certificate_ids=None):
    """Retrieves all indexed words, optionally filtered by a list of certificate IDs."""
    params = {}
    if certificate_ids:
        params["certificate_id"] = ",".join(str(x) for x in certificate_ids)
    return _get("/words", params)["data"]


def get_word_context(word: str, context_lines: int = 1):
    """Fetches text context occurrences surrounding a specified search word."""
    return _get("/words/context", {"word": word, "context_lines": context_lines})["data"]


def get_word_index(word: str, certificate_id=None):
    """Retrieves index occurrence positions for a given word across documents."""
    params = {"word": word}
    if certificate_id is not None:
        params["certificate_id"] = certificate_id
    return _get("/words/index", params)["data"]


def find_word_by_position(certificate_id, line_num=None, sentence_num=None, paragraph_num=None, word_position=None):
    """Locates and retrieves words matching specific structural document coordinates."""
    params = {
        "certificate_id": certificate_id, "line_num": line_num,
        "sentence_num": sentence_num, "paragraph_num": paragraph_num, "word_position": word_position,
    }
    return _get("/words/locate", {k: v for k, v in params.items() if v is not None})["data"]


def get_word_frequency(top_n: int = 20, certificate_id=None):
    """Retrieves the top N most frequent words overall or within a specific certificate."""
    params = {"top_n": top_n}
    if certificate_id is not None:
        params["certificate_id"] = certificate_id
    return _get("/words/frequency", params)["data"]


# --- Word Groups ---

def create_word_group(group_name: str, description=None) -> int:
    """Creates a new custom word group and returns its unique identifier."""
    return _post("/groups", json={"group_name": group_name, "description": description})["group_id"]


def list_word_groups():
    """Retrieves a list of all defined custom word groups."""
    return _get("/groups")["data"]


def add_word_to_group(group_id: int, word_text: str) -> bool:
    """Adds a specific word term to an existing custom word group."""
    _post(f"/groups/{group_id}/words", json={"word_text": word_text})
    return True


def remove_word_from_group(group_id: int, word_text: str) -> bool:
    """Removes a word term from a designated custom word group."""
    _post(f"/groups/{group_id}/words/remove", json={"word_text": word_text})
    return True


def list_words_in_group(group_id: int):
    """Retrieves all word members belonging to a specific group ID."""
    return _get(f"/groups/{group_id}/words")["data"]


def get_group_index(group_id: int, certificate_id=None):
    """Retrieves occurrence indexes for all word members within a custom group."""
    params = {"certificate_id": certificate_id} if certificate_id is not None else None
    return _get(f"/groups/{group_id}/index", params)["data"]


# --- Linguistic Phrases ---

def create_phrase(phrase_text: str) -> dict:
    """Creates a linguistic phrase definition, triggers text matching, and returns occurrence stats."""
    data = _post("/phrases", json={"phrase_text": phrase_text})
    return {"phrase_id": data["phrase_id"], "matches_found": data["matches_found"]}


def search_text_for_phrase(phrase_text: str):
    """Searches text documents for matches of a specified custom phrase."""
    return _get("/phrases/search", {"text": phrase_text})["data"]


def get_phrase_occurrences(phrase_id: int):
    """Retrieves saved occurrence records for a specific phrase ID."""
    return _get(f"/phrases/{phrase_id}/occurrences")["data"]


def list_phrases():
    """Retrieves a list of all defined linguistic phrases."""
    return _get("/phrases")["data"]


def delete_phrase(phrase_id: int) -> bool:
    """Deletes a linguistic phrase definition and its associated match records."""
    _delete(f"/phrases/{phrase_id}")
    return True


# --- Granular & Global Statistics ---

def get_word_char_count(word: str) -> dict:
    """Retrieves character count metrics for a given word term."""
    return _get("/stats/word-chars", {"word": word})["data"]


def get_sentence_statistics(sentence_id: int) -> dict:
    """Retrieves structural and word count metrics for a specific sentence ID."""
    return _get(f"/stats/sentence/{sentence_id}")["data"]


def get_paragraph_statistics(paragraph_id: int) -> dict:
    """Retrieves analytical metrics for a specific paragraph ID."""
    return _get(f"/stats/paragraph/{paragraph_id}")["data"]


def get_page_statistics(certificate_id: int, page_num: int = 1) -> dict:
    """Retrieves structural metrics for a specific page within a certificate."""
    return _get("/stats/page", {"certificate_id": certificate_id, "page_num": page_num})["data"]


def get_global_statistics() -> dict:
    """Retrieves high-level overview statistics spanning the entire database."""
    return _get("/stats/global")["data"]


def get_tuning_scenarios() -> dict:
    """Retrieves available query performance tuning benchmark scenarios."""
    return _get("/stats/tuning/scenarios")["data"]


def get_tuning_scenario(scenario: str) -> dict:
    """Executes and retrieves performance benchmarking metrics for a specific tuning scenario."""
    return _get(f"/stats/tuning/{scenario}")["data"]


def run_tuning_full_demo() -> dict:
    """Runs a complete database tuning and index performance demonstration workflow."""
    return _post("/stats/tuning/full-demo")["data"]


def create_normalized_index() -> bool:
    """Creates a database index on normalized word columns to accelerate searches."""
    _post("/stats/tuning/create-index")
    return True