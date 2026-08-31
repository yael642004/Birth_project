"""
Equivalent to groupsController.js in their architecture: handles word group management, 
including group creation, listing, member word additions/removals, and index lookups. 
All functions return responses wrapped in jsonify for the Blueprint (routes/api.py).
"""

from flask import request, jsonify

from server.config.db import get_cursor
from server.services import group_phrase_service as gps


def create_group():
    """Creates a new word group with an optional description based on the provided JSON body."""
    # Parse the incoming JSON body securely with silent failure handling
    body = request.get_json(force=True, silent=True) or {}
    name = (body.get("group_name") or "").strip()
    if not name:
        return jsonify({"success": False, "error": "group_name is required"}), 400

    # Open a database connection and cursor to create the word group and commit changes
    with get_cursor() as (connection, cursor):
        group_id = gps.create_word_group(cursor, name, body.get("description"))
        connection.commit()
    return jsonify({"success": True, "group_id": group_id}), 201


def list_groups():
    """Retrieves a list of all configured word groups."""
    # Open a database cursor to fetch all word groups from the service layer
    with get_cursor() as (connection, cursor):
        rows = gps.list_word_groups(cursor)
    return jsonify({"success": True, "data": rows})


def add_word(group_id):
    """Adds a specific word to an existing word group."""
    # Parse the incoming JSON body to retrieve the word text to add
    body = request.get_json(force=True, silent=True) or {}
    word_text = (body.get("word_text") or "").strip()
    if not word_text:
        return jsonify({"success": False, "error": "word_text is required"}), 400

    # Open a database connection and cursor to add the word to the group and commit changes
    with get_cursor() as (connection, cursor):
        gps.add_word_to_group(cursor, group_id, word_text)
        connection.commit()
    return jsonify({"success": True})


def remove_word(group_id):
    """Removes a specific word from an existing word group."""
    # Parse the incoming JSON body to retrieve the word text to remove
    body = request.get_json(force=True, silent=True) or {}
    word_text = (body.get("word_text") or "").strip()
    if not word_text:
        return jsonify({"success": False, "error": "word_text is required"}), 400

    # Open a database connection and cursor to remove the word from the group and commit changes
    with get_cursor() as (connection, cursor):
        gps.remove_word_from_group(cursor, group_id, word_text)
        connection.commit()
    return jsonify({"success": True})


def list_words_in_group(group_id):
    """Retrieves all words belonging to a specific group ID."""
    # Open a database cursor to query the list of words contained within the group
    with get_cursor() as (connection, cursor):
        rows = gps.list_words_in_group(cursor, group_id)
    return jsonify({"success": True, "data": rows})


def group_index(group_id):
    """Retrieves the index positions of all words in a group, optionally filtered by certificate ID."""
    # Parse the optional certificate_id query parameter into an integer if provided
    certificate_id = request.args.get("certificate_id")
    certificate_id = int(certificate_id) if certificate_id else None
    
    # Open a database cursor to compute the group index positions
    with get_cursor() as (connection, cursor):
        rows = gps.get_group_index(cursor, group_id, certificate_id=certificate_id)
    return jsonify({"success": True, "data": rows})