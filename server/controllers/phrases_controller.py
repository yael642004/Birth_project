"""
server/controllers/phrases_controller.py
==========================================
מקביל ל-phrasesController.js אצלם: הגדרת ביטויים לשוניים וחיפוש/
הצגת המופעים שלהם.
"""

from flask import request, jsonify

from server.config.db import get_cursor
from server.services import group_phrase_service as gps


def create_phrase():
    """
    POST /api/phrases   body: {"phrase_text": "..."}
    מגדיר את הביטוי (get-or-create), ומיד גם מריץ איתור מופעים
    ושומר אותם - כדי שהלקוח יקבל תשובה אחת עם התוצאה המלאה, בדיוק
    כמו ה-endpoint המקביל אצלם.
    """
    body = request.get_json(force=True, silent=True) or {}
    text = (body.get("phrase_text") or "").strip()
    if not text:
        return jsonify({"success": False, "error": "חובה לספק phrase_text"}), 400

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
    """GET /api/phrases"""
    with get_cursor() as (connection, cursor):
        rows = gps.list_phrases(cursor)
    return jsonify({"success": True, "data": rows})


def search_phrase():
    """GET /api/phrases/search?text=..."""
    text = request.args.get("text", "").strip()
    if not text:
        return jsonify({"success": False, "error": "חובה לספק פרמטר text"}), 400
    with get_cursor() as (connection, cursor):
        occurrences = gps.search_text_for_phrase(cursor, text)
        connection.commit()
    return jsonify({"success": True, "count": len(occurrences), "data": occurrences})


def get_occurrences(phrase_id):
    """GET /api/phrases/<phrase_id>/occurrences"""
    with get_cursor() as (connection, cursor):
        rows = gps.get_phrase_occurrences(cursor, phrase_id)
    return jsonify({"success": True, "data": rows})


def delete_phrase(phrase_id):
    """DELETE /api/phrases/<phrase_id>"""
    with get_cursor() as (connection, cursor):
        deleted = gps.delete_phrase(cursor, phrase_id)
        connection.commit()
    if not deleted:
        return jsonify({"success": False, "error": "ביטוי לא נמצא"}), 404
    return jsonify({"success": True})