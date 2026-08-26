"""
server/controllers/certificates_controller.py
===============================================
מקביל ל-announcementController.js + uploadController.js אצלם: טעינת
קבצים, חיפוש תעודות, וסטטיסטיקת תעודה בודדת. כל הפונקציות מחזירות
dict/list פשוטים ל-Blueprint (routes/api.py) שעוטף אותם ב-jsonify.
"""

import os
import shutil
from flask import request, jsonify

from server.config.db import get_cursor
from server.services import Birth_parser as bp
from server.services import query_service as qs

INBOX_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "inbox")
PROCESSED_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "processed")
ERRORS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "errors")

for _dir in (INBOX_DIR, PROCESSED_DIR, ERRORS_DIR):
    os.makedirs(_dir, exist_ok=True)


def load_files():
    """
    POST /api/certificates/load
    מקבל קובץ אחד או כמה (multipart/form-data, שדה 'files'), שומר
    זמנית ב-inbox, מפעיל את bp.load_certificate_file על כל אחד,
    ומעביר לתיקיית processed/errors בהתאם - בדיוק כמו ה-Watcher
    הסינכרוני אצלם (uploadService.processFile).
    """
    files = request.files.getlist("files")
    if not files:
        return jsonify({"success": False, "error": "לא נשלח אף קובץ"}), 400

    results = []
    with get_cursor() as (connection, cursor):
        for f in files:
            # os.path.basename מסיר רכיבי נתיב (../ וכו') משם הקובץ שהגיע
            # מהלקוח, כדי שלא ניתן יהיה לכתוב מחוץ ל-INBOX_DIR
            filename = os.path.basename(f.filename or "")
            if not filename.lower().endswith(".txt"):
                results.append({"filename": filename, "status": "error", "message": "רק קבצי .txt נתמכים"})
                continue

            temp_path = os.path.join(INBOX_DIR, filename)
            f.save(temp_path)

            result = bp.load_certificate_file(connection, cursor, temp_path)
            target_dir = ERRORS_DIR if result["status"] == "error" else PROCESSED_DIR
            shutil.move(temp_path, os.path.join(target_dir, filename))

            results.append({"filename": filename, **result})

    return jsonify({"success": True, "results": results})


def search():
    """GET /api/certificates/search?hospital=&city=&date_from=&date_to=&word="""
    with get_cursor() as (connection, cursor):
        rows = qs.search_certificates(
            cursor,
            hospital_name=request.args.get("hospital") or None,
            city=request.args.get("city") or None,
            date_from=request.args.get("date_from") or None,
            date_to=request.args.get("date_to") or None,
            word=request.args.get("word") or None,
        )
    return jsonify({"success": True, "count": len(rows), "results": rows})


def get_statistics(certificate_id):
    """GET /api/certificates/<certificate_id>/stats"""
    with get_cursor() as (connection, cursor):
        stats = qs.get_certificate_statistics(cursor, certificate_id)
    return jsonify({"success": True, "data": stats})


def reconstruct(certificate_id):
    """
    GET /api/certificates/<certificate_id>/reconstruct
    משחזרת את הטקסט המלא של התעודה אך ורק מתוך המיקומים והנתונים
    שכבר שמורים במסד (WORD_OCCURRENCE/WORDS) - לא נוגעת ולא תלויה
    בקובץ הפיזי המקורי, שכבר לא קיים אחרי הטעינה.
    """
    with get_cursor() as (connection, cursor):
        reconstructed = qs.reconstruct_certificate_from_index(cursor, certificate_id)
    return jsonify({
        "success": True,
        "data": {
            "certificate_id": certificate_id,
            "text": reconstructed["text"],
            "lines": reconstructed["lines"],
        },
    })