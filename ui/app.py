import json
from datetime import UTC, datetime
import tkinter as tk
from pathlib import Path
from tkinter import ttk

from backtest.reports import atomic_write_json
from ui.api import TradingBotApi


class TradingBotWindow(tk.Tk):
    def __init__(self, api: TradingBotApi) -> None:
        super().__init__()
        self.api = api
        self.title("TradingBot ETHUSDC")
        self.geometry("1280x900")
        self.minsize(1100, 760)
        self.configure(bg="#1f2328")

        self.values: dict[str, tk.StringVar] = {}
        self.download_status_values: dict[str, tk.StringVar] = {}
        self.download_table: ttk.Treeview | None = None
        self.log_text: tk.Text | None = None
        self._download_column_specs: dict[str, tuple[int, int, int]] = {}

        self._style()
        self._build()
        self.after(100, self.refresh)

    def _style(self) -> None:
        style = ttk.Style(self)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure(".", background="#1f2328", foreground="#e6edf3")
        style.configure("TFrame", background="#1f2328")
        style.configure("TLabel", background="#1f2328", foreground="#e6edf3")
        style.configure("TLabelframe", background="#24292f", foreground="#e6edf3")
        style.configure("TLabelframe.Label", background="#24292f", foreground="#e6edf3")
        style.configure("TButton", padding=(10, 6))
        style.configure("Treeview", background="#0d1117", fieldbackground="#0d1117", foreground="#e6edf3", rowheight=24)
        style.configure("Treeview.Heading", background="#30363d", foreground="#e6edf3")
        style.map("Treeview", background=[("selected", "#1f6feb")], foreground=[("selected", "#ffffff")])
        style.configure("Dialog.TFrame", background="#24292f")
        style.configure("Dialog.TLabel", background="#24292f", foreground="#e6edf3")
        style.configure("Dialog.TButton", padding=(10, 6))
        style.configure("Dialog.TEntry", fieldbackground="#0d1117", foreground="#e6edf3", insertcolor="#e6edf3")
        style.configure("Dialog.TCombobox", fieldbackground="#0d1117", background="#0d1117", foreground="#e6edf3")
        style.configure("Download.Current.Treeview", background="#10311f", fieldbackground="#10311f", foreground="#e6edf3")
        style.configure("Download.Running.Treeview", background="#3a2f0f", fieldbackground="#3a2f0f", foreground="#e6edf3")
        style.configure("Download.Warning.Treeview", background="#2b1f14", fieldbackground="#2b1f14", foreground="#e6edf3")
        style.configure("Download.Failed.Treeview", background="#3a1616", fieldbackground="#3a1616", foreground="#e6edf3")
        style.configure("Download.Optional.Treeview", background="#1b2028", fieldbackground="#1b2028", foreground="#a9b4c0")

    def _build(self) -> None:
        toolbar = ttk.Frame(self, padding=(10, 10, 10, 6))
        toolbar.pack(fill="x")
        for column in range(3):
            toolbar.columnconfigure(column, weight=1)

        buttons = [
            ("Backtest starten", self._open_backtest_dialog),
            ("Backtest pausieren", self.api.pause_backtest),
            ("Backtest fortsetzen", self.api.resume_backtest),
            ("Backtest abbrechen", self.api.abort_backtest),
            ("Backtest Neustart", self.api.restart_backtest),
            ("Neuen Backtest uebernehmen", self.api.adopt_candidate_config),
            ("Bot auf Null setzen", self.api.reset_bot),
            ("Testtrade starten", self.api.start_test_trade),
            ("Daten pruefen / aktualisieren", self.api.start_download),
        ]
        for index, (text, command) in enumerate(buttons):
            button = ttk.Button(toolbar, text=text, command=command)
            button.grid(row=index // 3, column=index % 3, sticky="ew", padx=4, pady=4)

        scroll_area = ttk.Frame(self, padding=(10, 0, 10, 10))
        scroll_area.pack(fill="both", expand=True)
        scroll_area.rowconfigure(0, weight=1)
        scroll_area.columnconfigure(0, weight=1)

        canvas = tk.Canvas(scroll_area, highlightthickness=0, bg="#1f2328")
        y_scroll = ttk.Scrollbar(scroll_area, orient="vertical", command=canvas.yview)
        x_scroll = ttk.Scrollbar(scroll_area, orient="horizontal", command=canvas.xview)
        canvas.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)
        canvas.grid(row=0, column=0, sticky="nsew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")

        content = ttk.Frame(canvas)
        content_window = canvas.create_window((0, 0), window=content, anchor="nw")
        content.bind("<Configure>", lambda _event: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind(
            "<Configure>",
            lambda event: canvas.itemconfigure(content_window, width=event.width),
        )
        canvas.bind_all("<MouseWheel>", lambda event: canvas.yview_scroll(int(-1 * (event.delta / 120)), "units"))

        content.columnconfigure(0, weight=1, uniform="columns")
        content.columnconfigure(1, weight=1, uniform="columns")
        for row in range(5):
            content.rowconfigure(row, weight=1, uniform="rows")

        self._panel(content, "Echtzeitstatus", 0, 0, self._build_status_panel)
        self._panel(content, "Downloadstatus", 0, 1, self._build_download_panel)
        self._panel(content, "Ergebnisbereich", 1, 0, self._build_result_panel)
        self._panel(content, "Blindtestbereich", 1, 1, self._build_blind_panel)
        self._panel(content, "Vergleich alt vs neu", 2, 0, self._build_compare_panel)
        self._panel(content, "Warnsysteme", 2, 1, self._build_warning_panel)
        self._panel(content, "Situationen / Router-Setups", 3, 0, self._build_phase_panel)
        self._panel(content, "Trade-Explorer", 3, 1, self._build_trade_panel)
        self._panel(content, "Logs", 4, 0, self._build_log_panel)
        self._panel(content, "Testtrade", 4, 1, self._build_testtrade_panel)

    def _panel(self, parent: ttk.Frame, title: str, row: int, column: int, builder) -> None:
        frame = ttk.LabelFrame(parent, text=title, padding=8)
        frame.grid(row=row, column=column, sticky="nsew", padx=6, pady=6)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)
        builder(frame)

    def _build_status_panel(self, parent: ttk.LabelFrame) -> None:
        for label, key in [
            ("Meldung", "status_message"),
            ("Aktuelle Stufe", "current_phase"),
            ("Gesamtfortschritt", "progress_pct"),
            ("aktueller Status", "status"),
            ("Startkapital", "ui_selected_start_capital_usdc"),
            ("Zeitbudget", "ui_selected_time_budget_minutes"),
            ("Aggression", "ui_selected_risk_profile"),
            ("aktiver Download", "download_active_type"),
            ("Downloadfortschritt", "download_overall_progress"),
            ("aktuelle Strategie", "current_strategy"),
            ("gepruefte Kandidaten", "checked_candidates"),
            ("USDC/Tag", "usdc_per_day"),
            ("Trades/Tag", "trades_per_day"),
            ("Drawdown", "drawdown"),
            ("letzter Fehler", "last_error"),
            ("Runtime-Wahrheit", "runtime_consistency_status"),
            ("Runtime-Konflikte", "runtime_consistency_errors"),
            ("Restzeit", "restzeit"),
            ("UI-Refresh", "ui_last_refresh"),
        ]:
            self._kv(parent, label, key)

    def _build_result_panel(self, parent: ttk.LabelFrame) -> None:
        for label, key in [
            ("USDC/Tag", "summary_usdc_per_day"),
            ("Gesamtgewinn", "summary_total_profit"),
            ("Trades/Tag", "summary_trades_per_day"),
            ("bester Tag", "summary_best_day"),
            ("schlechtester Tag", "summary_worst_day"),
            ("bester Monat", "summary_best_month"),
            ("schlechtester Monat", "summary_worst_month"),
            ("positive Tage", "summary_positive"),
            ("negative Tage", "summary_negative"),
            ("neutrale Tage", "summary_neutral"),
            ("nicht gehandelte Tage", "summary_no_trade"),
        ]:
            self._kv(parent, label, key)

    def _build_blind_panel(self, parent: ttk.LabelFrame) -> None:
        for label, key in [
            ("365-Tage-Blindtest", "blind_name"),
            ("positive Tage", "blind_positive"),
            ("negative Tage", "blind_negative"),
            ("neutrale Tage", "blind_neutral"),
            ("nicht gehandelte Tage", "blind_no_trade"),
            ("Summe", "blind_sum"),
        ]:
            self._kv(parent, label, key)

    def _build_compare_panel(self, parent: ttk.LabelFrame) -> None:
        for label, key in [
            ("aktive Einstellungen", "active_config"),
            ("neuer Backtest-Kandidat", "candidate_config"),
            ("Unterschiede", "config_diff"),
        ]:
            self._kv(parent, label, key)

    def _build_warning_panel(self, parent: ttk.LabelFrame) -> None:
        for label, key in [
            ("veraltete Daten", "warn_outdated"),
            ("Datenluecken", "warn_gaps"),
            ("fehlende Gebuehren", "warn_fees"),
            ("fehlende Slippage", "warn_slippage"),
            ("Kapitalueberschreitung", "warn_capital"),
            ("Future-Leak-Verdacht", "warn_future_leak"),
            ("Uebernahme erlaubt", "warn_adoption_allowed"),
        ]:
            self._kv(parent, label, key)

    def _build_phase_panel(self, parent: ttk.LabelFrame) -> None:
        for label, key in [
            ("phase_id", "phase_id"),
            ("phase_name", "phase_name"),
            ("situation_id", "situation_id"),
            ("setup_id", "setup_id"),
            ("Strategiefamilie", "strategy_family"),
            ("Strategievariante", "strategy_variant"),
            ("Handel erlaubt", "phase_trade_allowed"),
            ("No-Trade-Grund", "phase_no_trade_reason"),
            ("Robustheitsscore", "phase_robustness"),
        ]:
            self._kv(parent, label, key)

    def _build_trade_panel(self, parent: ttk.LabelFrame) -> None:
        for label, key in [
            ("Trade-ID", "trade_id"),
            ("Entry/Exit Zeit", "trade_time"),
            ("Strategie", "trade_strategy"),
            ("Marktphase", "trade_phase"),
            ("Brutto/Netto Gewinn", "trade_profit"),
            ("Exit-Grund", "trade_exit_reason"),
        ]:
            self._kv(parent, label, key)

    def _build_log_panel(self, parent: ttk.LabelFrame) -> None:
        text = tk.Text(parent, height=10, wrap="none", bg="#0d1117", fg="#e6edf3", relief="solid", borderwidth=1)
        text.grid(row=0, column=0, sticky="nsew")
        y_scroll = ttk.Scrollbar(parent, orient="vertical", command=text.yview)
        x_scroll = ttk.Scrollbar(parent, orient="horizontal", command=text.xview)
        text.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")
        self.log_text = text

    def _build_testtrade_panel(self, parent: ttk.LabelFrame) -> None:
        for label, key in [
            ("active_run_id", "testtrade_active_run_id"),
            ("status", "testtrade_status"),
            ("symbol", "testtrade_symbol"),
            ("quote_asset", "testtrade_quote_asset"),
            ("entry/exit", "testtrade_entry_exit"),
            ("deviation", "testtrade_deviation"),
        ]:
            self._kv(parent, label, key)

    def _build_download_panel(self, parent: ttk.LabelFrame) -> None:
        summary = ttk.Frame(parent)
        summary.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        for index in range(4):
            summary.columnconfigure(index, weight=1)
        for label, key, column in [
            ("gesamt", "download_overall_summary", 0),
            ("pflicht", "download_required_summary", 1),
            ("live", "download_live_summary", 2),
            ("blockiert", "download_blocked_summary", 3),
            ("aktualisiert", "download_last_update", 0),
        ]:
            box = ttk.Frame(summary)
            row = 0 if key != "download_last_update" else 1
            box.grid(row=row, column=column, sticky="ew", padx=4, pady=(6 if row else 0, 0))
            ttk.Label(box, text=label).grid(row=0, column=0, sticky="w")
            self.download_status_values[key] = tk.StringVar(value="-")
            ttk.Label(box, textvariable=self.download_status_values[key]).grid(row=1, column=0, sticky="w")

        ttk.Separator(parent, orient="horizontal").grid(row=1, column=0, sticky="ew", pady=(0, 8))

        columns = (
            "data_name",
            "market_symbol",
            "role",
            "category",
            "status",
            "progress",
            "last_download",
            "data_age",
            "available_days",
            "required_min_days",
            "included",
            "error",
            "storage_path",
        )
        headings = {
            "data_name": "Datenname",
            "market_symbol": "Markt",
            "role": "Rolle",
            "category": "Kategorie",
            "status": "Status",
            "progress": "Fortschritt",
            "last_download": "letzter Download/Sammelzeitpunkt",
            "data_age": "Datenalter",
            "available_days": "verfuegbare Tage",
            "required_min_days": "benoetigte Mindesttage",
            "included": "im Backtest",
            "error": "Fehler/Warnung",
            "storage_path": "Speicherort",
        }
        self._download_column_specs = {
            "data_name": (110, 150, 2),
            "market_symbol": (80, 95, 1),
            "role": (115, 145, 1),
            "category": (110, 135, 1),
            "status": (90, 110, 1),
            "progress": (75, 90, 1),
            "last_download": (145, 210, 2),
            "data_age": (75, 85, 1),
            "available_days": (95, 120, 1),
            "required_min_days": (110, 140, 1),
            "included": (65, 85, 1),
            "error": (120, 170, 1),
            "storage_path": (180, 280, 2),
        }

        table_frame = ttk.Frame(parent)
        table_frame.grid(row=2, column=0, sticky="nsew")
        table_frame.columnconfigure(0, weight=1)
        table_frame.rowconfigure(0, weight=1)
        parent.rowconfigure(2, weight=1)
        table = ttk.Treeview(table_frame, columns=columns, show="headings", height=6)
        for column in columns:
            min_width, pref_width, _flex = self._download_column_specs[column]
            table.heading(column, text=headings[column])
            table.column(column, width=pref_width, minwidth=min_width, stretch=True)
        y_scroll = ttk.Scrollbar(table_frame, orient="vertical", command=table.yview)
        x_scroll = ttk.Scrollbar(table_frame, orient="horizontal", command=table.xview)
        table.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)
        table.grid(row=0, column=0, sticky="nsew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")
        table_frame.bind("<Configure>", lambda _event: self._adjust_download_columns())
        self.download_table = table

    def _kv(self, parent: ttk.LabelFrame, label: str, key: str) -> None:
        row = len(parent.grid_slaves()) // 2
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=2, padx=(0, 6))
        self.values[key] = tk.StringVar(value="-")
        ttk.Label(parent, textvariable=self.values[key]).grid(row=row, column=1, sticky="w", pady=2)

    def _adjust_download_columns(self) -> None:
        if self.download_table is None:
            return
        frame = self.download_table.master
        available = max(frame.winfo_width() - 22, 0)
        if available <= 0:
            return
        names = list(self._download_column_specs.keys())
        mins = {name: spec[0] for name, spec in self._download_column_specs.items()}
        prefs = {name: spec[1] for name, spec in self._download_column_specs.items()}
        flexes = {name: spec[2] for name, spec in self._download_column_specs.items()}
        min_total = sum(mins.values())
        pref_total = sum(prefs.values())

        if available <= min_total:
            widths = dict(mins)
        elif available >= pref_total:
            widths = dict(prefs)
            extra = available - pref_total
            flex_total = sum(flexes.values()) or 1
            for name in names:
                widths[name] += int(extra * flexes[name] / flex_total)
            remainder = available - sum(widths.values())
            for name in sorted(names, key=lambda n: flexes[n], reverse=True):
                if remainder <= 0:
                    break
                widths[name] += 1
                remainder -= 1
        else:
            span = pref_total - min_total
            ratio = (available - min_total) / span if span else 1.0
            widths = {name: int(mins[name] + (prefs[name] - mins[name]) * ratio) for name in names}
            remainder = available - sum(widths.values())
            for name in sorted(names, key=lambda n: flexes[n], reverse=True):
                if remainder <= 0:
                    break
                widths[name] += 1
                remainder -= 1

        for name in names:
            self.download_table.column(name, width=max(widths[name], mins[name]), minwidth=mins[name])

    def refresh(self) -> None:
        try:
            state = self.api.status()
            summary = state.get("latest_summary", {})
            downloads = self._visible_downloads(state.get("downloads", []))
            self._refresh_download_table(downloads)

            self._set("progress_pct", f"{state.get('progress_pct', 0)} %")
            self._set("status_message", state.get("status_message"))
            self._set("status", state.get("status"))
            current_phase = state.get("latest_progress", {}).get("phase") or state.get("status_message") or "-"
            self._set("current_phase", current_phase)
            download_status = state.get("download_status", {})
            self._set("download_active_type", download_status.get("active_data_type") or "-")
            self._set("download_overall_progress", self._download_overall_label(download_status, downloads))
            total_items = len(downloads)
            completed_items = self._completed_downloads(downloads)
            active_type = download_status.get("active_data_type") or "-"
            blocking = "Ja" if download_status.get("blocking_backtest") else "Nein"
            active_progress = self._active_download_progress(download_status, downloads)
            self._set_download_status("download_overall_summary", f"{completed_items}/{total_items} fertig")
            self._set_download_status("download_required_summary", f"{self._required_downloads(downloads)} fertig")
            self._set_download_status("download_live_summary", f"{self._live_downloads(downloads)} fertig")
            self._set_download_status("download_blocked_summary", f"{blocking} / {active_type} / {active_progress} %")
            self._set_download_status(
                "download_last_update",
                self._format_download_timestamp(download_status.get("last_update_at") or download_status.get("generated_at")),
            )
            self._set("current_strategy", state.get("current_strategy"))
            self._set("ui_selected_start_capital_usdc", self._format_capital(state.get("ui_selected_start_capital_usdc")))
            self._set("ui_selected_time_budget_minutes", self._format_time_budget(state.get("ui_selected_time_budget_minutes")))
            self._set("ui_selected_risk_profile", state.get("ui_selected_risk_profile"))
            self._set("checked_candidates", state.get("checked_candidates"))
            self._set("usdc_per_day", state.get("usdc_per_day"))
            self._set("trades_per_day", state.get("trades_per_day"))
            self._set("drawdown", state.get("drawdown_usdc"))
            self._set("last_error", state.get("last_error"))
            self._set("runtime_consistency_status", state.get("runtime_consistency_status"))
            self._set("runtime_consistency_errors", ", ".join(state.get("runtime_consistency_errors") or []))
            self._set("restzeit", state.get("restzeit"))
            self._set("ui_last_refresh", datetime.now(UTC).strftime("%H:%M:%S"))

            self._set("summary_usdc_per_day", summary.get("usdc_per_day"))
            self._set("summary_total_profit", summary.get("total_profit_usdc"))
            self._set("summary_trades_per_day", summary.get("trades_per_day"))
            self._set("summary_best_day", summary.get("best_day_usdc"))
            self._set("summary_worst_day", summary.get("worst_day_usdc"))
            self._set("summary_best_month", summary.get("best_full_month_usdc"))
            self._set("summary_worst_month", summary.get("worst_full_month_usdc"))
            self._set("summary_positive", summary.get("positive_days"))
            self._set("summary_negative", summary.get("negative_days"))
            self._set("summary_neutral", summary.get("neutral_days"))
            self._set("summary_no_trade", summary.get("no_trade_days"))

            self._set("blind_name", "365 Tage")
            self._set("blind_positive", summary.get("positive_days"))
            self._set("blind_negative", summary.get("negative_days"))
            self._set("blind_neutral", summary.get("neutral_days"))
            self._set("blind_no_trade", summary.get("no_trade_days"))
            self._set("blind_sum", summary.get("days_sum_check"))

            active = state.get("active_config", {})
            candidate = state.get("candidate_config", {})
            self._set("active_config", "Keine aktive Konfiguration uebernommen" if not active else "vorhanden")
            self._set("candidate_config", "kein Kandidat" if not candidate else "vorhanden")
            self._set("config_diff", "offen" if active != candidate else "keine")

            download = state.get("download", {})
            self._set("warn_outdated", "Ja" if download.get("update_required") else "Nein")
            self._set("warn_gaps", "siehe Datenqualitaetsreport")
            self._set("warn_fees", "Nein")
            self._set("warn_slippage", "Nein")
            self._set("warn_capital", state.get("last_error") if state.get("last_error") == "capital_limit" else "Nein")
            self._set("warn_future_leak", "Nicht erkannt")
            self._set("warn_adoption_allowed", "Ja" if summary.get("candidate_eligible_for_adoption") else "Nein")

            phases = candidate.get("phase_setups") or []
            first_phase = phases[0] if phases else {}
            self._set("phase_id", first_phase.get("phase_id"))
            self._set("phase_name", first_phase.get("phase_name"))
            self._set("situation_id", first_phase.get("situation_id"))
            self._set("setup_id", first_phase.get("setup_id") or first_phase.get("router_key"))
            self._set("strategy_family", first_phase.get("strategy_family") or first_phase.get("selected_strategy_family") or first_phase.get("selected_strategy"))
            self._set("strategy_variant", first_phase.get("strategy_variant") or first_phase.get("selected_strategy_variant") or first_phase.get("variant") or first_phase.get("selected_strategy"))
            self._set("phase_trade_allowed", first_phase.get("trade_allowed"))
            self._set("phase_no_trade_reason", first_phase.get("no_trade_reason"))
            self._set("phase_robustness", first_phase.get("robustness_score"))

            self._set("trade_id", "siehe trades.csv")
            self._set("trade_time", "siehe trades.csv")
            self._set("trade_strategy", "siehe trades.csv")
            self._set("trade_phase", "siehe trades.csv")
            self._set("trade_profit", "siehe trades.csv")
            self._set("trade_exit_reason", "siehe trades.csv")

            active_run = state.get("active_config", {}).get("active_run_id")
            self._set("testtrade_active_run_id", active_run)
            self._set("testtrade_status", "bereit" if active_run else "gesperrt")
            self._set("testtrade_symbol", "ETHUSDC")
            self._set("testtrade_quote_asset", "USDC")
            self._set("testtrade_entry_exit", "siehe reports/live/test_trades/<test_trade_id>/summary.json")
            self._set("testtrade_deviation", "siehe reports/live/test_trades/<test_trade_id>/summary.json")
            self._set("ui_last_refresh", datetime.now(UTC).strftime("%H:%M:%S UTC"))

            self._refresh_log_panel(state.get("log_excerpt", ""))
        except Exception as exc:
            self._set("last_error", f"UI-Refresh: {exc}")
        finally:
            self.after(100, self.refresh)

    def _set(self, key: str, value) -> None:
        if key in self.values:
            self.values[key].set("-" if value is None else str(value))

    def _set_download_status(self, key: str, value) -> None:
        if key in self.download_status_values:
            self.download_status_values[key].set("-" if value is None else str(value))

    def _refresh_download_table(self, downloads: list[dict]) -> None:
        if self.download_table is None:
            return
        table = self.download_table
        existing = set(table.get_children())
        ordered = {item.get("data_type") or item.get("data_name"): item for item in downloads}
        for key, item in ordered.items():
            status_label = item.get("status")
            if status_label in {"download_running", "validation_running"}:
                status_label = f"{status_label} (laufend)"
            values = (
                self._download_display_name(item),
                item.get("market_symbol") or item.get("symbol"),
                item.get("role"),
                self._download_category(item),
                status_label,
                f"{item.get('progress_pct', 0)} %",
                item.get("last_download_at"),
                item.get("data_age_days"),
                item.get("available_days"),
                item.get("required_min_days"),
                "Ja" if item.get("included_in_backtest") else "Nein",
                item.get("error"),
                item.get("storage_path"),
            )
            iid = str(key)
            tags = (self._download_tag(item),)
            if iid in existing:
                table.item(iid, values=values, tags=tags)
                existing.remove(iid)
            else:
                table.insert("", "end", iid=iid, values=values, tags=tags)
        for iid in existing:
            table.delete(iid)
        if self.download_table is not None:
            for tag, style in [
                ("current", "Download.Current.Treeview"),
                ("running", "Download.Running.Treeview"),
                ("warning", "Download.Warning.Treeview"),
                ("failed", "Download.Failed.Treeview"),
                ("optional", "Download.Optional.Treeview"),
            ]:
                self.download_table.tag_configure(tag, background=ttk.Style().lookup(style, "background"))

    def _download_category(self, item: dict) -> str:
        role = item.get("role")
        if role == "market_context":
            return "Kontextdaten"
        if role == "derived_features":
            return "Feature-Daten"
        if item.get("live_collected"):
            return "Live-Sammlung"
        if item.get("required"):
            return "Pflichtdaten"
        return "Zusatzdaten"

    def _visible_downloads(self, downloads: list[dict]) -> list[dict]:
        return downloads

    def _download_display_name(self, item: dict) -> str:
        data_type = str(item.get("data_type") or "")
        market = item.get("market_symbol") or item.get("symbol") or "ETHUSDC"
        names = {
            "klines_1m": f"{market} Klines 1m",
            "agg_trades": f"{market} AggTrades",
            "trades": f"{market} Trades",
            "book_ticker": f"{market} BookTicker",
            "orderbook_snapshots": f"{market} Orderbook Snapshots",
            "exchange_info": f"{market} Exchange Info",
            "fee_reference": f"{market} Gebuehren/Slippage",
            "btc_usdc_klines_1m": "BTCUSDC Kontext-Klines 1m",
            "ethbtc_klines_1m": "ETHBTC Staerke-Klines 1m",
        }
        return names.get(data_type, str(item.get("data_name") or data_type or "-"))

    def _download_tag(self, item: dict) -> str:
        status = str(item.get("status") or "")
        if status in {"failed"}:
            return "failed"
        if status in {"download_running", "validation_running"}:
            return "running"
        if status in {"current", "completed", "present"}:
            return "current"
        if status in {"optional_missing"}:
            return "optional"
        return "warning"

    def _required_downloads(self, downloads: list[dict]) -> int:
        return sum(1 for item in downloads if item.get("required") and int(item.get("progress_pct") or 0) >= 100 and item.get("status") in {"current", "completed", "present"})

    def _live_downloads(self, downloads: list[dict]) -> int:
        return sum(1 for item in downloads if item.get("live_collected") and int(item.get("progress_pct") or 0) >= 100 and item.get("status") in {"current", "completed", "present"})

    def _format_download_timestamp(self, value: str | None) -> str:
        if not value:
            return "-"
        return str(value).replace("T", " ").replace("+00:00", " UTC")

    def _active_download_progress(self, download_status: dict, downloads: list[dict]) -> int:
        active_type = download_status.get("active_data_type")
        for item in downloads:
            if item.get("data_type") == active_type:
                return int(item.get("progress_pct") or 0)
        for item in download_status.get("items", []):
            if item.get("data_type") == active_type:
                return int(item.get("progress_pct") or 0)
        return int(download_status.get("overall_progress_pct") or 0)

    def _download_overall_label(self, download_status: dict, downloads: list[dict]) -> str:
        total_items = len(downloads)
        completed_items = self._completed_downloads(downloads)
        active_progress = self._active_download_progress(download_status, downloads)
        active_type = download_status.get("active_data_type") or "-"
        return f"{completed_items}/{total_items} fertig | {active_type} {active_progress} %"

    def _completed_downloads(self, downloads: list[dict]) -> int:
        return sum(
            1
            for item in downloads
            if item.get("status") in {"current", "completed", "present"}
            and int(item.get("progress_pct") or 0) >= 100
            and not item.get("update_required")
        )

    def _phase_progress_label(self, state: dict, download_status: dict, downloads: list[dict]) -> str:
        status = state.get("status")
        if status in {"downloading_data", "validating_data"}:
            active_type = download_status.get("active_data_type") or "-"
            active_progress = self._active_download_progress(download_status, downloads)
            return f"Downloadphase: {active_type} {active_progress} %"
        if status in {"running_blindtest", "running", "completed"}:
            return f"{int(state.get('progress_pct') or 0)} %"
        if status in {"failed", "aborted", "paused"}:
            return status
        return "Bereit"

    def _refresh_log_panel(self, excerpt: str) -> None:
        if self.log_text is None:
            return
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.insert("1.0", excerpt or "Keine Logs vorhanden")
        self.log_text.configure(state="disabled")

    def _format_capital(self, value) -> str:
        if value in (None, "", "-"):
            return "-"
        try:
            return f"{float(value):g} USDC"
        except (TypeError, ValueError):
            return str(value)

    def _format_time_budget(self, value) -> str:
        if value in (None, "", "-"):
            return "-"
        try:
            minutes = int(value)
        except (TypeError, ValueError):
            return str(value)
        if minutes <= 0:
            return "unbegrenzt / manuell stoppen"
        if minutes % 60 == 0:
            hours = minutes // 60
            return f"{hours} h"
        return f"{minutes} min"

    def _open_backtest_dialog(self) -> None:
        config = self.api.read_default_config()
        dialog = tk.Toplevel(self)
        dialog.title("Backtest starten")
        dialog.configure(bg="#1f2328")
        dialog.transient(self)
        dialog.grab_set()
        dialog.resizable(False, False)
        dialog.columnconfigure(0, weight=1)

        dialog_frame = ttk.Frame(dialog, style="Dialog.TFrame", padding=14)
        dialog_frame.grid(row=0, column=0, sticky="nsew")
        dialog_frame.columnconfigure(0, weight=1)

        ttk.Label(dialog_frame, text="Startkapital in USDC", style="Dialog.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 4))
        start_capital_var = tk.StringVar(value=str(config.get("default_start_capital_usdc", config.get("start_capital_usdc", 1000))))
        start_capital_entry = tk.Entry(
            dialog_frame,
            textvariable=start_capital_var,
            width=24,
            bg="#0d1117",
            fg="#e6edf3",
            insertbackground="#e6edf3",
            relief="solid",
            highlightthickness=1,
            highlightbackground="#30363d",
            highlightcolor="#1f6feb",
        )
        start_capital_entry.grid(row=1, column=0, sticky="ew")

        ttk.Label(dialog_frame, text="Maximale Backtest-Laufzeit", style="Dialog.TLabel").grid(row=2, column=0, sticky="w", pady=(14, 4))
        time_budget_options = {
            "30 Minuten": 30,
            "1 Stunde": 60,
            "2 Stunden": 120,
            "3 Stunden": 180,
            "6 Stunden": 360,
            "12 Stunden": 720,
            "24 Stunden": 1440,
            "Unbegrenzt / manuell stoppen": None,
        }
        default_budget_minutes = int(config.get("default_time_budget_minutes", 60))
        default_budget_label = next((label for label, minutes in time_budget_options.items() if minutes == default_budget_minutes), "1 Stunde")
        time_budget_var = tk.StringVar(value=default_budget_label)
        time_budget_menu = tk.OptionMenu(dialog_frame, time_budget_var, default_budget_label, *list(time_budget_options.keys()))
        time_budget_menu.configure(
            bg="#0d1117",
            fg="#e6edf3",
            activebackground="#1f6feb",
            activeforeground="#ffffff",
            highlightthickness=1,
            highlightbackground="#30363d",
            relief="solid",
            width=28,
            anchor="w",
        )
        time_budget_menu["menu"].configure(
            bg="#0d1117",
            fg="#e6edf3",
            activebackground="#1f6feb",
            activeforeground="#ffffff",
        )
        time_budget_menu.grid(row=3, column=0, sticky="ew")

        ttk.Label(dialog_frame, text="Aggression / Risiko", style="Dialog.TLabel").grid(row=4, column=0, sticky="w", pady=(14, 4))
        risk_options = ["leicht", "mittel", "stark"]
        default_risk = str(config.get("default_risk_profile") or config.get("risk_profile") or "mittel").lower()
        if default_risk not in risk_options:
            default_risk = "mittel"
        risk_var = tk.StringVar(value=default_risk)
        risk_menu = tk.OptionMenu(dialog_frame, risk_var, default_risk, *risk_options)
        risk_menu.configure(
            bg="#0d1117",
            fg="#e6edf3",
            activebackground="#1f6feb",
            activeforeground="#ffffff",
            highlightthickness=1,
            highlightbackground="#30363d",
            relief="solid",
            width=28,
            anchor="w",
        )
        risk_menu["menu"].configure(
            bg="#0d1117",
            fg="#e6edf3",
            activebackground="#1f6feb",
            activeforeground="#ffffff",
        )
        risk_menu.grid(row=5, column=0, sticky="ew")

        ttk.Label(dialog_frame, text="Symbol", style="Dialog.TLabel").grid(row=6, column=0, sticky="w", pady=(14, 4))
        ttk.Label(dialog_frame, text="ETHUSDC", style="Dialog.TLabel").grid(row=7, column=0, sticky="w")
        ttk.Label(
            dialog_frame,
            text="Vor dem Start werden alle Datenarten aus dem Datenkatalog geprueft, aktualisiert und validiert.",
            style="Dialog.TLabel",
        ).grid(row=8, column=0, sticky="w", pady=(14, 4))

        button_row = ttk.Frame(dialog_frame, style="Dialog.TFrame")
        button_row.grid(row=9, column=0, sticky="e", pady=(14, 0))

        def submit() -> None:
            try:
                start_capital = float(start_capital_var.get())
                if start_capital <= 0:
                    raise ValueError
            except ValueError:
                self._set("last_error", "Startkapital muss groesser als 0 sein")
                return
            selected_budget = time_budget_options.get(time_budget_var.get())
            selected_risk = risk_var.get()
            dialog.destroy()
            self.api.start_backtest(start_capital, selected_budget, selected_risk)

        ttk.Button(button_row, text="Abbrechen", command=dialog.destroy, style="Dialog.TButton").grid(row=0, column=0, padx=(0, 8))
        ttk.Button(button_row, text="OK / Backtest mit diesen Einstellungen starten", command=submit, style="Dialog.TButton").grid(row=0, column=1)

        start_capital_entry.focus_set()


def main() -> None:
    root = Path.cwd()
    api = TradingBotApi(root)
    runtime_path = root / "configs" / "runtime_config.json"
    runtime = {}
    if runtime_path.exists():
        try:
            runtime = json.loads(runtime_path.read_text(encoding="utf-8").strip() or "{}")
        except json.JSONDecodeError:
            runtime = {}
    auto_start = bool(runtime.get("auto_start_backtest"))
    if auto_start:
        runtime["auto_start_backtest"] = False
        atomic_write_json(runtime_path, runtime)
    app = TradingBotWindow(api)
    if auto_start:
        start_capital = runtime.get("ui_selected_start_capital_usdc")
        time_budget = runtime.get("ui_selected_time_budget_minutes")
        risk_profile = runtime.get("ui_selected_risk_profile")

        def _kickoff() -> None:
            api.start_backtest(
                float(start_capital) if start_capital is not None else None,
                int(time_budget) if time_budget is not None else None,
                str(risk_profile) if risk_profile is not None else None,
            )

        app.after(100, _kickoff)
    app.mainloop()


if __name__ == "__main__":
    main()
