"""
server/routes/api.py
======================
מקביל ל-routes/api.js אצלם: כל ה-URL-ים תחת /api מוגדרים כאן ומצביעים
על פונקציית ה-controller המתאימה. שים לב שה-controllers עצמם לא
יודעים כלום על Flask מעבר ל-request/jsonify - כל הלוגיקה העסקית
בפועל יושבת ב-services (כמו אצלם).
"""

from flask import Blueprint, jsonify

from server.controllers import (
    certificates_controller as certs,
    words_controller as words,
    groups_controller as groups,
    phrases_controller as phrases,
    stats_controller as stats,
)

api_bp = Blueprint("api", __name__)


# --- בריאות השרת ---
@api_bp.get("/health")
def health():
    return jsonify({"success": True, "status": "ok"})


# --- תעודות ---
api_bp.add_url_rule("/certificates/load", view_func=certs.load_files, methods=["POST"])
api_bp.add_url_rule("/certificates/search", view_func=certs.search, methods=["GET"])
api_bp.add_url_rule("/certificates/<int:certificate_id>/stats", view_func=certs.get_statistics, methods=["GET"])
api_bp.add_url_rule("/certificates/<int:certificate_id>/reconstruct", view_func=certs.reconstruct, methods=["GET"])

# --- מילים / הקשר / אינדקס / מיקום ---
api_bp.add_url_rule("/words", view_func=words.list_words, methods=["GET"])
api_bp.add_url_rule("/words/context", view_func=words.get_context, methods=["GET"])
api_bp.add_url_rule("/words/index", view_func=words.get_index, methods=["GET"])
api_bp.add_url_rule("/words/locate", view_func=words.locate, methods=["GET"])
api_bp.add_url_rule("/words/frequency", view_func=words.frequency, methods=["GET"])

# --- קבוצות מילים ---
api_bp.add_url_rule("/groups", view_func=groups.list_groups, methods=["GET"])
api_bp.add_url_rule("/groups", view_func=groups.create_group, methods=["POST"])
api_bp.add_url_rule("/groups/<int:group_id>/words", view_func=groups.list_words_in_group, methods=["GET"])
api_bp.add_url_rule("/groups/<int:group_id>/words", view_func=groups.add_word, methods=["POST"])
api_bp.add_url_rule("/groups/<int:group_id>/words/remove", view_func=groups.remove_word, methods=["POST"])
api_bp.add_url_rule("/groups/<int:group_id>/index", view_func=groups.group_index, methods=["GET"])

# --- ביטויים לשוניים ---
api_bp.add_url_rule("/phrases", view_func=phrases.list_phrases, methods=["GET"])
api_bp.add_url_rule("/phrases", view_func=phrases.create_phrase, methods=["POST"])
api_bp.add_url_rule("/phrases/search", view_func=phrases.search_phrase, methods=["GET"])
api_bp.add_url_rule("/phrases/<int:phrase_id>/occurrences", view_func=phrases.get_occurrences, methods=["GET"])
api_bp.add_url_rule("/phrases/<int:phrase_id>", view_func=phrases.delete_phrase, methods=["DELETE"])

# --- סטטיסטיקות פרטניות וגלובליות ---
api_bp.add_url_rule("/stats/word-chars", view_func=stats.word_chars, methods=["GET"])
api_bp.add_url_rule("/stats/sentence/<int:sentence_id>", view_func=stats.sentence_stats, methods=["GET"])
api_bp.add_url_rule("/stats/paragraph/<int:paragraph_id>", view_func=stats.paragraph_stats, methods=["GET"])
api_bp.add_url_rule("/stats/page", view_func=stats.page_stats, methods=["GET"])
api_bp.add_url_rule("/stats/global", view_func=stats.global_stats, methods=["GET"])
api_bp.add_url_rule("/stats/tuning/scenarios", view_func=stats.tuning_scenarios, methods=["GET"])
api_bp.add_url_rule("/stats/tuning/full-demo", view_func=stats.tuning_full_demo, methods=["POST"])
api_bp.add_url_rule("/stats/tuning/<scenario>", view_func=stats.tuning_scenario, methods=["GET"])