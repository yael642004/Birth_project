"""
Search Panel Module

Provides query interfaces to search certificates by metadata filters
(hospital name, city, date range) or specific words within the text.
"""
import tkinter as tk
from client.constants import COLOR_BG
from client.widgets import section_title, labeled_entry, action_button, build_results_table, fill_table, call_api
from client import api_client as api

class SearchPanel(tk.Frame):
    """Certificate search interface panel."""
    def __init__(self, parent, app):
        super().__init__(parent, bg=COLOR_BG)
        self.app = app

        section_title(self, "חיפוש תעודות לפי נתונים או מילה")
        # Input fields for metadata search parameters and text tokens
        self.hospital_entry = labeled_entry(self, "שם בית חולים")
        self.city_entry = labeled_entry(self, "עיר")
        self.date_from_entry = labeled_entry(self, "מתאריך")
        self.date_to_entry = labeled_entry(self, "עד תאריך")
        self.word_entry = labeled_entry(self, "מילה בטקסט")

        btn_row = tk.Frame(self, bg=COLOR_BG)
        btn_row.pack(pady=10)
        action_button(btn_row, "חיפוש", self._search).pack()

        section_title(self, "תוצאות")
        container, self.tree = build_results_table(self)
        container.pack(fill="both", expand=True, padx=24, pady=(0, 20))

    def _search(self):
        """Performs the search query and populates the results table."""
        results = call_api(
            api.search_certificates,
            hospital_name=self.hospital_entry.get() or None,
            city=self.city_entry.get() or None,
            date_from=self.date_from_entry.get() or None,
            date_to=self.date_to_entry.get() or None,
            word=self.word_entry.get() or None,
        )
        if results is not None:
            fill_table(self.tree, results)