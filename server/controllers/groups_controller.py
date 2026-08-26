"""
server/controllers/groups_controller.py
=========================================
מקביל ל-groupsController.js אצלם: ניהול קבוצות מילים.
"""

from flask import request, jsonify

from server.config.db import get_cursor
from server.services import group_phrase_service as gps


def create_group():
    """POST /api/groups   body: {"group_name": "...", "description": "..."}"""
    body = request.get_json(force=True, silent=True) or {}
    name = (body.get("group_name") or "").strip()
    if not name:
        return jsonify({"success": False, "error": "חובה לספק group_name"}), 400

    with get_cursor() as (connection, cursor):
        group_id = gps.create_word_group(cursor, name, body.get("description"))
        connection.commit()
    return jsonify({"success": True, "group_id": group_id}), 201


def list_groups():
    """GET /api/groups"""
    with get_cursor() as (connection, cursor):
        rows = gps.list_word_groups(cursor)
    return jsonify({"success": True, "data": rows})


def add_word(group_id):
    """POST /api/groups/<group_id>/words   body: {"word_text": "..."}"""
    body = request.get_json(force=True, silent=True) or {}
    word_text = (body.get("word_text") or "").strip()
    if not word_text:
        return jsonify({"success": False, "error": "חובה לספק word_text"}), 400

    with get_cursor() as (connection, cursor):
        gps.add_word_to_group(cursor, group_id, word_text)
        connection.commit()
    return jsonify({"success": True})


def remove_word(group_id):
    """POST /api/groups/<group_id>/words/remove   body: {"word_text": "..."}"""
    body = request.get_json(force=True, silent=True) or {}
    word_text = (body.get("word_text") or "").strip()
    if not word_text:
        return jsonify({"success": False, "error": "חובה לספק word_text"}), 400

    with get_cursor() as (connection, cursor):
        gps.remove_word_from_group(cursor, group_id, word_text)
        connection.commit()
    return jsonify({"success": True})


def list_words_in_group(group_id):
    """GET /api/groups/<group_id>/words"""
    with get_cursor() as (connection, cursor):
        rows = gps.list_words_in_group(cursor, group_id)
    return jsonify({"success": True, "data": rows})


def group_index(group_id):
    """GET /api/groups/<group_id>/index?certificate_id=..."""
    certificate_id = request.args.get("certificate_id")
    certificate_id = int(certificate_id) if certificate_id else None
    with get_cursor() as (connection, cursor):
        rows = gps.get_group_index(cursor, group_id, certificate_id=certificate_id)
    return jsonify({"success": True, "data": rows})
