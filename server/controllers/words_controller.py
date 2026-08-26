"""
server/controllers/words_controller.py
========================================
מקביל ל-wordsController.js אצלם: כל מה שקשור להצגת מילים, הקשר
(KWIC), אינדקס מיקומים, ואיתור לפי מיקום.
"""

from flask import request, jsonify

from server.config.db import get_cursor
from server.services import query_service as qs


def list_words():
    """GET /api/words?certificate_id=1,2,3"""
    raw = request.args.get("certificate_id")
    certificate_ids = [int(x) for x in raw.split(",")] if raw else None
    with get_cursor() as (connection, cursor):
        rows = qs.list_all_words(cursor, certificate_ids=certificate_ids)
    return jsonify({"success": True, "count": len(rows), "data": rows})


def get_context():
    """GET /api/words/context?word=...&context_lines=1"""
    word = request.args.get("word", "").strip()
    if not word:
        return jsonify({"success": False, "error": "חובה לספק פרמטר word"}), 400
    context_lines = int(request.args.get("context_lines", 1))
    with get_cursor() as (connection, cursor):
        rows = qs.get_word_context(cursor, word, context_lines=context_lines)
    return jsonify({"success": True, "count": len(rows), "data": rows})


def get_index():
    """GET /api/words/index?word=...&certificate_id=..."""
    word = request.args.get("word", "").strip()
    if not word:
        return jsonify({"success": False, "error": "חובה לספק פרמטר word"}), 400
    certificate_id = request.args.get("certificate_id")
    certificate_id = int(certificate_id) if certificate_id else None
    with get_cursor() as (connection, cursor):
        rows = qs.get_word_index(cursor, word, certificate_id=certificate_id)
    return jsonify({"success": True, "count": len(rows), "data": rows})


def locate():
    """
    GET /api/words/locate?certificate_id=1&line_num=&sentence_num=&paragraph_num=&word_position=
    """
    def parse_int(name):
        raw = request.args.get(name)
        return int(raw) if raw not in (None, "") else None

    certificate_id = parse_int("certificate_id")
    if certificate_id is None:
        return jsonify({"success": False, "error": "חובה לספק certificate_id"}), 400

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
    """GET /api/words/frequency?top_n=10&certificate_id=..."""
    top_n = int(request.args.get("top_n", 20))
    certificate_id = request.args.get("certificate_id")
    certificate_id = int(certificate_id) if certificate_id else None
    with get_cursor() as (connection, cursor):
        rows = qs.get_word_frequency(cursor, top_n=top_n, certificate_id=certificate_id)
    return jsonify({"success": True, "count": len(rows), "data": rows})
