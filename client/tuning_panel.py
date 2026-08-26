"""
Tuning Panel Module

Provides performance benchmarking tools comparing query execution execution plans
and speeds with and without database indexes.
"""
import tkinter as tk
from tkinter import ttk, messagebox
from client.constants import COLOR_BG, COLOR_TEXT, COLOR_MUTED, FONT_LABEL
from client.widgets import section_title, card, action_button, build_results_table, build_kv_table, fill_table, fill_kv_table, call_api
from client import api_client as api

class TuningPanel(tk.Frame):
    """Database query performance tuning and benchmarking panel."""
    def __init__(self, parent, app):
        super().__init__(parent, bg=COLOR_BG)
        self.app = app
        self.scenario_labels = {}

        section_title(self, "כוונון - השוואת ביצועים עם/בלי אינדקס")

        # Scenario dropdown selector row
        picker_row = tk.Frame(self, bg=COLOR_BG)
        picker_row.pack(fill="x", padx=24, pady=(10, 4))
        tk.Label(picker_row, text=":תרחיש", bg=COLOR_BG, fg=COLOR_TEXT, font=FONT_LABEL).pack(side="right")
        self.scenario_combo = ttk.Combobox(picker_row, state="readonly", font=FONT_LABEL, justify="right")
        self.scenario_combo.pack(side="right", fill="x", expand=True, padx=(0, 8))

        # Benchmarking control action buttons
        btn_row = tk.Frame(self, bg=COLOR_BG)
        btn_row.pack(pady=10)
        action_button(btn_row, "הרצת השוואה", self._run_comparison).pack(side="right", padx=4)
        action_button(btn_row, "הרצת הדגמה מלאה (עם מאגר נתונים גדול)", self._run_full_demo).pack(side="right", padx=4)

        result_card = card(self)
        result_card.pack(fill="x", padx=24, pady=(0, 10))
        result_container, self.result_tree = build_kv_table(result_card, height=6)
        result_container.pack(fill="both")

        section_title(self, "תוכנית ביצוע")
        self.plan_intro_label = tk.Label(self, text="", bg=COLOR_BG, fg=COLOR_MUTED, font=FONT_LABEL, justify="right", anchor="e", wraplength=760)
        self.plan_intro_label.pack(anchor="e", fill="x", padx=24, pady=(0, 6))
        plan_card = card(self)
        plan_card.pack(fill="both", expand=True, padx=24, pady=(0, 16))
        plan_container, self.plan_tree = build_results_table(plan_card, height=10)
        plan_container.pack(fill="both", expand=True)

        self._load_scenarios()

    def _load_scenarios(self):
        labels = call_api(api.get_tuning_scenarios)
        if labels is None:
            return
        self.scenario_labels = labels
        self.scenario_combo["values"] = list(labels.values())
        self._scenario_keys = list(labels.keys())
        if self._scenario_keys:
            self.scenario_combo.current(0)

    def _selected_scenario_key(self):
        idx = self.scenario_combo.current()
        if idx < 0 or not getattr(self, "_scenario_keys", None):
            return None
        return self._scenario_keys[idx]

    def _show_result(self, data):
        rows = {
            "scenario": data.get("scenario"),
            "index_name": data.get("index_name"),
            "sample_params": data.get("sample_params"),
            "repeats": data.get("repeats"),
        }
        if data.get("synthetic_rows"):
            rows["synthetic_rows"] = data["synthetic_rows"]
        rows["full_scan_ms"] = data.get("full_scan_ms")
        if data.get("index_ms") is not None:
            rows["index_ms"] = data["index_ms"]
        if data.get("speedup_ratio"):
            rows["speedup_ratio"] = data["speedup_ratio"]
        fill_kv_table(self.result_tree, rows)

        scenario = data.get("scenario", "")
        index_name = data.get("index_name", "")
        self.plan_intro_label.configure(text=f"למטה מוצגת השוואה בין הרצת השאילתה '{scenario}' בלי אינדקס, לעומת הרצתה עם האינדקס {index_name}.")

        # Combine full scan execution plans and indexed execution plans side by side
        combined = []
        for row in data.get("full_scan_plan", []):
            r = dict(row)
            r["מצב"] = "ללא אינדקס"
            combined.append(r)
        for row in data.get("index_plan", []):
            r = dict(row)
            r["מצב"] = "עם אינדקס"
            combined.append(r)
        fill_table(self.plan_tree, combined)

    def _run_comparison(self):
        scenario = self._selected_scenario_key()
        if not scenario:
            return
        data = call_api(api.get_tuning_scenario, scenario)
        if data is not None:
            self._show_result(data)

    def _run_full_demo(self):
        if not messagebox.askyesno(
            "הרצת הדגמה מלאה",
            "פעולה זו תוסיף זמנית 50,000 שורות סינתטיות, תמחק בפועל את האינדקס IDX_WO_WORD_CERT, תמדוד ביצועים, ותבנה אותו מחדש - כל זה מתבצע בבטיחות. להמשיך?",
        ):
            return
        data = call_api(api.run_tuning_full_demo)
        if data is not None:
            self._show_result(data)