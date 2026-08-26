"""
server/controllers/stats_controller.py
========================================
מקביל לחלק הסטטיסטי אצלם (announcementController.getWords וכו'),
אבל ברמות הפרטניות: מילה, משפט, פסקה, עמוד, ותמונת מצב גלובלית.
"""

from flask import request, jsonify

from server.config.db import get_cursor
from server.services import stats_service as ss
from server.services import tuning_service as ts


def word_chars():
    """GET /api/stats/word-chars?word=..."""
    word = request.args.get("word", "").strip()
    if not word:
        return jsonify({"success": False, "error": "חובה לספק פרמטר word"}), 400
    with get_cursor() as (connection, cursor):
        data = ss.get_word_char_count(cursor, word)
    return jsonify({"success": True, "data": data})


def sentence_stats(sentence_id):
    """GET /api/stats/sentence/<sentence_id>"""
    with get_cursor() as (connection, cursor):
        data = ss.get_sentence_statistics(cursor, sentence_id)
    return jsonify({"success": True, "data": data})


def paragraph_stats(paragraph_id):
    """GET /api/stats/paragraph/<paragraph_id>"""
    with get_cursor() as (connection, cursor):
        data = ss.get_paragraph_statistics(cursor, paragraph_id)
    return jsonify({"success": True, "data": data})


def page_stats():
    """GET /api/stats/page?certificate_id=...&page_num=1"""
    certificate_id = request.args.get("certificate_id")
    if not certificate_id:
        return jsonify({"success": False, "error": "חובה לספק certificate_id"}), 400
    page_num = int(request.args.get("page_num", 1))
    with get_cursor() as (connection, cursor):
        data = ss.get_page_statistics(cursor, int(certificate_id), page_num=page_num)
    return jsonify({"success": True, "data": data})


def global_stats():
    """GET /api/stats/global"""
    with get_cursor() as (connection, cursor):
        data = ss.get_global_statistics(cursor)
    return jsonify({"success": True, "data": data})


def tuning_scenarios():
    """
    GET /api/stats/tuning/scenarios
    רשימת התרחישים הזמינים (אחד לכל אינדקס בסכימה) - כדי שהממשק יוכל
    לבנות את רשימת הבחירה בלי לשכפל את השמות/התוויות בצד הלקוח.
    """
    labels = {
        "word_cert": "חיפוש מילה בתוך תעודה (IDX_WO_WORD_CERT)",
        "line_page": "איתור לפי מיקום - שורה/עמוד (IDX_WO_LINE_PAGE)",
        "sent_para": "איתור לפי מיקום - משפט/פסקה (IDX_WO_SENT_PARA)",
        "cert_date": "חיפוש תעודות לפי תאריך (IDX_CERT_DATE)",
        "hospital_join": "חיפוש תעודות לפי בית חולים (IDX_CERT_HOSPITAL)",
    }
    return jsonify({"success": True, "data": labels})


def tuning_scenario(scenario):
    """GET /api/stats/tuning/<scenario> - מריצה את תרחיש ההשוואה שנבחר."""
    fn = ts.SCENARIOS.get(scenario)
    if not fn:
        return jsonify({"success": False, "error": f"תרחיש לא מוכר: {scenario}"}), 400
    with get_cursor() as (connection, cursor):
        try:
            data = fn(cursor)
        except ValueError as e:
            return jsonify({"success": False, "error": str(e)}), 400
    return jsonify({"success": True, "data": data})


def tuning_full_demo():
    """
    POST /api/stats/tuning/full-demo
    הדגמה מלאה עם נפח נתונים גדול ומחיקה/בנייה מחדש בפועל של אינדקס
    אמיתי - ראו tuning_service.run_full_demo לפרטי הבטיחות (try/finally).
    """
    with get_cursor() as (connection, cursor):
        try:
            data = ts.run_full_demo(connection, cursor)
        except ValueError as e:
            return jsonify({"success": False, "error": str(e)}), 400
    return jsonify({"success": True, "data": data})
