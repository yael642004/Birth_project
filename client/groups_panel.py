"""
Groups and Phrases Panel Module

Manages custom word groups, group memberships, and linguistic phrase definitions
along with occurrence tracking and search functionality.
"""
import tkinter as tk
from tkinter import ttk, messagebox
from client.constants import COLOR_BG
from client.widgets import labeled_entry, action_button, build_results_table, fill_table, call_api
from client import api_client as api

class GroupsPhrasesPanel(tk.Frame):
    """Word groups and linguistic phrases management panel."""
    def __init__(self, parent, app):
        super().__init__(parent, bg=COLOR_BG)
        self.app = app

        # Notebook structure dividing word groups management and phrase tracking
        inner = ttk.Notebook(self)
        inner.pack(fill="both", expand=True, padx=18, pady=18)
        inner.add(self._build_groups_tab(inner), text="קבוצות מילים")
        inner.add(self._build_phrases_tab(inner), text="ביטויים לשוניים")

    def _build_groups_tab(self, parent):
        tab = tk.Frame(parent, bg=COLOR_BG)

        self.group_name_entry = labeled_entry(tab, "שם קבוצה חדשה")
        self.group_desc_entry = labeled_entry(tab, "תיאור, לא חובה")
        action_button(tab, "יצירת קבוצה", self._create_group).pack(pady=6)

        self.group_id_entry = labeled_entry(tab, "מספר קבוצה")
        self.group_word_entry = labeled_entry(tab, "מילה")

        btn_row = tk.Frame(tab, bg=COLOR_BG)
        btn_row.pack(pady=8)
        action_button(btn_row, "הוספת מילה", self._add_word).pack(side="right", padx=4)
        action_button(btn_row, "הסרת מילה", self._remove_word).pack(side="right", padx=4)
        action_button(btn_row, "מילים בקבוצה", self._list_words_in_group).pack(side="right", padx=4)
        action_button(btn_row, "אינדקס לקבוצה", self._group_index).pack(side="right", padx=4)

        action_button(tab, "רענון רשימת קבוצות", self._list_groups).pack(pady=6)

        container, self.groups_tree = build_results_table(tab, height=9)
        container.pack(fill="both", expand=True, padx=24, pady=(0, 20))
        self._list_groups()
        return tab

    def _create_group(self):
        name = self.group_name_entry.get().strip()
        if not name:
            messagebox.showwarning("שדה חובה", "יש להזין שם קבוצה")
            return
        group_id = call_api(api.create_word_group, name, self.group_desc_entry.get() or None)
        if group_id is None:
            return
        messagebox.showinfo("הקבוצה נוצרה", f"מספר הקבוצה החדשה הוא {group_id}")
        self._list_groups()

    def _add_word(self):
        word = self.group_word_entry.get().strip()
        # Validate that single-word entries don't inadvertently contain multiple tokens
        if len(word.split()) > 1:
            messagebox.showwarning("שגיאת קלט", "לא ניתן להכניס לקבוצה ביטוי המורכב מיותר ממילה אחת (למשל: 'תל אביב')")
            return    
        if call_api(api.add_word_to_group, int(self.group_id_entry.get()), word):
            self._list_words_in_group()

    def _remove_word(self):
        if call_api(api.remove_word_from_group, int(self.group_id_entry.get()), self.group_word_entry.get()):
            self._list_words_in_group()

    def _list_groups(self):
        rows = call_api(api.list_word_groups)
        if rows is not None:
            fill_table(self.groups_tree, rows)

    def _list_words_in_group(self):
        rows = call_api(api.list_words_in_group, int(self.group_id_entry.get()))
        if rows is not None:
            fill_table(self.groups_tree, rows)

    def _group_index(self):
        rows = call_api(api.get_group_index, int(self.group_id_entry.get()))
        if rows is not None:
            fill_table(self.groups_tree, rows)

    def _build_phrases_tab(self, parent):
        tab = tk.Frame(parent, bg=COLOR_BG)

        self.phrase_text_entry = labeled_entry(tab, "טקסט הביטוי")
        btn_row = tk.Frame(tab, bg=COLOR_BG)
        btn_row.pack(pady=8)
        action_button(btn_row, "הגדרת ביטוי", self._create_phrase).pack(side="right", padx=4)
        action_button(btn_row, "חיפוש מופעים בטקסט", self._search_phrase).pack(side="right", padx=4)

        self.phrase_id_entry = labeled_entry(tab, "מספר ביטוי, להצגת מופעים שמורים או למחיקה")
        action_button(tab, "מופעים שמורים", self._show_saved_occurrences).pack(pady=4)
        action_button(tab, "מחיקת ביטוי", self._delete_phrase).pack(pady=4)
        action_button(tab, "רענון רשימת ביטויים", self._list_phrases).pack(pady=4)

        container, self.phrases_tree = build_results_table(tab, height=9)
        container.pack(fill="both", expand=True, padx=24, pady=(0, 20))
        self._list_phrases()
        return tab

    def _create_phrase(self):
        text = self.phrase_text_entry.get().strip()
        if not text:
            messagebox.showwarning("שדה חובה", "יש להזין טקסט ביטוי")
            return
        result = call_api(api.create_phrase, text)
        if result is None:
            return
        messagebox.showinfo("הביטוי הוגדר", f"מספר הביטוי הוא {result['phrase_id']}\nנמצאו {result['matches_found']} מופעים בטקסט")
        self._list_phrases()

    def _search_phrase(self):
        text = self.phrase_text_entry.get().strip()
        if not text:
            return
        occurrences = call_api(api.search_text_for_phrase, text)
        if occurrences is not None:
            fill_table(self.phrases_tree, occurrences)

    def _show_saved_occurrences(self):
        rows = call_api(api.get_phrase_occurrences, int(self.phrase_id_entry.get()))
        if rows is not None:
            fill_table(self.phrases_tree, rows)

    def _delete_phrase(self):
        raw = self.phrase_id_entry.get().strip()
        if not raw:
            messagebox.showwarning("שדה חובה", "יש להזין מספר ביטוי למחיקה")
            return
        phrase_id = int(raw)
        if not messagebox.askyesno("אישור מחיקה", f"למחוק את הביטוי מס' {phrase_id} וכל המופעים השמורים שלו? הפעולה אינה הפיכה."):
            return
        if call_api(api.delete_phrase, phrase_id):
            self.phrase_id_entry.delete(0, "end")
            self._list_phrases()

    def _list_phrases(self):
        rows = call_api(api.list_phrases)
        if rows is not None:
            fill_table(self.phrases_tree, rows)