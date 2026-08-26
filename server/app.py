"""
server/app.py
==============
נקודת הכניסה של השרת - המקבילה שלנו ל-server.js אצלם: יוצר את
אפליקציית Flask, רושם את ה-Blueprint של ה-API תחת /api, ומפעיל את
ה-watcher ברקע.

הרצה (מתיקיית השורש של הפרויקט):
    python -m server.app
"""

import os
from flask import Flask, jsonify
from flask_cors import CORS
from dotenv import load_dotenv

from server.routes.api import api_bp
from server.watcher import start_watcher

load_dotenv()


def create_app():
    app = Flask(__name__)
    CORS(app)  # מאפשר לקליינטים (כולל ה-Tkinter דרך requests) לקרוא ל-API

    # קריטי: כברירת מחדל Flask ממיין מפתחות JSON בסדר אלפביתי
    # (app.json.sort_keys = True), מה שמבטל בשקט כל סדר עמודות
    # שנבחר בכוונה ב-SELECT (ראו query_service.py/group_phrase_service.py -
    # OCCURRENCE_ID/CERTIFICATE_ID/GROUP_ID/PHRASE_ID/WORD_POSITION
    # ראשונים בכוונה). בלי השורה הזו, ה-GUI תמיד יציג עמודות בסדר
    # א'-ב' של שם השדה באנגלית, בלי קשר לסדר ה-SELECT בפועל.
    app.json.sort_keys = False

    app.register_blueprint(api_bp, url_prefix="/api")

    @app.errorhandler(Exception)
    def handle_unexpected_error(error):
        """
        לכידה כללית לכל חריגה בלתי-צפויה שה-controllers לא תפסו
        במפורש (קלט לא תקין שגרם ל-ValueError, בעיית חיבור לאורקל
        וכו'). בלי זה, Flask מחזיר עמוד HTML של שגיאה (לא JSON) עם
        קוד 500 - וה-client (api_client.py) לא יודע לפרש את זה,
        ורואה רק "שגיאת תקשורת" כללית. עם ה-handler הזה, הלקוח
        תמיד מקבל JSON תקין עם success=False והודעה קריאה.
        """
        return jsonify({"success": False, "error": str(error)}), 500

    return app


app = create_app()


if __name__ == "__main__":
    start_watcher()
    port = int(os.environ.get("PORT", 5000))
    print(f"👉 Routes active at: http://localhost:{port}/api")
    app.run(host="0.0.0.0", port=port, debug=True, use_reloader=False)