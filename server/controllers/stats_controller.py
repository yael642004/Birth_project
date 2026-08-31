"""
Equivalent to their statistical section (announcementController.getWords, etc.), 
but across granular levels: word, sentence, paragraph, page, and a global status overview[cite: 1].
"""

from flask import request, jsonify

from server.config.db import get_cursor
from server.services import stats_service as ss
from server.services import tuning_service as ts


def word_chars():
    """"Retrieves character-level metrics and statistics for a specific word."""
    # Validate that the required word query parameter is provided and stripped of whitespace
    word = request.args.get("word", "").strip()
    if not word:
        return jsonify({"success": False, "error": "word parameter is required"}), 400
    # Open a database cursor to fetch character statistics from the statistics service
    with get_cursor() as (connection, cursor):
        data = ss.get_word_char_count(cursor, word)
    return jsonify({"success": True, "data": data})


def sentence_stats(sentence_id):
    """Retrieves detailed statistical metrics for a specific sentence by its ID."""
    # Open a database cursor to query sentence statistics from the statistics service
    with get_cursor() as (connection, cursor):
        data = ss.get_sentence_statistics(cursor, sentence_id)
    return jsonify({"success": True, "data": data})


def paragraph_stats(paragraph_id):
    """Retrieves detailed statistical metrics for a specific paragraph by its ID."""
    # Open a database cursor to query paragraph statistics from the statistics service
    with get_cursor() as (connection, cursor):
        data = ss.get_paragraph_statistics(cursor, paragraph_id)
    return jsonify({"success": True, "data": data})


def page_stats():
    """Retrieves statistical metrics for a specific page within a certificate."""
    # Validate that the mandatory certificate_id query parameter is present
    certificate_id = request.args.get("certificate_id")
    if not certificate_id:
        return jsonify({"success": False, "error": "certificate_id is required"}), 400
    # Parse the page number, defaulting to page 1 if not specified
    page_num = int(request.args.get("page_num", 1))
    # Open a database cursor to fetch page statistics for the given certificate and page number
    with get_cursor() as (connection, cursor):
        data = ss.get_page_statistics(cursor, int(certificate_id), page_num=page_num)
    return jsonify({"success": True, "data": data})


def global_stats():
    """Retrieves high-level global statistics across all loaded certificates."""
    # Open a database cursor to fetch global analytical metrics from the statistics service
    with get_cursor() as (connection, cursor):
        data = ss.get_global_statistics(cursor)
    return jsonify({"success": True, "data": data})


def tuning_scenarios():
    """ List of available scenarios (one per index in the schema) — enabling the client 
    interface to construct selection menus without duplicating labels on the frontend[cite: 1]. """
    labels = {
        "word_cert": "Word search within certificate (IDX_WO_WORD_CERT)",
        "line_page": "Location-based lookup - line/page (IDX_WO_LINE_PAGE)",
        "sent_para": "Location-based lookup - sentence/paragraph (IDX_WO_SENT_PARA)",
        "cert_date": "Certificate search by date (IDX_CERT_DATE)",
        "hospital_join": "Certificate search by hospital (IDX_CERT_HOSPITAL)",
    }
    return jsonify({"success": True, "data": labels})


def tuning_scenario(scenario):
    """Executes a specific database tuning or diagnostic scenario based on the provided scenario name key."""
    # Look up the target tuning scenario function from the scenario mapping registry
    fn = ts.SCENARIOS.get(scenario)
    if not fn:
        return jsonify({"success": False, "error": f"Unknown scenario: {scenario}"}), 400
    # Open a database cursor and execute the scenario function safely
    with get_cursor() as (connection, cursor):
        try:
            data = fn(cursor)
        except ValueError as e:
            # Catch expected value errors during scenario execution and return a client-friendly 400 response
            return jsonify({"success": False, "error": str(e)}), 400
    return jsonify({"success": True, "data": data})


def tuning_full_demo():
    """Full demonstration with heavy data volume and actual index drop/rebuild 
    operations — see tuning_service.run_full_demo for safety details (try/finally)[cite: 1]."""
    with get_cursor() as (connection, cursor):
        try:
            data = ts.run_full_demo(connection, cursor)
        except ValueError as e:
            return jsonify({"success": False, "error": str(e)}), 400
    return jsonify({"success": True, "data": data})