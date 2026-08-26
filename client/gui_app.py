"""
Main Application GUI Module

Initializes the primary Tkinter root window, handles server connectivity validation,
configures global styles, and manages the main layout sidebar and panel switching.
"""
import tkinter as tk
from tkinter import ttk, messagebox
import requests

from client import api_client as api
from client.constants import (
    COLOR_BG, COLOR_SIDEBAR, COLOR_SIDEBAR_ACTIVE, COLOR_SIDEBAR_TEXT,
    COLOR_CARD, COLOR_ACCENT, COLOR_ACCENT_DARK, FONT_HEADER, FONT_LABEL, FONT_NAV
)
from client.widgets import draw_logo
from client.home_panel import HomePanel
from client.load_doc_panel import LoadDocumentPanel
from client.search_panel import SearchPanel
from client.concordance_panel import ConcordancePanel
from client.groups_panel import GroupsPhrasesPanel
from client.stats_panel import StatsPanel
from client.tuning_panel import TuningPanel


class ConcordanceApp(tk.Tk):
    """Main application root window."""
    def __init__(self):
        super().__init__()
        self.title("מערכת קונקורדנציה - תעודות לידה")
        self.geometry("1100x700")
        self.configure(bg=COLOR_BG)

        # Validate backend server availability before starting the GUI
        if not self._check_server():
            return

        self._build_style()
        self._build_layout()

    def _check_server(self) -> bool:
        """Verifies active communication with the backend API server."""
        try:
            requests.get(f"{api.API_BASE_URL}/health", timeout=5)
            return True
        except requests.exceptions.RequestException as e:
            messagebox.showerror(
                "שגיאת התחברות לשרת",
                f"לא ניתן להתחבר לשרת ב-{api.API_BASE_URL}\n"
                f"ודאי שהשרת רץ (python -m server.app)\n\n{e}",
            )
            self.destroy()
            return False

    def _build_style(self):
        """Configures ttk UI styles and color bindings."""
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TNotebook", background=COLOR_BG, borderwidth=0)
        style.configure("TNotebook.Tab", font=FONT_NAV, padding=(14, 7), background=COLOR_CARD, foreground="#3D312A", borderwidth=0)
        style.map("TNotebook.Tab", background=[("selected", COLOR_ACCENT)], foreground=[("selected", "white")])
        style.configure("TButton", font=FONT_NAV, padding=8, borderwidth=0)
        style.configure("Accent.TButton", background=COLOR_ACCENT, foreground="white")
        style.map("Accent.TButton", background=[("active", COLOR_ACCENT_DARK)])
        style.configure("Treeview", font=FONT_LABEL, rowheight=27, background=COLOR_CARD, fieldbackground=COLOR_CARD, borderwidth=0)
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"))
        style.configure("TEntry", padding=6)

    def _build_layout(self):
        """Builds the main window layout including sidebar navigation and content frames."""
        sidebar = tk.Frame(self, bg=COLOR_SIDEBAR, width=220)
        sidebar.pack(side="right", fill="y")
        sidebar.pack_propagate(False)

        icon_area = tk.Frame(sidebar, bg=COLOR_SIDEBAR)
        icon_area.pack(fill="x", pady=(28, 6))
        draw_logo(icon_area, size=56).pack()

        tk.Label(sidebar, text="קונקורדנציה", bg=COLOR_SIDEBAR, fg="white", font=FONT_HEADER, pady=6).pack(fill="x")
        tk.Label(sidebar, text="תעודות לידה", bg=COLOR_SIDEBAR, fg=COLOR_SIDEBAR_TEXT, font=FONT_LABEL).pack(fill="x", pady=(0, 28))

        # Main content area frame for switching feature panels
        self.content = tk.Frame(self, bg=COLOR_BG)
        self.content.pack(side="right", fill="both", expand=True)

        self.panels = {}
        nav_items = [
            ("דף הבית", HomePanel),
            ("טעינת מסמכים", LoadDocumentPanel),
            ("חיפוש תעודות", SearchPanel),
            ("קונקורדנציה", ConcordancePanel),
            ("קבוצות וביטויים", GroupsPhrasesPanel),
            ("סטטיסטיקות", StatsPanel),
            ("כוונון", TuningPanel),
        ]

        self.nav_buttons = {}
        for name, panel_cls in nav_items:
            panel = panel_cls(self.content, self)
            panel.place(relx=0, rely=0, relwidth=1, relheight=1)
            self.panels[name] = panel

            btn = tk.Label(
                sidebar, text=name, bg=COLOR_SIDEBAR, fg=COLOR_SIDEBAR_TEXT,
                font=FONT_NAV, anchor="e", padx=20, pady=13, cursor="hand2",
            )
            btn.pack(fill="x")
            btn.bind("<Button-1>", lambda e, n=name: self._show_panel(n))
            self.nav_buttons[name] = btn

        self._show_panel("דף הבית")

    def _show_panel(self, name):
        """Switches the active visible panel in the content area."""
        for n, btn in self.nav_buttons.items():
            btn.configure(bg=COLOR_SIDEBAR_ACTIVE if n == name else COLOR_SIDEBAR)
        self.panels[name].tkraise()


def main():
    """Application entry point."""
    app = ConcordanceApp()
    app.mainloop()


if __name__ == "__main__":
    main()