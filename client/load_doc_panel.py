"""
Document Loading Panel Module

Enables users to upload single text files or batch process directories of
birth certificates into the system database, displaying a real-time progress log.
"""
import os
import glob
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from client.constants import COLOR_BG, COLOR_CARD, COLOR_MUTED, FONT_LABEL, heb
from client.widgets import section_title, card, action_button, CellTooltip, call_api
from client import api_client as api

class LoadDocumentPanel(tk.Frame):
    """Panel for loading and importing text documents."""
    def __init__(self, parent, app):
        super().__init__(parent, bg=COLOR_BG)
        self.app = app

        section_title(self, "טעינת מסמכים")

        # Action buttons row for choosing single files or whole directories
        row = tk.Frame(self, bg=COLOR_BG)
        row.pack(fill="x", padx=24, pady=6)
        action_button(row, "בחירת תיקייה שלמה", self._load_folder).pack(side="right", padx=6)
        action_button(row, "בחירת קובץ בודד", self._load_single).pack(side="right", padx=6)

        section_title(self, "יומן טעינה")
        self.summary_label = tk.Label(self, text="", bg=COLOR_BG, fg=COLOR_MUTED, font=FONT_LABEL, anchor="e", justify="right")
        self.summary_label.pack(fill="x", padx=24, pady=(0, 6))

        # Setup audit log table card container and Treeview
        log_card = card(self)
        log_card.pack(fill="both", expand=True, padx=24, pady=(0, 20))
        self.log_tree = ttk.Treeview(log_card, show="headings", height=14, columns=("detail", "status", "file"))
        for col, label, width in (("detail", "פירוט", 340), ("status", "סטטוס", 110), ("file", "קובץ", 260)):
            self.log_tree.heading(col, text=label)
            self.log_tree.column(col, width=width, anchor="e")
        vsb = ttk.Scrollbar(log_card, orient="vertical", command=self.log_tree.yview)
        self.log_tree.configure(yscrollcommand=vsb.set)
        self.log_tree.pack(side="right", fill="both", expand=True)
        vsb.pack(side="left", fill="y")
        CellTooltip(self.log_tree)

    def _set_summary(self, text):
        self.summary_label.configure(text=heb(text))

    def _report(self, filename, result):
        """Appends a file loading result to the audit log table."""
        if result["status"] == "success":
            status = "הצלחה"
            detail = f"נטען בהצלחה. תעודה מס': {result['certificate_id']}, מילים: {result['words_inserted']}"
        elif result["status"] == "duplicate":
            status = "כפילות"
            detail = "דולג"
        else:
            status = "שגיאה"
            detail = result["message"]
        # Insert report line and automatically scroll down to view latest log entry
        self.log_tree.insert("", "end", values=(heb(detail), heb(status), heb(filename)))
        children = self.log_tree.get_children()
        if children:
            self.log_tree.see(children[-1])

    def _load_single(self):
        """Handles single text file selection and upload."""
        path = filedialog.askopenfilename(filetypes=[("קובצי טקסט", "*.txt")])
        if not path:
            return
        result = call_api(api.load_file, path)
        if result is None:
            return
        self._report(os.path.basename(path), result)

    def _load_folder(self):
        """Handles batch folder processing for multiple text files."""
        directory = filedialog.askdirectory()
        if not directory:
            return
        files = glob.glob(os.path.join(directory, "*.txt"))
        if not files:
            messagebox.showinfo("אין קבצים", "לא נמצאו קבצי טקסט בתיקייה שנבחרה")
            return
        self._set_summary(f"מתחילה טעינה של {len(files)} קבצים")
        self.update_idletasks()
        success = duplicate = error = 0
        # Iterate over all found text files and batch upload them with counter tracking
        for path in files:
            result = call_api(api.load_file, path)
            if result is None:
                error += 1
                continue
            self._report(os.path.basename(path), result)
            if result["status"] == "success":
                success += 1
            elif result["status"] == "duplicate":
                duplicate += 1
            else:
                error += 1
        self._set_summary(f"סיכום — הצליחו {success}, כפילויות {duplicate}, שגיאות {error}")