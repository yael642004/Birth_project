"""
Concordance Panel Module

Houses sub-tabs for analyzing text concordance, listing words, inspecting
context lines, querying word indexes, and locating tokens by specific document positions.
"""
import tkinter as tk
from tkinter import ttk, messagebox
from client.constants import COLOR_BG, COLOR_CARD, COLOR_ACCENT_DARK, COLOR_MUTED, FONT_LABEL, heb
from client.widgets import section_title, card, labeled_entry, action_button, build_results_table, fill_table, call_api
from client import api_client as api

class ConcordancePanel(tk.Frame):
    """Concordance analysis multi-tab panel."""
    def __init__(self, parent, app):
        super().__init__(parent, bg=COLOR_BG)
        self.app = app

        inner = ttk.Notebook(self)
        inner.pack(fill="both", expand=True, padx=18, pady=18)

        # Create notebook structure with sub-tabs for various concordance views
        inner.add(self._build_words_tab(inner), text="כל המילים")
        inner.add(self._build_context_tab(inner), text="הקשר המילה")
        inner.add(self._build_index_tab(inner), text="אינדקס מילה")
        inner.add(self._build_position_tab(inner), text="איתור לפי מיקום")

    def _build_words_tab(self, parent):
        tab = tk.Frame(parent, bg=COLOR_BG)
        self.words_cert_entry = labeled_entry(tab, "מספר תעודה")
        action_button(tab, "הצגת מילים", self._list_words).pack(pady=8)
        container, self.words_tree = build_results_table(tab)
        container.pack(fill="both", expand=True, padx=24, pady=(0, 20))
        return tab

    def _list_words(self):
        raw = self.words_cert_entry.get().strip()
        cert_ids = [int(raw)] if raw else None
        rows = call_api(api.list_all_words, certificate_ids=cert_ids)
        if rows is not None:
            fill_table(self.words_tree, rows)

    def _build_context_tab(self, parent):
        tab = tk.Frame(parent, bg=COLOR_BG)
        self.context_word_entry = labeled_entry(tab, "מילה")
        self.context_word_entry.configure(justify="left")
        action_button(tab, "הצגת הקשר", self._show_context).pack(pady=8)
        text_card = card(tab)
        text_card.pack(fill="both", expand=True, padx=24, pady=(0, 20))
        self.context_text = tk.Text(text_card, font=FONT_LABEL, bg=COLOR_CARD, wrap="word", relief="flat", padx=12, pady=10)
        self.context_text.pack(fill="both", expand=True)
        return tab

    def _show_context(self):
        """Fetches and displays word context occurrences with clickable document links."""
        word = self.context_word_entry.get().strip()
        if not word:
            return
        contexts = call_api(api.get_word_context, word, context_lines=1)
        if contexts is None:
            return

        self.context_text.tag_configure("rtl", justify="right")
        self.context_text.tag_configure("link", foreground=COLOR_ACCENT_DARK, underline=True)
        self.context_text.delete("1.0", "end")

        if not contexts:
            self.context_text.insert("end", "אין מופעים למילה זו\n", "rtl")
            return

        # Format and insert each context occurrence block into the text widget
        for i, ctx in enumerate(contexts, start=1):
            header_str = f"מופע {i} מתוך {len(contexts)}   —   תעודה {ctx['certificate_id']}"
            self.context_text.insert("end", header_str + "\n", "rtl")

            file_str = f"קובץ: {heb(ctx['file_path'])}"
            self.context_text.insert("end", file_str + "\n", "rtl")

            actual_text = heb(ctx["actual_text"])
            self.context_text.insert("end", actual_text + "\n", "rtl")

            link_tag = f"doc_link_{i}"
            cert_id = ctx["certificate_id"]
            self.context_text.insert("end", "צפייה במסמך המלא\n\n", ("rtl", "link", link_tag))

            # Bind click and hover interactions to open the full reconstructed document window
            self.context_text.tag_bind(link_tag, "<Button-1>", lambda e, cid=cert_id: self._open_full_document(cid))
            self.context_text.tag_bind(link_tag, "<Enter>", lambda e: self.context_text.configure(cursor="hand2"))
            self.context_text.tag_bind(link_tag, "<Leave>", lambda e: self.context_text.configure(cursor=""))

    def _open_full_document(self, certificate_id):
        """Opens a popup window displaying the full reconstructed certificate text."""
        text = call_api(api.get_reconstructed_certificate, certificate_id)
        if text is None:
            return
        win = tk.Toplevel(self)
        win.title(f"תעודה מס' {certificate_id} - מסמך מלא")
        win.geometry("700x600")
        win.configure(bg=COLOR_BG)
        
        note = tk.Label(win, text="הצגת המסמך המלא מתוך נתוני המסד", bg=COLOR_BG, fg=COLOR_MUTED, font=FONT_LABEL, anchor="e")
        note.pack(fill="x", padx=12, pady=(12, 0))
        
        doc_card = card(win)
        doc_card.pack(fill="both", expand=True, padx=12, pady=12)
        doc_text = tk.Text(doc_card, font=FONT_LABEL, bg=COLOR_CARD, wrap="word", relief="flat", padx=12, pady=10)
        doc_text.tag_configure("rtl", justify="right")

        vsb = ttk.Scrollbar(doc_card, orient="vertical", command=doc_text.yview)
        doc_text.configure(yscrollcommand=vsb.set)
        doc_text.pack(side="right", fill="both", expand=True)
        vsb.pack(side="left", fill="y")

        # Insert lines with RTL explicit unicode markers for proper alignment
        for line in text.split('\n'):
            doc_text.insert("end", "\u200F" + heb(line) + "\n", "rtl")

        doc_text.configure(state="disabled")

    def _build_index_tab(self, parent):
        tab = tk.Frame(parent, bg=COLOR_BG)
        self.index_word_entry = labeled_entry(tab, "מילה (חובה)")
        self.index_cert_entry = labeled_entry(tab, "מספר תעודה")
        action_button(tab, "הצגת אינדקס", self._show_index).pack(pady=8)
        container, self.index_tree = build_results_table(tab)
        container.pack(fill="both", expand=True, padx=24, pady=(0, 20))
        return tab

    def _show_index(self):
        word = self.index_word_entry.get().strip()
        if not word:
            return
        raw = self.index_cert_entry.get().strip()
        cert_id = int(raw) if raw else None
        rows = call_api(api.get_word_index, word, certificate_id=cert_id)
        if rows is not None:
            fill_table(self.index_tree, rows)

    def _build_position_tab(self, parent):
        tab = tk.Frame(parent, bg=COLOR_BG)
        self.pos_cert_entry = labeled_entry(tab, "מספר תעודה (חובה)")
        self.pos_line_entry = labeled_entry(tab, "מספר שורה")
        self.pos_sentence_entry = labeled_entry(tab, "מספר משפט")
        self.pos_paragraph_entry = labeled_entry(tab, "מספר פסקה")
        self.pos_wordpos_entry = labeled_entry(tab, "מיקום כללי")
        action_button(tab, "איתור", self._find_by_position).pack(pady=8)
        container, self.position_tree = build_results_table(tab)
        container.pack(fill="both", expand=True, padx=24, pady=(0, 20))
        return tab

    def _find_by_position(self):
        def parse(entry):
            raw = entry.get().strip()
            return int(raw) if raw else None

        cert_id = parse(self.pos_cert_entry)
        if cert_id is None:
            messagebox.showwarning("שדה חובה", "יש להזין מספר תעודה")
            return
        rows = call_api(
            api.find_word_by_position,
            certificate_id=cert_id,
            line_num=parse(self.pos_line_entry), sentence_num=parse(self.pos_sentence_entry),
            paragraph_num=parse(self.pos_paragraph_entry), word_position=parse(self.pos_wordpos_entry),
        )
        if rows is not None:
            fill_table(self.position_tree, rows)