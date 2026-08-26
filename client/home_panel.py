"""
Home Panel Module

Displays the welcome dashboard view, including system title, description,
and the main landing page graphic with navigation triggers.
"""

import os
import tkinter as tk
from client.constants import COLOR_BG, COLOR_ACCENT, COLOR_TEXT, COLOR_MUTED, HERO_PHOTO_PATH

class HomePanel(tk.Frame):
    """Dashboard home view panel."""
    def __init__(self, parent, app):
        super().__init__(parent, bg=COLOR_BG)
        self.configure(bg=COLOR_BG)

        # Center container frame holding welcome titles and graphic element
        container = tk.Frame(self, bg=COLOR_BG)
        container.pack(expand=True)

        tk.Label(container, text="מערכת קונקורדנציה לתעודות לידה", font=("Tahoma", 24, "bold"), bg=COLOR_BG, fg=COLOR_TEXT).pack(pady=(0, 10))
        tk.Label(container, text="חיפוש וניתוח חכם של מסמכים בצורה מהירה ונוחה", font=("Segoe UI", 12), bg=COLOR_BG, fg=COLOR_MUTED).pack(pady=(0, 20))

        image_wrapper = tk.Frame(container, bg=COLOR_BG)
        image_wrapper.pack()

        try:
            if os.path.isfile(HERO_PHOTO_PATH):
                # Load and display the hero illustration photo if available
                self.photo = tk.PhotoImage(file=HERO_PHOTO_PATH)
                img_label = tk.Label(image_wrapper, image=self.photo, bg=COLOR_BG)
                img_label.pack()

                # Overlay a quick-action button over the hero image section
                btn = tk.Button(
                    image_wrapper,
                    text="התחל לעבוד",
                    bg=COLOR_ACCENT,
                    fg="white",
                    font=("Tahoma", 11, "bold"),
                    padx=12,
                    pady=2,
                    command=lambda: app._show_panel("טעינת מסמכים")
                )
                btn.place(relx=0.5, rely=0.92, anchor="center")
            else:
                tk.Label(container, text="[לא נמצא קובץ תמונה]", bg=COLOR_BG).pack()
        except:
            tk.Label(container, text="[שגיאה בטעינת תמונה]", bg=COLOR_BG).pack()