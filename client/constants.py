"""
Constants and Configuration Module

This module defines global styling constants, paths, UI colors, fonts,
and a comprehensive translation dictionary mapping API/database keys
to user-friendly Hebrew labels.
"""

import os

# Define the local assets directory and the hero background image path
ASSETS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
HERO_PHOTO_PATH = os.path.join(ASSETS_DIR, "hero_photo.png")

# UI Colors Palette
COLOR_BG = "#F7F4EF"
COLOR_SIDEBAR = "#4A3B32"
COLOR_SIDEBAR_ACTIVE = "#A08070"
COLOR_SIDEBAR_TEXT = "#EFEAE4"
COLOR_ACCENT = "#A08070"
COLOR_ACCENT_DARK = "#826355"
COLOR_TEXT = "#3D312A"
COLOR_MUTED = "#8A8478"
COLOR_CARD = "#FFFFFF"
COLOR_FIELD = "#EFEBE3"

# Typography Fonts
FONT_HEADER = ("Tahoma", 18, "bold")
FONT_SECTION = ("Tahoma", 14, "bold")
FONT_LABEL = ("Segoe UI", 10)
FONT_NAV = ("Tahoma", 12, "bold")
FONT_MONO = ("Consolas", 11)

# Translation dictionary from system identifiers to Hebrew labels
COLUMN_LABELS = {
    "CERTIFICATE_ID": "מספר תעודה",
    "FILE_PATH": "שם קובץ",
    "ISSUE_DATE": "תאריך הנפקה",
    "HOSPITAL_NAME": "בית חולים",
    "HOSPITAL_ID": "מספר בית חולים",
    "CITY": "עיר",
    "MOTHER_NAME": "שם היולדת",
    "WORD_ID": "מספר מילה",
    "WORD_TEXT": "מילה",
    "NORMALIZED_TEXT": "מילה מנורמלת",
    "OCCURRENCE_COUNT": "מספר מופעים",
    "OCCURRENCE_ID": "מספר מופע",
    "WORD_POSITION": "מיקום במסמך",
    "LINE_NUM": "שורה",
    "PAGE_NUM": "עמוד",
    "SENTENCE_NUM": "מספר משפט",
    "PARAGRAPH_NUM": "מספר פסקה",
    "GROUP_ID": "מספר קבוצה",
    "GROUP_NAME": "שם קבוצה",
    "DESCRIPTION": "תיאור",
    "WORD_COUNT": "מספר מילים",
    "PHRASE_ID": "מספר ביטוי",
    "PHRASE_TEXT": "טקסט הביטוי",
    "CREATED_DATE": "תאריך יצירה",
    "POCCURRENCE_ID": "מספר מופע",
    "START_POSITION": "מיקום התחלה",
    "SENTENCE_ID": "מספר משפט",
    "FREQUENCY": "שכיחות",
    "certificate_id": "מספר תעודה",
    "start_position": "מיקום התחלה",
    "line_num": "שורה",
    "sentence_id": "מספר משפט",
    "word_count": "מספר מילים",
    "char_count": "מספר תווים",
    "sentence_count": "מספר משפטים",
    "paragraph_count": "מספר פסקאות",
    "avg_words_per_sentence": "ממוצע מילים למשפט",
    "found": "נמצאה",
    "word": "מילה",
    "paragraph_id": "מספר פסקה",
    "paragraph_num": "מספר פסקה",
    "page_num": "מספר עמוד",
    "certificate_count": "מספר תעודות",
    "unique_word_count": "מילים ייחודיות",
    "total_word_occurrences": "סך מופעי מילים",
    "total_char_count": "סך תווים",
    "avg_words_per_certificate": "ממוצע מילים לתעודה",
    "avg_sentences_per_certificate": "ממוצע משפטים לתעודה",
    "result": "תוצאה",
    "repeats": "מספר הרצות",
    "full_scan_ms": "ללא אינדקס (אלפיות שנייה)",
    "index_ms": "עם אינדקס (אלפיות שנייה)",
    "speedup_ratio": "פי כמה האינדקס מהיר יותר",
    "scenario": "תרחיש",
    "index_name": "אינדקס נבדק",
    "sample_params": "פרמטרים לדוגמה",
    "synthetic_rows": "שורות סינתטיות שנוספו",
}


def hebrew_label(key: str) -> str:
    """Returns the Hebrew label for a given database/system key."""
    return COLUMN_LABELS.get(key, key)


def heb(value) -> str:
    """Safely converts a value to string for display, handling None cases."""
    if value is None:
        return ""
    return str(value)