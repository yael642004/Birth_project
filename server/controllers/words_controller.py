"""
Words Controller Module
Equivalent to wordsController.js in their architecture: handles everything related to word 
display, context (KWIC), position index, and location-based lookup. All functions return 
responses wrapped in jsonify for the Blueprint (routes/api.py).
"""

from flask import request, jsonify

from server.config.db import get_cursor
from server.services import query_service as qs


def list_words():
    """Retrieves a list of all words, optionally filtered by a comma-separated list of certificate IDs."""
    # Extract and parse the raw certificate_id query parameter into a list of integers if present
    raw = request.args.get("certificate_id")
    certificate_ids = [int(x) for x in raw.split(",")] if raw else None
    
    # Open a database cursor to fetch all matching words from the query service
    with get_cursor() as (connection, cursor):
        rows = qs.list_all_words(cursor, certificate_ids=certificate_ids)
    return jsonify({"success": True, "count": len(rows), "data": rows})


def get_context():
    """Retrieves KWIC (Key Word In Context) details for a specific word."""
    # Validate that the required word query parameter is provided and stripped of whitespace
    word = request.args.get("word", "").strip()
    if not word:
        return jsonify({"success": False, "error": "word parameter is required"}), 400
        
    # Parse the context_lines parameter, defaulting to 1 if unspecified
    context_lines = int(request.args.get("context_lines", 1))
    
    # Open a database cursor to retrieve the word context
    with get_cursor() as (connection, cursor):
        rows = qs.get_word_context(cursor, word, context_lines=context_lines)
    return jsonify({"success": True, "count": len(rows), "data": rows})


def get_index():
    """Retrieves the position index for a specific word, optionally restricted to a certificate ID."""
    # Validate that the required word query parameter is provided
    word = request.args.get("word", "").strip()
    if not word:
        return jsonify({"success": False, "error": "word parameter is required"}), 400
        
    # Parse the optional certificate_id parameter into an integer
    certificate_id = request.args.get("certificate_id")
    certificate_id = int(certificate_id) if certificate_id else None
    
    # Open a database cursor to fetch the word index positions
    with get_cursor() as (connection, cursor):
        rows = qs.get_word_index(cursor, word, certificate_id=certificate_id)
    return jsonify({"success": True, "count": len(rows), "data": rows})


def locate():
    """Locates words based on structural coordinates within a certificate."""
    def parse_int(name):
        raw = request.args.get(name)
        return int(raw) if raw not in (None, "") else None

    # certificate_id is a mandatory parameter for location-based lookups
    certificate_id = parse_int("certificate_id")
    if certificate_id is None:
        return jsonify({"success": False, "error": "certificate_id is required"}), 400

    # Open a database cursor to query words by their exact structural position
    with get_cursor() as (connection, cursor):
        rows = qs.find_word_by_position(
            cursor,
            certificate_id=certificate_id,
            line_num=parse_int("line_num"),
            sentence_num=parse_int("sentence_num"),
            paragraph_num=parse_int("paragraph_num"),
            word_position=parse_int("word_position"),
        )
    return jsonify({"success": True, "count": len(rows), "data": rows})


def frequency():
    """Retrieves the most frequent words globally or scoped to a specific certificate."""
    # Parse top_n parameter, defaulting to top 20 words if not specified
    top_n = int(request.args.get("top_n", 20))
    
    # Parse optional certificate_id scoping parameter
    certificate_id = request.args.get("certificate_id")
    certificate_id = int(certificate_id) if certificate_id else None
    
    # Open a database cursor to compute word frequencies
    with get_cursor() as (connection, cursor):
        rows = qs.get_word_frequency(cursor, top_n=top_n, certificate_id=certificate_id)
    return jsonify({"success": True, "count": len(rows), "data": rows})