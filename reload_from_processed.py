"""
One-time utility: moves all previously loaded .txt files back from 
server/data/processed to server/data/inbox, then immediately executes 
Birth_parser.main() to reprocess them — useful after a parser fix 
(such as fixing the date/time tokenizer) that requires reloading all existing certificates.

Execution (from the project root directory, after running reload_cleanup.sql):
    python reload_from_processed.py

Before execution: Ensure server/app.py (and its background watcher) is not running 
concurrently, to prevent two processes from trying to process the same files simultaneously.
"""

import os
import shutil
import sys

SERVER_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "server")
DATA_DIR = os.path.join(SERVER_DIR, "data")
INBOX_DIR = os.path.join(DATA_DIR, "inbox")
PROCESSED_DIR = os.path.join(DATA_DIR, "processed")


def move_processed_back_to_inbox() -> int:
    """ Relocates all text files from the processed directory back to the inbox directory[cite: 1].
    Returns: int: The total number of files moved back. """
    if not os.path.isdir(PROCESSED_DIR):
        print(f"Processed directory not found: {PROCESSED_DIR}")
        return 0

    os.makedirs(INBOX_DIR, exist_ok=True)
    txt_files = [f for f in os.listdir(PROCESSED_DIR) if f.lower().endswith(".txt")]

    for filename in txt_files:
        shutil.move(os.path.join(PROCESSED_DIR, filename), os.path.join(INBOX_DIR, filename))
        print(f" Moved back to inbox: {filename}")

    return len(txt_files)


if __name__ == "__main__":
    moved = move_processed_back_to_inbox()
    if moved == 0:
        print("No files found in processed directory for transfer - nothing to reprocess.")
        sys.exit(0)

    print(f"\nMoved {moved} files back to inbox. Starting reprocessing...\n")

    # Reusing the existing batch loading function — the exact same logic 
    # running from the watcher/CLI, avoiding code duplication for connection/processing.
    from server.services.Birth_parser import main as run_batch_load
    run_batch_load()