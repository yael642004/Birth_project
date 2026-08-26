"""
UI Widgets and Helper Functions Module

Provides reusable components such as custom tables (Treeview), structured cards,
API call error handlers, tooltips, and standard layout helpers.
"""
import tkinter as tk
from tkinter import ttk
import requests
from client import api_client as api
from client.constants import (
    COLOR_BG, COLOR_CARD, COLOR_TEXT, COLOR_MUTED, COLOR_ACCENT,
    COLOR_ACCENT_DARK, COLOR_FIELD, FONT_LABEL, hebrew_label, heb
)


def draw_logo(parent, size=56, bg=COLOR_SIDEBAR if 'COLOR_SIDEBAR' in globals() else "#4A3B32"):
    """Draws a stylized document-and-seal application logo on a Canvas."""
    canvas = tk.Canvas(parent, width=size, height=size, bg=bg, highlightthickness=0)
    doc_left, doc_top = size * 0.22, size * 0.14
    doc_right, doc_bottom = size * 0.78, size * 0.86
    canvas.create_rectangle(doc_left, doc_top, doc_right, doc_bottom, fill="#EFEAE4", outline="")
    # Draw horizontal lines representing text rows inside the document icon
    for y_frac in (0.30, 0.42, 0.54):
        y = size * y_frac
        canvas.create_line(doc_left + size * 0.08, y, doc_right - size * 0.08, y, fill="#4A3B32", width=max(1, int(size * 0.02)))
        # Draw a colored seal emblem at the bottom right of the document
    seal_cx, seal_cy, seal_r = size * 0.70, size * 0.72, size * 0.16
    canvas.create_oval(seal_cx - seal_r, seal_cy - seal_r, seal_cx + seal_r, seal_cy + seal_r, fill=COLOR_ACCENT, outline="")
    return canvas


def call_api(func, *args, **kwargs):
    """Executes an API function safely, handling network and backend errors."""
    try:
        return func(*args, **kwargs)
    except api.ApiError as e:
        # Handle custom server-side API application errors
        tk.messagebox.showerror("שגיאה מהשרת", str(e))
    except requests.exceptions.RequestException as e:
        # Handle connection failures or unreachable backend server
        tk.messagebox.showerror("שגיאת תקשורת", f"לא ניתן להתחבר לשרת\n{e}")
    return None


def build_results_table(parent, height=14):
    """Creates a standard Treeview data table wrapped in a scrollable container."""
    container = tk.Frame(parent, bg=COLOR_CARD)
    tree = ttk.Treeview(container, show="headings", height=height)
    vsb = ttk.Scrollbar(container, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=vsb.set)
    # Pack scrollbar and tree view side-by-side inside the container frame
    tree.pack(side="right", fill="both", expand=True)
    vsb.pack(side="left", fill="y")
    return container, tree


def fill_table(tree: ttk.Treeview, rows):
    """Populates a Treeview table with records and applies Hebrew column headings."""
    tree.delete(*tree.get_children())
    tree["displaycolumns"] = "#all"
    if not rows:
        # Display a fallback single row when no results are found
        tree["columns"] = ["result"]
        tree.heading("result", text=hebrew_label("result"))
        tree.column("result", width=300, anchor="e")
        tree.insert("", "end", values=(heb("אין תוצאות להצגה"),))
        return

    columns = list(rows[0].keys())
    tree["columns"] = columns
    # Reorder columns to place ID fields logically first, followed by others
    id_cols = [c for c in columns if str(c).upper().endswith("_ID")]
    other_cols = [c for c in columns if c not in id_cols]
    logical_order = id_cols + other_cols
    tree["displaycolumns"] = logical_order[::-1]

    for col in columns:
        tree.heading(col, text=hebrew_label(col))
        tree.column(col, width=130, anchor="e")

    for row in rows:
        tree.insert("", "end", values=[heb(row.get(c, "")) for c in columns])


def build_kv_table(parent, height=8):
    """Creates a key-value pair display table."""
    container = tk.Frame(parent, bg=COLOR_CARD)
    tree = ttk.Treeview(container, show="headings", height=height, columns=("value", "label"))
    tree.heading("label", text="מדד")
    tree.heading("value", text="ערך")
    tree.column("label", width=220, anchor="e")
    tree.column("value", width=160, anchor="e")
    vsb = ttk.Scrollbar(container, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=vsb.set)
    tree.pack(side="right", fill="both", expand=True)
    vsb.pack(side="left", fill="y")
    return container, tree


def fill_kv_table(tree: ttk.Treeview, data: dict):
    """Populates a key-value table with dictionary data."""
    tree.delete(*tree.get_children())
    if not data:
        return
    for k, v in data.items():
        tree.insert("", "end", values=(heb(v), hebrew_label(k)))


def section_title(parent, text):
    """Renders a styled section title with an accent underline."""
    wrapper = tk.Frame(parent, bg=COLOR_BG)
    wrapper.pack(anchor="e", fill="x", padx=24, pady=(18, 8))
    tk.Label(wrapper, text=text, font=("Tahoma", 14, "bold"), bg=COLOR_BG, fg=COLOR_TEXT).pack(anchor="e")
    tk.Frame(wrapper, bg=COLOR_ACCENT, height=2, width=36).pack(anchor="e", pady=(4, 0))


def card(parent):
    """Returns a container styled as a card element."""
    return tk.Frame(parent, bg=COLOR_CARD)


def labeled_entry(parent, label_text):
    """Creates a labeled input field row."""
    row = tk.Frame(parent, bg=COLOR_BG)
    row.pack(fill="x", padx=24, pady=4)
    tk.Label(row, text=label_text, bg=COLOR_BG, fg=COLOR_TEXT, font=FONT_LABEL, width=24, anchor="e").pack(side="right")
    entry = tk.Entry(row, font=FONT_LABEL, justify="right", relief="flat", bg=COLOR_FIELD, highlightthickness=0)
    entry.pack(side="right", fill="x", expand=True, padx=(0, 8), ipady=4)
    # Automatically keep the text cursor at the end of input for Hebrew alignment ease
    entry.bind("<KeyRelease>", lambda e: entry.icursor("end"))
    return entry


def action_button(parent, text, command):
    """Returns a styled accent action button."""
    return ttk.Button(parent, text=text, command=command, style="Accent.TButton")


class CellTooltip:
    """Provides tooltip popups for Treeview table cells on hover."""
    def __init__(self, tree: ttk.Treeview):
        self.tree = tree
        self.tip = None
        self._last_cell = None
        # Bind mouse movement and leave events to handle tooltip display
        tree.bind("<Motion>", self._on_motion)
        tree.bind("<Leave>", lambda e: self._hide())

    def _on_motion(self, event):
        row = self.tree.identify_row(event.y)
        col = self.tree.identify_column(event.x)
        if not row or not col:
            self._hide()
            return
        cell = (row, col)
        if cell == self._last_cell:
            return
        self._last_cell = cell
        try:
            col_index = int(col.replace("#", "")) - 1
            value = self.tree.item(row, "values")[col_index]
        except (ValueError, IndexError):
            self._hide()
            return
        self._show(str(value), event.x_root, event.y_root)

    def _show(self, text, x, y):
        self._hide()
        if not text:
            return
        # Create an override-redirect floating window for the tooltip popup
        self.tip = tk.Toplevel(self.tree)
        self.tip.wm_overrideredirect(True)
        self.tip.wm_geometry(f"+{x + 14}+{y + 14}")
        tk.Label(self.tip, text=text, justify="right", bg="#FFFFE0", fg=COLOR_TEXT, relief="solid", borderwidth=1, font=FONT_LABEL, wraplength=420, padx=6, pady=3).pack()

    def _hide(self):
        if self.tip is not None:
            self.tip.destroy()
            self.tip = None
        self._last_cell = None