"""Fenêtre principale, barre latérale et état partagé de l'application Finance ENSI."""

from __future__ import annotations

from contextlib import contextmanager
import ctypes
import sys
from tkinter import messagebox
from typing import Dict, Iterator, Optional

import customtkinter as ctk

from core.models import (
    BuyVsRentResult,
    Currency,
    FormulaInfo,
    LoanComparisonResult,
    LoanSchedule,
    RefinancingResult,
)
from core.validators import format_currency
from ui import COLORS, configure_treeview_style
from ui.tab_annuities import AnnuitiesTab
from ui.tab_charts import ChartsTab
from ui.tab_decision import DecisionTab
from ui.tab_loans import LoansTab


class AppWindow(ctk.CTk):
    """Fenêtre principale CustomTkinter orchestrant les 4 onglets et l'état partagé."""

    def __init__(self) -> None:
        super().__init__()

        # Police par défaut équilibrée pour les champs, libellés, boutons et menus
        if "CTkFont" in ctk.ThemeManager.theme:
            ctk.ThemeManager.theme["CTkFont"]["family"] = "Segoe UI"
            ctk.ThemeManager.theme["CTkFont"]["size"] = 13

        self.title("Finance ENSI — Annuités & Emprunts Indivis")
        self.geometry("1360x840")
        self.minsize(1120, 700)

        # État global partagé
        self.currency: Currency = Currency.DT
        self.decimals_override: Optional[int] = None  # None => Auto (DT=3, EUR/USD=2)
        self.appearance_mode: str = "Light"

        self.active_schedule: Optional[LoanSchedule] = None
        self.active_comparison: Optional[LoanComparisonResult] = None
        self.active_refinancing: Optional[RefinancingResult] = None
        self.active_buy_vs_rent: Optional[BuyVsRentResult] = None
        self.active_comparison_kind: Optional[str] = None
        self.active_formula: Optional[FormulaInfo] = None

        configure_treeview_style(self, self.appearance_mode)

        self._nav_buttons: Dict[str, ctk.CTkButton] = {}
        self._mini_nav_buttons: Dict[str, ctk.CTkButton] = {}
        self._tabs: Dict[str, ctk.CTkFrame] = {}
        self._active_tab_key: str = ""
        self._sidebar_open: bool = True
        self._in_atomic_redraw: bool = False

        self._build_layout()
        self.bind("<Control-b>", lambda _e: self.toggle_sidebar())
        self.select_tab("annuities")

    # ------------------------------------------------------------------
    # Construction de l'interface globale
    # ------------------------------------------------------------------

    def _build_layout(self) -> None:
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Barre latérale gauche déployée (ancrée côte à côte avec le contenu principal)
        self._sidebar = ctk.CTkFrame(
            self,
            width=272,
            corner_radius=0,
            fg_color=COLORS["bg_sidebar"],
        )
        self._sidebar.grid(row=0, column=0, sticky="nsew")
        self._sidebar.grid_propagate(False)
        self._sidebar.grid_columnconfigure(0, weight=1)
        self._sidebar.grid_rowconfigure(6, weight=1)
        sidebar = self._sidebar

        # Rail compact affiché uniquement lorsque la barre latérale est fermée
        self._collapsed_bar = ctk.CTkFrame(
            self,
            width=48,
            corner_radius=0,
            fg_color=COLORS["bg_sidebar"],
        )
        self._collapsed_bar.grid(row=0, column=0, sticky="nsew")
        self._collapsed_bar.grid_propagate(False)
        self._collapsed_bar.grid_columnconfigure(0, weight=1)
        self._collapsed_bar.grid_remove()

        ctk.CTkButton(
            self._collapsed_bar,
            text="☰",
            width=36,
            height=36,
            corner_radius=8,
            font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"),
            fg_color="#162D4A",
            text_color="#FFFFFF",
            hover_color="#2B547E",
            command=self.toggle_sidebar,
        ).grid(row=0, column=0, padx=6, pady=(16, 12))

        ctk.CTkFrame(self._collapsed_bar, height=1, fg_color="#33537A").grid(
            row=1, column=0, sticky="ew", padx=8, pady=(0, 10)
        )

        # Identité / En-tête + bouton fermer la barre latérale
        brand_frame = ctk.CTkFrame(sidebar, fg_color="transparent")
        brand_frame.grid(row=0, column=0, sticky="ew", padx=14, pady=(18, 12))
        brand_frame.grid_columnconfigure(0, weight=1)

        title_row = ctk.CTkFrame(brand_frame, fg_color="transparent")
        title_row.grid(row=0, column=0, sticky="ew")
        title_row.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            title_row,
            text="Finance ENSI",
            font=ctk.CTkFont(family="Segoe UI", size=23, weight="bold"),
            text_color="#FFFFFF",
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkButton(
            title_row,
            text="◀",
            width=32,
            height=32,
            corner_radius=6,
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            fg_color="#162D4A",
            text_color="#CBD5E1",
            hover_color="#2B547E",
            command=self.toggle_sidebar,
        ).grid(row=0, column=1, sticky="e")

        ctk.CTkLabel(
            brand_frame,
            text="Annuités & Emprunts Indivis",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            text_color="#CBD5E1",
            anchor="w",
        ).grid(row=1, column=0, sticky="w", pady=(2, 0))

        # Séparateur
        ctk.CTkFrame(sidebar, height=1, fg_color="#33537A").grid(
            row=1, column=0, sticky="ew", padx=16, pady=(0, 12)
        )

        # Navigation (4 onglets principaux)
        nav_items = [
            ("annuities", "1. Annuités & Taux"),
            ("loans", "2. Emprunts Indivis"),
            ("decision", "3. Aide à la Décision"),
            ("charts", "4. Graphiques & Formules"),
        ]
        for idx, (key, label) in enumerate(nav_items, start=2):
            btn = ctk.CTkButton(
                sidebar,
                text=label,
                anchor="w",
                height=44,
                corner_radius=8,
                font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"),
                fg_color="transparent",
                text_color="#E2E8F0",
                hover_color="#2B547E",
                command=lambda k=key: self.select_tab(k),
            )
            btn.grid(row=idx, column=0, sticky="ew", padx=12, pady=4)
            self._nav_buttons[key] = btn

            mini_btn = ctk.CTkButton(
                self._collapsed_bar,
                text=str(idx - 1),
                width=36,
                height=38,
                corner_radius=8,
                font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
                fg_color="transparent",
                text_color="#E2E8F0",
                hover_color="#2B547E",
                command=lambda k=key: self.select_tab(k),
            )
            mini_btn.grid(row=idx, column=0, padx=6, pady=4)
            self._mini_nav_buttons[key] = mini_btn

        # Carte de synthèse du scénario actif dans la barre latérale
        self._active_card = ctk.CTkFrame(
            sidebar,
            fg_color="#162D4A",
            corner_radius=10,
            border_width=1,
            border_color="#33537A",
        )
        self._active_card.grid(row=7, column=0, sticky="ew", padx=12, pady=(8, 10))

        ctk.CTkLabel(
            self._active_card,
            text="SCÉNARIO ACTIF",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            text_color="#93C5FD",
            anchor="w",
        ).pack(fill="x", padx=12, pady=(10, 4))

        self._active_summary_lbl = ctk.CTkLabel(
            self._active_card,
            text="Aucun emprunt calculé.\nUtilisez l'onglet 2 ou un preset TD.",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            text_color="#E2E8F0",
            justify="left",
            anchor="w",
            wraplength=220,
        )
        self._active_summary_lbl.pack(fill="x", padx=12, pady=(0, 10))

        # Paramètres globaux (Devise, Décimales, Thème)
        settings_frame = ctk.CTkFrame(
            sidebar,
            fg_color="#162D4A",
            corner_radius=10,
            border_width=1,
            border_color="#33537A",
        )
        settings_frame.grid(row=8, column=0, sticky="ew", padx=12, pady=(0, 14))

        ctk.CTkLabel(
            settings_frame,
            text="PARAMÈTRES D'AFFICHAGE",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            text_color="#93C5FD",
            anchor="w",
        ).pack(fill="x", padx=12, pady=(10, 6))

        # Devise
        row_curr = ctk.CTkFrame(settings_frame, fg_color="transparent")
        row_curr.pack(fill="x", padx=12, pady=4)
        ctk.CTkLabel(
            row_curr,
            text="Devise :",
            font=ctk.CTkFont(family="Segoe UI", size=14),
            text_color="#E2E8F0",
        ).pack(side="left")
        self._currency_var = ctk.StringVar(value=Currency.DT.value)
        ctk.CTkOptionMenu(
            row_curr,
            values=[Currency.DT.value, Currency.EUR.value, Currency.USD.value],
            variable=self._currency_var,
            width=105,
            height=32,
            font=ctk.CTkFont(family="Segoe UI", size=15),
            command=self._on_currency_select,
        ).pack(side="right")

        # Décimales
        row_dec = ctk.CTkFrame(settings_frame, fg_color="transparent")
        row_dec.pack(fill="x", padx=12, pady=4)
        ctk.CTkLabel(
            row_dec,
            text="Décimales :",
            font=ctk.CTkFont(family="Segoe UI", size=14),
            text_color="#E2E8F0",
        ).pack(side="left")
        self._decimals_var = ctk.StringVar(value="Auto")
        ctk.CTkOptionMenu(
            row_dec,
            values=["Auto", "2", "3", "4"],
            variable=self._decimals_var,
            width=105,
            height=32,
            font=ctk.CTkFont(family="Segoe UI", size=15),
            command=self._on_decimals_select,
        ).pack(side="right")

        # Thème
        row_theme = ctk.CTkFrame(settings_frame, fg_color="transparent")
        row_theme.pack(fill="x", padx=12, pady=(4, 12))
        ctk.CTkLabel(
            row_theme,
            text="Thème :",
            font=ctk.CTkFont(family="Segoe UI", size=14),
            text_color="#E2E8F0",
        ).pack(side="left")
        self._theme_var = ctk.StringVar(value="Clair")
        ctk.CTkOptionMenu(
            row_theme,
            values=["Clair", "Sombre"],
            variable=self._theme_var,
            width=105,
            height=32,
            font=ctk.CTkFont(family="Segoe UI", size=15),
            command=self._on_theme_select,
        ).pack(side="right")

        # Conteneur principal des onglets
        self._content_container = ctk.CTkFrame(
            self,
            corner_radius=0,
            fg_color=COLORS["bg_main"],
        )
        self._content_container.grid(row=0, column=1, sticky="nsew")
        self._content_container.grid_rowconfigure(0, weight=1)
        self._content_container.grid_rowconfigure(1, weight=0)
        self._content_container.grid_columnconfigure(0, weight=1)

        # Instanciation des 4 onglets (tab_charts en premier pour être prêt à recevoir les formules)
        self.tab_charts = ChartsTab(self._content_container, self)
        self.tab_annuities = AnnuitiesTab(self._content_container, self)
        self.tab_loans = LoansTab(self._content_container, self)
        self.tab_decision = DecisionTab(self._content_container, self)

        self._tabs = {
            "annuities": self.tab_annuities,
            "loans": self.tab_loans,
            "decision": self.tab_decision,
            "charts": self.tab_charts,
        }
        for tab in self._tabs.values():
            tab.grid(row=0, column=0, sticky="nsew")
            tab.grid_remove()

        # Pied de page discret intégré tout en bas de la zone principale (sans couper la barre latérale)
        footer = ctk.CTkFrame(
            self._content_container,
            height=28,
            corner_radius=0,
            fg_color=COLORS["bg_card"],
            border_width=1,
            border_color=COLORS["border"],
        )
        footer.grid(row=1, column=0, sticky="ew")
        footer.grid_propagate(False)
        footer.grid_columnconfigure(0, weight=1)
        footer.grid_rowconfigure(0, weight=1)

        ctk.CTkLabel(
            footer,
            text="made by Mohamed Aziz Maatoug, II1-B 2026/2027",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color=COLORS["text_secondary"],
            anchor="center",
        ).grid(row=0, column=0, sticky="ew", padx=12)

    # ------------------------------------------------------------------
    # Navigation & paramètres globaux
    # ------------------------------------------------------------------

    @contextmanager
    def _atomic_redraw(self) -> Iterator[None]:
        """Gèle le rafraîchissement Win32 pendant tout le recalcul puis repeint en une seule passe propre."""
        if self._in_atomic_redraw:
            yield
            return
        self._in_atomic_redraw = True
        hwnd = 0
        if sys.platform == "win32" and self.winfo_ismapped():
            try:
                hwnd = int(ctypes.windll.user32.GetParent(self.winfo_id()))
                if hwnd:
                    ctypes.windll.user32.SendMessageW(hwnd, 0x000B, 0, 0)  # WM_SETREDRAW = False
            except Exception:
                hwnd = 0
        try:
            yield
            if hwnd:
                self.update()
        finally:
            if hwnd:
                try:
                    ctypes.windll.user32.SendMessageW(hwnd, 0x000B, 1, 0)  # WM_SETREDRAW = True
                    # RDW_INVALIDATE | RDW_ALLCHILDREN | RDW_UPDATENOW
                    ctypes.windll.user32.RedrawWindow(hwnd, None, None, 0x0001 | 0x0080 | 0x0100)
                except Exception:
                    pass
            self._in_atomic_redraw = False

    def toggle_sidebar(self) -> None:
        """Ouvre ou réduit la barre latérale ancrée en déplaçant toute la page en une seule passe propre (Ctrl+B)."""
        with self._atomic_redraw():
            if self._sidebar_open:
                self._sidebar.grid_remove()
                self._collapsed_bar.grid(row=0, column=0, sticky="nsew")
                self._sidebar_open = False
            else:
                self._collapsed_bar.grid_remove()
                self._sidebar.grid(row=0, column=0, sticky="nsew")
                self._sidebar_open = True

    def select_tab(self, tab_key: str) -> None:
        if tab_key not in self._tabs:
            return
        self._active_tab_key = tab_key
        for key, btn in self._nav_buttons.items():
            if key == tab_key:
                btn.configure(fg_color="#2563EB", text_color="#FFFFFF")
            else:
                btn.configure(fg_color="transparent", text_color="#E2E8F0")
        for key, btn in self._mini_nav_buttons.items():
            if key == tab_key:
                btn.configure(fg_color="#2563EB", text_color="#FFFFFF")
            else:
                btn.configure(fg_color="transparent", text_color="#E2E8F0")
        with self._atomic_redraw():
            for key, tab in self._tabs.items():
                if key == tab_key:
                    tab.grid(row=0, column=0, sticky="nsew")
                else:
                    tab.grid_remove()
        if tab_key == "charts":
            self.tab_charts.refresh()

    def _on_currency_select(self, value: str) -> None:
        self.currency = Currency(value)
        self._update_sidebar_summary()
        self._notify_currency_changed()

    def _on_decimals_select(self, value: str) -> None:
        self.decimals_override = None if value == "Auto" else int(value)
        self._update_sidebar_summary()
        self._notify_currency_changed()

    def _on_theme_select(self, value: str) -> None:
        self.appearance_mode = "Dark" if value == "Sombre" else "Light"
        ctk.set_appearance_mode(self.appearance_mode)
        configure_treeview_style(self, self.appearance_mode)
        for tab in self._tabs.values():
            if hasattr(tab, "on_theme_changed"):
                tab.on_theme_changed(self.appearance_mode)

    def _notify_currency_changed(self) -> None:
        for tab in self._tabs.values():
            if hasattr(tab, "on_currency_changed"):
                tab.on_currency_changed()

    # ------------------------------------------------------------------
    # Helpers de formatage & notifications partagées
    # ------------------------------------------------------------------

    def get_currency(self) -> Currency:
        return self.currency

    def get_decimals(self) -> int:
        if self.decimals_override is not None:
            return self.decimals_override
        return self.currency.default_decimals

    def fmt_money(self, amount: float, include_symbol: bool = True) -> str:
        return format_currency(
            amount,
            self.currency,
            self.get_decimals(),
            include_symbol=include_symbol,
        )

    def show_error(self, title: str, message: str) -> None:
        messagebox.showerror(title, message, parent=self)

    def show_info(self, title: str, message: str) -> None:
        messagebox.showinfo(title, message, parent=self)

    # ------------------------------------------------------------------
    # Synchronisation de l'état partagé vers l'Onglet 4 (Graphiques)
    # ------------------------------------------------------------------

    def set_active_schedule(
        self,
        schedule: LoanSchedule,
        formula: Optional[FormulaInfo] = None,
    ) -> None:
        self.active_schedule = schedule
        self.active_formula = formula or schedule.formula_info
        self._update_sidebar_summary()
        self.tab_charts.refresh(preferred_chart="combined")

    def set_active_comparison(self, result: LoanComparisonResult) -> None:
        self.active_comparison = result
        self.active_comparison_kind = "offers"
        self.active_formula = result.formula_info
        if result.items:
            best_item = next((i for i in result.items if i.is_best), result.items[0])
            self.active_schedule = best_item.schedule
            self._update_sidebar_summary()
        self.tab_charts.refresh(preferred_chart="comparison")

    def set_active_refinancing(self, result: RefinancingResult) -> None:
        self.active_refinancing = result
        self.active_comparison_kind = "refinancing"
        self.active_schedule = result.new_schedule
        self.active_formula = result.formula_info
        self._update_sidebar_summary()
        self.tab_charts.refresh(preferred_chart="comparison")

    def set_active_buy_vs_rent(self, result: BuyVsRentResult) -> None:
        self.active_buy_vs_rent = result
        self.active_comparison_kind = "buy_vs_rent"
        self.active_formula = result.formula_info
        self.tab_charts.refresh(preferred_chart="comparison")

    def set_active_formula(self, formula: Optional[FormulaInfo]) -> None:
        if formula is not None:
            self.active_formula = formula
            if hasattr(self, "tab_charts") and self.tab_charts is not None:
                self.tab_charts.update_formula_panel(formula)

    def _update_sidebar_summary(self) -> None:
        if self.active_schedule is None:
            self._active_summary_lbl.configure(
                text="Aucun emprunt calculé.\nUtilisez l'onglet 2 ou un preset TD."
            )
            return
        sched = self.active_schedule
        title = sched.label if sched.label else sched.mode.label_fr
        summary = (
            f"{title}\n"
            f"C₀ : {self.fmt_money(sched.principal)}\n"
            f"n : {sched.periods}  |  i : {sched.periodic_rate * 100:.3f} %\n"
            f"Intérêts : {self.fmt_money(sched.total_interest)}"
        )
        self._active_summary_lbl.configure(text=summary)
