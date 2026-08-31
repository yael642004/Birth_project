"""
Equivalent to announcementController.js and uploadController.js in their architecture: 
handles file uploads, certificate searches, single certificate statistics, and text reconstruction. 
All functions return responses wrapped in jsonify for the Blueprint (routes/api.py).
"""

import os
import shutil
from flask import request, jsonify

from server.config.db import get_cursor
from server.services import Birth_parser as bp
from server.services import query_service as qs

# Define absolute paths for handling incoming, processed, and error certificate files
INBOX_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "inbox")
PROCESSED_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "processed")
ERRORS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "errors")

# Ensure all required working directories exist upon module initialization
for _dir in (INBOX_DIR, PROCESSED_DIR, ERRORS_DIR):
    os.makedirs(_dir, exist_ok=True)


def load_files():
    """
    Receives one or multiple files (multipart/form-data, field 'files'), saves them 
    temporarily to the inbox, invokes bp.load_certificate_file on each, and relocates 
    them to processed/errors accordingly — identical to their synchronous watcher 
    (uploadService.processFile).
    """
    # Retrieve the list of uploaded files from the multipart form request
    files = request.files.getlist("files")
    if not files:
        return jsonify({"success": False, "error": "No files were sent"}), 400

    results = []
    # Open a database connection and cursor for batch file processing
    with get_cursor() as (connection, cursor):
        for f in files:
            # os.path.basename strips path components (like ../) from the client filename 
            # to prevent writing outside of INBOX_DIR
            filename = os.path.basename(f.filename or "")
            
            # Validate that the uploaded file has a .txt extension
            if not filename.lower().endswith(".txt"):
                results.append({"filename": filename, "status": "error", "message": "Only .txt files are supported"})
                continue

            # Save the file temporarily in the inbox directory
            temp_path = os.path.join(INBOX_DIR, filename)
            f.save(temp_path)

            # Parse and load the certificate file into the database
            result = bp.load_certificate_file(connection, cursor, temp_path)
            
            # Determine target directory based on parsing success or failure status
            target_dir = ERRORS_DIR if result["status"] == "error" else PROCESSED_DIR
            shutil.move(temp_path, os.path.join(target_dir, filename))

            results.append({"filename": filename, **result})

    return jsonify({"success": True, "results": results})


def search():
    """Searches and filters certificates based on query parameters provided in the request URL."""
    # Open a database cursor to execute the search query service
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
    """Retrieves aggregated statistical data for a specific certificate. """
    # Open a database cursor to fetch certificate statistics
    with get_cursor() as (connection, cursor):
        stats = qs.get_certificate_statistics(cursor, certificate_id)
    return jsonify({"success": True, "data": stats})


def reconstruct(certificate_id):
    """
    Reconstructs the full text of the certificate strictly from the positions and data 
    already persisted in the database (WORD_OCCURRENCE/WORDS) — completely independent 
    of the original physical file, which no longer exists after import.
    """
    # Open a database cursor to reconstruct the text from the index tables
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