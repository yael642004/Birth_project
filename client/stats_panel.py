"""
Statistics Panel Module

Displays certificate metrics, frequency charts, granular structural analytics
(words, sentences, paragraphs, pages), and high-level global system overview stats.
"""
import tkinter as tk
from tkinter import ttk
from client.constants import COLOR_BG
from client.widgets import card, labeled_entry, action_button, build_results_table, build_kv_table, fill_table, fill_kv_table, call_api
from client import api_client as api

class StatsPanel(tk.Frame):
    """System statistics and data metrics multi-tab panel."""
    def __init__(self, parent, app):
        super().__init__(parent, bg=COLOR_BG)
        self.app = app

        # Notebook tabs organizing certificate level, structural granularity, and global views
        inner = ttk.Notebook(self)
        inner.pack(fill="both", expand=True, padx=18, pady=18)
        inner.add(self._build_certificate_tab(inner), text="תעודה ושכיחות")
        inner.add(self._build_granular_tab(inner), text="מילה, משפט, פסקה, עמוד")
        inner.add(self._build_global_tab(inner), text="תמונת מצב כללית")

    def _build_certificate_tab(self, parent):
        tab = tk.Frame(parent, bg=COLOR_BG)
        self.cert_id_entry = labeled_entry(tab, "מספר תעודה")
        self.top_n_entry = labeled_entry(tab, "כמות מילים נפוצות להצגה")
        action_button(tab, "הצגה", self._show_certificate_stats).pack(pady=8)

        stats_card = card(tab)
        stats_card.pack(fill="x", padx=24, pady=(0, 12))
        stats_container, self.cert_stats_tree = build_kv_table(stats_card, height=4)
        stats_container.pack(fill="both")

        container, self.freq_tree = build_results_table(tab)
        container.pack(fill="both", expand=True, padx=24, pady=(0, 20))
        return tab

    def _show_certificate_stats(self):
        raw = self.cert_id_entry.get().strip()
        cert_id = int(raw) if raw else None
        if cert_id is not None:
            stats = call_api(api.get_certificate_statistics, cert_id)
            if stats is not None:
                fill_kv_table(self.cert_stats_tree, stats)
        else:
            fill_kv_table(self.cert_stats_tree, {})
        top_n = int(self.top_n_entry.get() or 10)
        rows = call_api(api.get_word_frequency, top_n=top_n, certificate_id=cert_id)
        if rows is not None:
            fill_table(self.freq_tree, rows)

    def _build_granular_tab(self, parent):
        tab = tk.Frame(parent, bg=COLOR_BG)

        self.stat_word_entry = labeled_entry(tab, "מילה")
        action_button(tab, "סטטיסטיקת מילה", self._word_chars).pack(pady=3)

        self.stat_sentence_entry = labeled_entry(tab, "מספר משפט")
        action_button(tab, "סטטיסטיקת משפט", self._sentence_stats).pack(pady=3)

        self.stat_paragraph_entry = labeled_entry(tab, "מספר פסקה")
        action_button(tab, "סטטיסטיקת פסקה", self._paragraph_stats).pack(pady=3)

        self.stat_page_cert_entry = labeled_entry(tab, "מספר תעודה, לבדיקת עמוד")
        action_button(tab, "סטטיסטיקת עמוד", self._page_stats).pack(pady=3)

        result_card = card(tab)
        result_card.pack(fill="both", expand=True, padx=24, pady=12)
        result_container, self.granular_tree = build_kv_table(result_card)
        result_container.pack(fill="both", expand=True)
        return tab

    def _word_chars(self):
        data = call_api(api.get_word_char_count, self.stat_word_entry.get())
        if data is not None:
            fill_kv_table(self.granular_tree, data)

    def _sentence_stats(self):
        data = call_api(api.get_sentence_statistics, int(self.stat_sentence_entry.get()))
        if data is not None:
            fill_kv_table(self.granular_tree, data)

    def _paragraph_stats(self):
        data = call_api(api.get_paragraph_statistics, int(self.stat_paragraph_entry.get()))
        if data is not None:
            fill_kv_table(self.granular_tree, data)

    def _page_stats(self):
        data = call_api(api.get_page_statistics, int(self.stat_page_cert_entry.get()))
        if data is not None:
            fill_kv_table(self.granular_tree, data)

    def _build_global_tab(self, parent):
        tab = tk.Frame(parent, bg=COLOR_BG)
        action_button(tab, "חישוב תמונת מצב כללית", self._show_global).pack(pady=14)
        result_card = card(tab)
        result_card.pack(fill="both", expand=True, padx=24, pady=(0, 20))
        result_container, self.global_tree = build_kv_table(result_card)
        result_container.pack(fill="both", expand=True)
        return tab

    def _show_global(self):
        data = call_api(api.get_global_statistics)
        if data is not None:
            fill_kv_table(self.global_tree, data)