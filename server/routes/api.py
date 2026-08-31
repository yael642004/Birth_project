"""
Equivalent to routes/api.js in Node.js: all URLs under /api are defined here 
and point to their corresponding controller functions. Note that the controllers 
themselves know nothing about Flask beyond request/jsonify — all actual business 
logic resides within the services (matching their architecture)[cite: 1].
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


# --- Server Health ---
@api_bp.get("/health")
def health():
    """Health check endpoint to verify server responsiveness[cite: 1]."""
    return jsonify({"success": True, "status": "ok"})


# --- Certificates ---
api_bp.add_url_rule("/certificates/load", view_func=certs.load_files, methods=["POST"])
api_bp.add_url_rule("/certificates/search", view_func=certs.search, methods=["GET"])
api_bp.add_url_rule("/certificates/<int:certificate_id>/stats", view_func=certs.get_statistics, methods=["GET"])
api_bp.add_url_rule("/certificates/<int:certificate_id>/reconstruct", view_func=certs.reconstruct, methods=["GET"])

# --- Words / Context / Index / Location ---
api_bp.add_url_rule("/words", view_func=words.list_words, methods=["GET"])
api_bp.add_url_rule("/words/context", view_func=words.get_context, methods=["GET"])
api_bp.add_url_rule("/words/index", view_func=words.get_index, methods=["GET"])
api_bp.add_url_rule("/words/locate", view_func=words.locate, methods=["GET"])
api_bp.add_url_rule("/words/frequency", view_func=words.frequency, methods=["GET"])

# --- Word Groups ---
api_bp.add_url_rule("/groups", view_func=groups.list_groups, methods=["GET"])
api_bp.add_url_rule("/groups", view_func=groups.create_group, methods=["POST"])
api_bp.add_url_rule("/groups/<int:group_id>/words", view_func=groups.list_words_in_group, methods=["GET"])
api_bp.add_url_rule("/groups/<int:group_id>/words", view_func=groups.add_word, methods=["POST"])
api_bp.add_url_rule("/groups/<int:group_id>/words/remove", view_func=groups.remove_word, methods=["POST"])
api_bp.add_url_rule("/groups/<int:group_id>/index", view_func=groups.group_index, methods=["GET"])

# --- Linguistic Phrases ---
api_bp.add_url_rule("/phrases", view_func=phrases.list_phrases, methods=["GET"])
api_bp.add_url_rule("/phrases", view_func=phrases.create_phrase, methods=["POST"])
api_bp.add_url_rule("/phrases/search", view_func=phrases.search_phrase, methods=["GET"])
api_bp.add_url_rule("/phrases/<int:phrase_id>/occurrences", view_func=phrases.get_occurrences, methods=["GET"])
api_bp.add_url_rule("/phrases/<int:phrase_id>", view_func=phrases.delete_phrase, methods=["DELETE"])

# --- Individual and Global Statistics ---
api_bp.add_url_rule("/stats/word-chars", view_func=stats.word_chars, methods=["GET"])
api_bp.add_url_rule("/stats/sentence/<int:sentence_id>", view_func=stats.sentence_stats, methods=["GET"])
api_bp.add_url_rule("/stats/paragraph/<int:paragraph_id>", view_func=stats.paragraph_stats, methods=["GET"])
api_bp.add_url_rule("/stats/page", view_func=stats.page_stats, methods=["GET"])
api_bp.add_url_rule("/stats/global", view_func=stats.global_stats, methods=["GET"])
api_bp.add_url_rule("/stats/tuning/scenarios", view_func=stats.tuning_scenarios, methods=["GET"])
api_bp.add_url_rule("/stats/tuning/full-demo", view_func=stats.tuning_full_demo, methods=["POST"])
api_bp.add_url_rule("/stats/tuning/<scenario>", view_func=stats.tuning_scenario, methods=["GET"])