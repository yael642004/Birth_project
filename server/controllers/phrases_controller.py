"""
Phrases Controller Module

Equivalent to phrasesController.js in their architecture: handles linguistic phrase 
definitions, search operations, and occurrence listings. All functions return 
responses wrapped in jsonify for the Blueprint (routes/api.py).
"""

from flask import request, jsonify

from server.config.db import get_cursor
from server.services import group_phrase_service as gps


def create_phrase():
    """
    Defines the phrase (get-or-create), immediately executes occurrence detection 
    and persists them — ensuring the client receives a single complete response, 
    matching the corresponding endpoint architecture.
    """
    # Parse the incoming JSON body securely with silent failure handling
    body = request.get_json(force=True, silent=True) or {}
    text = (body.get("phrase_text") or "").strip()
    if not text:
        return jsonify({"success": False, "error": "phrase_text is required"}), 400

    # Open a database connection and cursor to create the phrase and find/persist its occurrences
    with get_cursor() as (connection, cursor):
        phrase_id = gps.create_phrase(cursor, text)
        occurrences = gps.find_phrase_occurrences(cursor, phrase_id, persist=True)
        connection.commit()

    return jsonify({
        "success": True,
        "phrase_id": phrase_id,
        "matches_found": len(occurrences),
    }), 201


def list_phrases():
    """Retrieves a list of all defined linguistic phrases."""
    # Open a database cursor to list all phrases using the group phrase service
    with get_cursor() as (connection, cursor):
        rows = gps.list_phrases(cursor)
    return jsonify({"success": True, "data": rows})


def search_phrase():
    """Searches text for a specific phrase dynamically."""
    # Validate that the search text query parameter is provided and stripped
    text = request.args.get("text", "").strip()
    if not text:
        return jsonify({"success": False, "error": "text parameter is required"}), 400
        
    # Open a database connection and cursor to perform the phrase search and commit changes
    with get_cursor() as (connection, cursor):
        occurrences = gps.search_text_for_phrase(cursor, text)
        connection.commit()
    return jsonify({"success": True, "count": len(occurrences), "data": occurrences})


def get_occurrences(phrase_id):
    """Retrieves all recorded occurrences for a specific phrase ID."""
    # Open a database cursor to fetch phrase occurrences from the service layer
    with get_cursor() as (connection, cursor):
        rows = gps.get_phrase_occurrences(cursor, phrase_id)
    return jsonify({"success": True, "data": rows})


def delete_phrase(phrase_id):
    """Deletes a specific phrase definition and its associated records."""
    # Open a database connection and cursor to execute the phrase deletion
    with get_cursor() as (connection, cursor):
        deleted = gps.delete_phrase(cursor, phrase_id)
        connection.commit()
        
    # Return a 404 error response if the phrase ID did not exist
    if not deleted:
        return jsonify({"success": False, "error": "Phrase not found"}), 404
        
    return jsonify({"success": True})