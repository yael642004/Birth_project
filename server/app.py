"""
Server entry point - creates the Flask application, registers the API blueprint
under /api, and starts the background file watcher.

Execution (from the project root directory):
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
    """
    Factory function to initialize and configure the Flask application instance.
    Returns: Flask: The configured Flask application object.
    """
    app = Flask(__name__)
    # Enables CORS to allow clients (including the Tkinter GUI via requests) to call the API
    CORS(app)  

    # CRITICAL: By default, Flask sorts JSON keys alphabetically (app.json.sort_keys = True),
    # which silently breaks any deliberate column ordering chosen in SELECT statements 
    # (see query_service.py/group_phrase_service.py where IDs and positions are placed first intentionally).
    # Without this line, the GUI would always display columns in alphabetical order by their English field names,
    # regardless of the actual SELECT order.
    app.json.sort_keys = False

    app.register_blueprint(api_bp, url_prefix="/api")

    @app.errorhandler(Exception)
    def handle_unexpected_error(error):
        """
        Global error handler for any unexpected exceptions not explicitly caught by controllers
        (such as invalid input causing ValueError, Oracle connection issues, etc.).
        Without this, Flask returns an HTML error page (not JSON) with a 500 status code,
        causing the client (api_client.py) to fail parsing and report a generic "communication error".
        With this handler, the client always receives a valid JSON with success=False and a readable message.
        """
        return jsonify({"success": False, "error": str(error)}), 500

    return app


app = create_app()


if __name__ == "__main__":
    start_watcher()
    port = int(os.environ.get("PORT", 5000))
    print(f"👉 Routes active at: http://localhost:{port}/api")
    app.run(host="0.0.0.0", port=port, debug=True, use_reloader=False)