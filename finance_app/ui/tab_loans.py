"""Onglet 2 : Emprunts Indivis (6 modes), Tableau d'Amortissement Treeview, Filtre, Inspecteur & Exports."""

from __future__ import annotations

from tkinter import filedialog, ttk
from typing import TYPE_CHECKING, Dict, List, Optional

import customtkinter as ctk

from core.exporter import export_schedule_to_excel, export_schedule_to_pdf
from core.loan_engine import build_loan_schedule, filter_schedule_rows, inspect_period
from core.models import LoanMode, LoanSchedule, Periodicity, RateConvention, RateTier
from core.validators import (
    format_rate,
    parse_float,
    parse_int,
    parse_period_filter,
    parse_rate_percent,
)
from ui import COLORS, LatexFormulaWidget, apply_treeview_row_tags, make_kpi_card

if TYPE_CHECKING:
    from ui.app_window import AppWindow


_MODE_MAP: Dict[str, LoanMode] = {m.label_fr: m for m in LoanMode}
_PERIODICITY_MAP: Dict[str, Periodicity] = {p.label_fr: p for p in Periodicity}
_CONVENTION_MAP: Dict[str, RateConvention] = {c.label_fr: c for c in RateConvention}

_TD05_PRESETS: Dict[str, Dict[str, object]] = {
    "TD05 Ex 1 — Annuités géométriques (C₀=70 442.91, n=24, i=3%, t=5%)": {
        "mode": LoanMode.GEOMETRIC_ANNUITY.label_fr,
        "principal": "70442.910",
        "periods": "24",
        "periodicity": Periodicity.ANNUAL.label_fr,
        "convention": RateConvention.EQUIVALENT.label_fr,
        "rate_input": "Taux périodique direct",
        "rate": "3",
        "growth": "5",
        "filter": "",
        "label": "TD05 Ex 1 — Annuités géométriques",
    },
    "TD05 Ex 3 — Taux variables par paliers (C₀=110 410, 4@8%, 4@9%, 4@10%)": {
        "mode": LoanMode.STEP_RATE.label_fr,
        "principal": "110410",
        "periods": "12",
        "periodicity": Periodicity.ANNUAL.label_fr,
        "convention": RateConvention.EQUIVALENT.label_fr,
        "rate_input": "Taux périodique direct",
        "rate": "8",
        "tiers": [(4, 8.0), (4, 9.0), (4, 10.0)],
        "row_by_step": False,
        "filter": "",
        "label": "TD05 Ex 3 — Taux variables par paliers",
    },
    "TD05 Ex 4 (Org 1) — Annuités constantes annuel (C₀=60 000, n=8, 8%)": {
        "mode": LoanMode.CONSTANT_ANNUITY.label_fr,
        "principal": "60000",
        "periods": "8",
        "periodicity": Periodicity.ANNUAL.label_fr,
        "convention": RateConvention.EQUIVALENT.label_fr,
        "rate_input": "Taux annuel converti",
        "rate": "8",
        "filter": "",
        "label": "TD05 Ex 4 — Organisme 1 (annuel)",
    },
    "TD05 Ex 4 (Org 2) — Annuités constantes biennal (C₀=60 000, n=4, 8% annuel)": {
        "mode": LoanMode.CONSTANT_ANNUITY.label_fr,
        "principal": "60000",
        "periods": "4",
        "periodicity": Periodicity.BIENNIAL.label_fr,
        "convention": RateConvention.EQUIVALENT.label_fr,
        "rate_input": "Taux annuel converti",
        "rate": "8",
        "filter": "",
        "label": "TD05 Ex 4 — Organisme 2 (biennal)",
    },
    "CH04 Ex. Géom. — Amortissements géométriques (C₀=2 442 040, n=5, i=5%, k=10%)": {
        "mode": LoanMode.GEOMETRIC_AMORTIZATION.label_fr,
        "principal": "2442040",
        "periods": "5",
        "periodicity": Periodicity.ANNUAL.label_fr,
        "convention": RateConvention.EQUIVALENT.label_fr,
        "rate_input": "Taux périodique direct",
        "rate": "5",
        "growth": "10",
        "filter": "",
        "label": "CH04 — Amortissements géométriques",
    },
    "TD05 Ex 5 (Initial) — Annuités constantes (C₀=100 000, n=12, i=13.2%)": {
        "mode": LoanMode.CONSTANT_ANNUITY.label_fr,
        "principal": "100000",
        "periods": "12",
        "periodicity": Periodicity.ANNUAL.label_fr,
        "convention": RateConvention.EQUIVALENT.label_fr,
        "rate_input": "Taux périodique direct",
        "rate": "13.2",
        "filter": "",
        "label": "TD05 Ex 5 — Emprunt initial",
    },
    "Cours — Remboursement In Fine (C₀=50 000, n=5, i=6%)": {
        "mode": LoanMode.IN_FINE.label_fr,
        "principal": "50000",
        "periods": "5",
        "periodicity": Periodicity.ANNUAL.label_fr,
        "convention": RateConvention.EQUIVALENT.label_fr,
        "rate_input": "Taux périodique direct",
        "rate": "6",
        "filter": "",
        "label": "Exemple In Fine",
    },
    "Cours — Amortissements constants amo (C₀=50 000, n=5, i=6%)": {
        "mode": LoanMode.CONSTANT_AMORTIZATION.label_fr,
        "principal": "50000",
        "periods": "5",
        "periodicity": Periodicity.ANNUAL.label_fr,
        "convention": RateConvention.EQUIVALENT.label_fr,
        "rate_input": "Taux périodique direct",
        "rate": "6",
        "filter": "",
        "label": "Exemple Amortissements constants",
    },
}


class LoansTab(ctk.CTkFrame):
    """Onglet 2 : Emprunts indivis (6 modes), Treeview, filtre, inspecteur et exports."""

    def __init__(self, parent: ctk.CTkBaseClass, app: AppWindow) -> None:
        super().__init__(parent, fg_color=COLORS["bg_main"], corner_radius=0)
        self.app = app

        self._schedule: Optional[LoanSchedule] = None
        self._active_filter_periods: Optional[List[int]] = None
        self._current_label: str = ""
        self._tiers_data: List[tuple] = [(4, 8.0), (4, 9.0), (4, 10.0)]

        self._build_ui()
        self._update_mode_fields()

    # ------------------------------------------------------------------
    # Construction de l'interface
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(5, weight=1)

        # En-tête + Preset TD05
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=20, pady=(14, 6))
        header.grid_columnconfigure(0, weight=0)
        header.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            header,
            text="Emprunts Indivis & Tableaux d'Amortissement",
            font=ctk.CTkFont(family="Segoe UI", size=20, weight="bold"),
            text_color=COLORS["text_primary"],
            anchor="w",
        ).grid(row=0, column=0, sticky="w", padx=(0, 12))

        preset_box = ctk.CTkFrame(
            header,
            fg_color=COLORS["bg_card"],
            corner_radius=8,
            border_width=1,
            border_color=COLORS["border"],
        )
        preset_box.grid(row=0, column=1, sticky="ew")
        preset_box.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            preset_box,
            text="Exemple TD :",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            text_color=COLORS["text_primary"],
        ).grid(row=0, column=0, padx=(10, 6), pady=6)

        self._preset_var = ctk.StringVar(value=list(_TD05_PRESETS.keys())[0])
        ctk.CTkOptionMenu(
            preset_box,
            values=list(_TD05_PRESETS.keys()),
            variable=self._preset_var,
            dynamic_resizing=False,
            width=260,
            height=28,
        ).grid(row=0, column=1, padx=4, pady=6, sticky="ew")

        ctk.CTkButton(
            preset_box,
            text="Charger & Calculer",
            width=145,
            height=28,
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            command=self._load_preset,
        ).grid(row=0, column=2, padx=(4, 8), pady=6)

        # Carte de paramètres d'emprunt
        form_card = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            corner_radius=10,
            border_width=1,
            border_color=COLORS["border"],
        )
        form_card.grid(row=1, column=0, sticky="ew", padx=20, pady=(4, 8))
        for col in range(6):
            form_card.grid_columnconfigure(col, weight=1)

        # Ligne 1 : Mode, Capital C_0, Durée n, Périodicité
        ctk.CTkLabel(form_card, text="Mode d'amortissement :", anchor="w").grid(
            row=0, column=0, columnspan=2, padx=(14, 6), pady=(10, 2), sticky="w"
        )
        self._mode_var = ctk.StringVar(value=LoanMode.CONSTANT_ANNUITY.label_fr)
        ctk.CTkOptionMenu(
            form_card,
            values=list(_MODE_MAP.keys()),
            variable=self._mode_var,
            command=lambda _: self._update_mode_fields(),
        ).grid(row=1, column=0, columnspan=2, padx=(14, 6), pady=(0, 8), sticky="ew")

        ctk.CTkLabel(form_card, text="Capital emprunté C₀ :", anchor="w").grid(
            row=0, column=2, padx=6, pady=(10, 2), sticky="w"
        )
        self._principal_entry = ctk.CTkEntry(form_card, placeholder_text="ex. 60000")
        self._principal_entry.insert(0, "60000")
        self._principal_entry.grid(row=1, column=2, padx=6, pady=(0, 8), sticky="ew")

        ctk.CTkLabel(form_card, text="Durée n (périodes) :", anchor="w").grid(
            row=0, column=3, padx=6, pady=(10, 2), sticky="w"
        )
        self._periods_entry = ctk.CTkEntry(form_card, placeholder_text="ex. 8")
        self._periods_entry.insert(0, "8")
        self._periods_entry.grid(row=1, column=3, padx=6, pady=(0, 8), sticky="ew")

        ctk.CTkLabel(form_card, text="Périodicité :", anchor="w").grid(
            row=0, column=4, padx=6, pady=(10, 2), sticky="w"
        )
        self._per_var = ctk.StringVar(value=Periodicity.ANNUAL.label_fr)
        ctk.CTkOptionMenu(
            form_card,
            values=list(_PERIODICITY_MAP.keys()),
            variable=self._per_var,
        ).grid(row=1, column=4, padx=6, pady=(0, 8), sticky="ew")

        ctk.CTkLabel(form_card, text="Convention de taux :", anchor="w").grid(
            row=0, column=5, padx=(6, 14), pady=(10, 2), sticky="w"
        )
        self._conv_var = ctk.StringVar(value=RateConvention.EQUIVALENT.label_fr)
        ctk.CTkOptionMenu(
            form_card,
            values=list(_CONVENTION_MAP.keys()),
            variable=self._conv_var,
        ).grid(row=1, column=5, padx=(6, 14), pady=(0, 8), sticky="ew")

        # Ligne 2 : Saisie taux, Valeur taux, Paramètre spécifique (t/k) + Boutons d'action
        ctk.CTkLabel(form_card, text="Type de taux saisi :", anchor="w").grid(
            row=2, column=0, padx=(14, 6), pady=(2, 2), sticky="w"
        )
        self._rate_type_var = ctk.StringVar(value="Taux périodique direct")
        self._rate_type_menu = ctk.CTkOptionMenu(
            form_card,
            values=["Taux périodique direct", "Taux annuel converti"],
            variable=self._rate_type_var,
        )
        self._rate_type_menu.grid(row=3, column=0, padx=(14, 6), pady=(0, 10), sticky="ew")

        ctk.CTkLabel(form_card, text="Taux d'intérêt (%) :", anchor="w").grid(
            row=2, column=1, padx=6, pady=(2, 2), sticky="w"
        )
        self._rate_entry = ctk.CTkEntry(form_card, placeholder_text="ex. 8")
        self._rate_entry.insert(0, "8")
        self._rate_entry.grid(row=3, column=1, padx=6, pady=(0, 10), sticky="ew")

        self._growth_lbl = ctk.CTkLabel(form_card, text="Taux de progression t / k (%) :", anchor="w")
        self._growth_lbl.grid(row=2, column=2, padx=6, pady=(2, 2), sticky="w")
        self._growth_entry = ctk.CTkEntry(form_card, placeholder_text="ex. 5")
        self._growth_entry.insert(0, "5")
        self._growth_entry.grid(row=3, column=2, padx=6, pady=(0, 10), sticky="ew")

        # Boutons Calculer / Excel / PDF
        ctk.CTkButton(
            form_card,
            text="Calculer le tableau",
            height=34,
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            command=self._calculate_schedule,
        ).grid(row=3, column=3, padx=6, pady=(0, 10), sticky="ew")

        ctk.CTkButton(
            form_card,
            text="Exporter Excel",
            height=34,
            fg_color="#15803D",
            hover_color="#166534",
            command=self._export_excel,
        ).grid(row=3, column=4, padx=6, pady=(0, 10), sticky="ew")

        ctk.CTkButton(
            form_card,
            text="Exporter PDF",
            height=34,
            fg_color="#B91C1C",
            hover_color="#991B1B",
            command=self._export_pdf,
        ).grid(row=3, column=5, padx=(6, 14), pady=(0, 10), sticky="ew")

        # Sous-panneau dynamique pour le Mode 6 (Paliers de taux)
        self._tiers_frame = ctk.CTkFrame(
            form_card,
            fg_color=COLORS["bg_card_alt"],
            corner_radius=8,
            border_width=1,
            border_color=COLORS["border"],
        )
        self._tiers_frame.grid(row=4, column=0, columnspan=6, padx=14, pady=(0, 10), sticky="ew")
        self._tiers_frame.grid_columnconfigure(4, weight=1)

        ctk.CTkLabel(
            self._tiers_frame,
            text="Paliers de taux (Mode 6) :",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
        ).grid(row=0, column=0, padx=(10, 6), pady=8, sticky="w")

        self._tier_n_entry = ctk.CTkEntry(self._tiers_frame, width=80, placeholder_text="Durée nⱼ")
        self._tier_n_entry.grid(row=0, column=1, padx=4, pady=8)

        self._tier_r_entry = ctk.CTkEntry(self._tiers_frame, width=90, placeholder_text="Taux iⱼ %")
        self._tier_r_entry.grid(row=0, column=2, padx=4, pady=8)

        ctk.CTkButton(
            self._tiers_frame, text="+ Ajouter palier", width=115, height=28, command=self._add_tier
        ).grid(row=0, column=3, padx=4, pady=8)

        self._tiers_summary_lbl = ctk.CTkLabel(
            self._tiers_frame,
            text="",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            anchor="w",
            wraplength=360,
        )
        self._tiers_summary_lbl.grid(row=0, column=4, padx=8, pady=8, sticky="ew")

        ctk.CTkButton(
            self._tiers_frame,
            text="Retirer dernier",
            width=105,
            height=28,
            fg_color="#64748B",
            hover_color="#475569",
            command=self._pop_tier,
        ).grid(row=0, column=5, padx=4, pady=8)

        self._row_by_step_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            self._tiers_frame,
            text="Appliquer les taux par palier ligne par ligne",
            variable=self._row_by_step_var,
            font=ctk.CTkFont(family="Segoe UI", size=13),
            command=self._on_step_mode_toggle,
        ).grid(row=1, column=0, columnspan=6, padx=10, pady=(0, 8), sticky="w")
        self._refresh_tiers_label()

        # Barre de cartes KPI
        kpi_bar = ctk.CTkFrame(self, fg_color="transparent")
        kpi_bar.grid(row=2, column=0, sticky="ew", padx=20, pady=(0, 6))
        for col in range(5):
            kpi_bar.grid_columnconfigure(col, weight=1)

        c1, self._kpi_c0 = make_kpi_card(kpi_bar, "Capital emprunté (C₀)", "—")
        c1.grid(row=0, column=0, padx=(0, 6), sticky="ew")
        c2, self._kpi_rate = make_kpi_card(kpi_bar, "Taux périodique / effectif", "—")
        c2.grid(row=0, column=1, padx=4, sticky="ew")
        c3, self._kpi_annuity = make_kpi_card(kpi_bar, "Annuité (a ou a₁ → aₙ)", "—", accent=True)
        c3.grid(row=0, column=2, padx=4, sticky="ew")
        c4, self._kpi_interest = make_kpi_card(kpi_bar, "Total des intérêts (Σ Iₚ)", "—")
        c4.grid(row=0, column=3, padx=4, sticky="ew")
        c5, self._kpi_total = make_kpi_card(kpi_bar, "Coût total remboursé (Σ aₚ)", "—", accent=True)
        c5.grid(row=0, column=4, padx=(6, 0), sticky="ew")

        # Formule LaTeX du mode d'emprunt actif
        self._loan_formula_widget = LatexFormulaWidget(
            self,
            height=86,
            fontsize=20,
            appearance_mode=self.app.appearance_mode,
            placeholder="Calculez un tableau d'amortissement pour afficher la formule LaTeX du cours.",
        )
        self._loan_formula_widget.grid(row=3, column=0, sticky="ew", padx=20, pady=(0, 6))

        # Bannière d'avertissement éventuel + barre Filtre & Inspecteur de période
        tools_row = ctk.CTkFrame(self, fg_color="transparent")
        tools_row.grid(row=4, column=0, sticky="ew", padx=20, pady=(0, 6))
        tools_row.grid_columnconfigure(0, weight=1)
        tools_row.grid_columnconfigure(1, weight=1)

        # Filtre de périodes
        filter_card = ctk.CTkFrame(
            tools_row,
            fg_color=COLORS["bg_card"],
            corner_radius=8,
            border_width=1,
            border_color=COLORS["border"],
        )
        filter_card.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        filter_card.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            filter_card,
            text="Filtre lignes :",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
        ).grid(row=0, column=0, padx=(10, 6), pady=8)

        self._filter_entry = ctk.CTkEntry(
            filter_card, placeholder_text="ex. 1, 18, 19, 24 ou 1-5", height=28
        )
        self._filter_entry.grid(row=0, column=1, padx=4, pady=8, sticky="ew")

        ctk.CTkButton(
            filter_card, text="Filtrer", width=75, height=28, command=self._apply_filter
        ).grid(row=0, column=2, padx=4, pady=8)

        ctk.CTkButton(
            filter_card,
            text="Tout",
            width=60,
            height=28,
            fg_color="#64748B",
            hover_color="#475569",
            command=self._clear_filter,
        ).grid(row=0, column=3, padx=(2, 10), pady=8)

        # Inspecteur de période p
        insp_card = ctk.CTkFrame(
            tools_row,
            fg_color=COLORS["bg_card"],
            corner_radius=8,
            border_width=1,
            border_color=COLORS["border"],
        )
        insp_card.grid(row=0, column=1, sticky="ew", padx=(6, 0))
        insp_card.grid_columnconfigure(3, weight=1)

        ctk.CTkLabel(
            insp_card,
            text="Inspecteur p :",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
        ).grid(row=0, column=0, padx=(10, 4), pady=8)

        self._insp_entry = ctk.CTkEntry(insp_card, width=60, placeholder_text="p", height=28)
        self._insp_entry.grid(row=0, column=1, padx=4, pady=8)

        ctk.CTkButton(
            insp_card, text="Inspecter", width=85, height=28, command=self._inspect_period_action
        ).grid(row=0, column=2, padx=4, pady=8)

        self._insp_result_lbl = ctk.CTkLabel(
            insp_card,
            text="Cliquez sur une ligne ou saisissez p pour voir Rₚ et C₀ - Rₚ.",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            text_color=COLORS["text_secondary"],
            anchor="w",
        )
        self._insp_result_lbl.grid(row=0, column=3, padx=(6, 10), pady=8, sticky="ew")

        # Bannière warning (cachée par défaut)
        self._warning_lbl = ctk.CTkLabel(
            tools_row,
            text="",
            fg_color=COLORS["warning_bg"],
            text_color=COLORS["warning"],
            corner_radius=6,
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            anchor="w",
            padx=12,
            pady=6,
        )

        # Tableau d'amortissement Treeview
        table_card = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            corner_radius=10,
            border_width=1,
            border_color=COLORS["border"],
        )
        table_card.grid(row=5, column=0, sticky="nsew", padx=20, pady=(0, 14))
        table_card.grid_columnconfigure(0, weight=1)
        table_card.grid_rowconfigure(0, weight=1)

        cols = ("p", "crd", "interest", "amort", "annuity", "rate")
        self._tree = ttk.Treeview(
            table_card, columns=cols, show="headings", style="Finance.Treeview", selectmode="browse"
        )
        self._tree.heading("p", text="p")
        self._tree.heading("crd", text="Cₚ₋₁ (CRD début)")
        self._tree.heading("interest", text="Iₚ")
        self._tree.heading("amort", text="mₚ")
        self._tree.heading("annuity", text="aₚ")
        self._tree.heading("rate", text="Taux appliqué")

        self._tree.column("p", width=85, anchor="center", stretch=False)
        self._tree.column("crd", width=225, anchor="e")
        self._tree.column("interest", width=195, anchor="e")
        self._tree.column("amort", width=195, anchor="e")
        self._tree.column("annuity", width=195, anchor="e")
        self._tree.column("rate", width=130, anchor="e")

        vsb = ttk.Scrollbar(table_card, orient="vertical", command=self._tree.yview)
        hsb = ttk.Scrollbar(table_card, orient="horizontal", command=self._tree.xview)
        self._tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self._tree.grid(row=0, column=0, sticky="nsew", padx=(10, 0), pady=(10, 0))
        vsb.grid(row=0, column=1, sticky="ns", padx=(0, 10), pady=(10, 0))
        hsb.grid(row=1, column=0, sticky="ew", padx=(10, 0), pady=(0, 8))

        self._tree.bind("<<TreeviewSelect>>", self._on_tree_row_select)
        apply_treeview_row_tags(self._tree, self.app.appearance_mode)

    # ------------------------------------------------------------------
    # Gestion dynamique des champs selon le mode
    # ------------------------------------------------------------------

    def _update_mode_fields(self) -> None:
        mode = _MODE_MAP[self._mode_var.get()]
        is_step = mode is LoanMode.STEP_RATE
        is_geom = mode in (LoanMode.GEOMETRIC_ANNUITY, LoanMode.GEOMETRIC_AMORTIZATION)

        self._periods_entry.configure(state="disabled" if is_step else "normal")
        self._rate_type_menu.configure(state="disabled" if is_step else "normal")
        self._rate_entry.configure(state="disabled" if is_step else "normal")
        self._growth_entry.configure(state="normal" if is_geom else "disabled")

        if mode is LoanMode.GEOMETRIC_ANNUITY:
            self._growth_lbl.configure(text="Taux croissance annuités t (%) :")
        elif mode is LoanMode.GEOMETRIC_AMORTIZATION:
            self._growth_lbl.configure(text="Taux croissance amort. k (%) :")
        else:
            self._growth_lbl.configure(text="Taux de progression (non requis) :")

        if is_step:
            self._tiers_frame.grid()
        else:
            self._tiers_frame.grid_remove()

    def _add_tier(self) -> None:
        try:
            n_j = parse_int(self._tier_n_entry.get(), "Durée du palier n_j", min_value=1)
            r_j = parse_float(self._tier_r_entry.get(), "Taux du palier i_j (%)", min_value=0.0)
            self._tiers_data.append((n_j, r_j))
            self._tier_n_entry.delete(0, "end")
            self._tier_r_entry.delete(0, "end")
            self._refresh_tiers_label()
        except ValueError as exc:
            self.app.show_error("Palier invalide", str(exc))

    def _pop_tier(self) -> None:
        if self._tiers_data:
            self._tiers_data.pop()
            self._refresh_tiers_label()

    def _refresh_tiers_label(self) -> None:
        if not self._tiers_data:
            self._tiers_summary_lbl.configure(text="Aucun palier défini.")
            return
        total_n = sum(n for n, _ in self._tiers_data)
        desc = "  |  ".join(f"P{idx}: {n} pér. à {r:g} %" for idx, (n, r) in enumerate(self._tiers_data, 1))
        self._tiers_summary_lbl.configure(text=f"{desc}   (Total n = {total_n})")

    def _on_step_mode_toggle(self) -> None:
        if self._schedule is not None and self._schedule.mode is LoanMode.STEP_RATE:
            self._calculate_schedule()

    # ------------------------------------------------------------------
    # Presets & calcul du tableau
    # ------------------------------------------------------------------

    def _load_preset(self) -> None:
        key = self._preset_var.get()
        preset = _TD05_PRESETS.get(key)
        if not preset:
            return

        self._mode_var.set(str(preset["mode"]))
        self._per_var.set(str(preset["periodicity"]))
        self._conv_var.set(str(preset["convention"]))
        self._rate_type_var.set(str(preset["rate_input"]))
        self._update_mode_fields()

        self._set_entry(self._principal_entry, str(preset["principal"]))
        self._set_entry(self._periods_entry, str(preset["periods"]))
        self._set_entry(self._rate_entry, str(preset["rate"]))
        if "growth" in preset:
            self._set_entry(self._growth_entry, str(preset["growth"]))
        if "tiers" in preset:
            self._tiers_data = list(preset["tiers"])  # type: ignore[arg-type]
            self._row_by_step_var.set(bool(preset.get("row_by_step", False)))
            self._refresh_tiers_label()

        self._filter_entry.delete(0, "end")
        if preset.get("filter"):
            self._filter_entry.insert(0, str(preset["filter"]))
        self._active_filter_periods = None
        self._current_label = str(preset.get("label", ""))
        self._calculate_schedule()

    def _set_entry(self, entry: ctk.CTkEntry, value: str) -> None:
        prev = entry.cget("state")
        entry.configure(state="normal")
        entry.delete(0, "end")
        entry.insert(0, value)
        entry.configure(state=prev)

    def _calculate_schedule(self) -> None:
        try:
            mode = _MODE_MAP[self._mode_var.get()]
            principal = parse_float(self._principal_entry.get(), "Le capital C_0", min_value=0.0, strict_min=True)
            periodicity = _PERIODICITY_MAP[self._per_var.get()]
            convention = _CONVENTION_MAP[self._conv_var.get()]

            if mode is LoanMode.STEP_RATE:
                if not self._tiers_data:
                    raise ValueError("Ajoutez au moins un palier de taux (durée, taux %).")
                tiers = [RateTier(periods=n_j, rate=r_j / 100.0) for n_j, r_j in self._tiers_data]
                sched = build_loan_schedule(
                    principal=principal,
                    mode=mode,
                    periodicity=periodicity,
                    rate_convention=convention,
                    tiers=tiers,
                    step_rate_row_by_step=self._row_by_step_var.get(),
                    label=self._current_label or mode.label_fr,
                )
            else:
                periods = parse_int(self._periods_entry.get(), "La durée n", min_value=1, max_value=1200)
                rate_val = parse_rate_percent(self._rate_entry.get(), "Le taux d'intérêt")
                is_annual = self._rate_type_var.get() == "Taux annuel converti"
                growth_rate: Optional[float] = None
                if mode in (LoanMode.GEOMETRIC_ANNUITY, LoanMode.GEOMETRIC_AMORTIZATION):
                    growth_rate = parse_rate_percent(
                        self._growth_entry.get(), "Le taux de progression", allow_negative=True
                    )
                sched = build_loan_schedule(
                    principal=principal,
                    mode=mode,
                    periods=periods,
                    periodic_rate=None if is_annual else rate_val,
                    annual_rate=rate_val if is_annual else None,
                    periodicity=periodicity,
                    rate_convention=convention,
                    growth_rate=growth_rate,
                    label=self._current_label or mode.label_fr,
                )

            self._schedule = sched
            self._active_filter_periods = None
            raw_filter = self._filter_entry.get().strip()
            if raw_filter:
                self._active_filter_periods = parse_period_filter(raw_filter, sched.periods)

            self._render_schedule()
            self.app.set_active_schedule(sched)
            self._current_label = ""
        except ValueError as exc:
            self.app.show_error("Erreur de calcul", str(exc))

    # ------------------------------------------------------------------
    # Affichage KPI, Treeview, Filtre & Inspecteur
    # ------------------------------------------------------------------

    def _render_schedule(self) -> None:
        sched = self._schedule
        if sched is None:
            return

        # KPIs
        self._kpi_c0.configure(text=self.app.fmt_money(sched.principal))
        if sched.mode is LoanMode.STEP_RATE and sched.effective_rate is not None:
            self._kpi_rate.configure(text=f"i (eff.) = {format_rate(sched.effective_rate, 4)}")
        else:
            self._kpi_rate.configure(text=format_rate(sched.periodic_rate, 4))

        if sched.formula_info is not None:
            self._loan_formula_widget.set_formula(
                sched.formula_info.latex, fallback=sched.formula_info.formula
            )

        if sched.constant_annuity is not None:
            self._kpi_annuity.configure(text=self.app.fmt_money(sched.constant_annuity))
        else:
            a1 = self.app.fmt_money(sched.rows[0].annuity, include_symbol=False)
            an = self.app.fmt_money(sched.rows[-1].annuity)
            self._kpi_annuity.configure(text=f"{a1} → {an}")

        self._kpi_interest.configure(text=self.app.fmt_money(sched.total_interest))
        self._kpi_total.configure(text=self.app.fmt_money(sched.total_annuities))

        # Avertissements éventuels
        if sched.warnings:
            self._warning_lbl.configure(text="⚠ " + " | ".join(sched.warnings))
            self._warning_lbl.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        else:
            self._warning_lbl.grid_remove()

        # Configuration colonnes (affiche Taux appliqué si Mode 6 ligne par ligne)
        show_rate = sched.mode is LoanMode.STEP_RATE and sched.step_rate_row_by_step
        display_cols = ("p", "crd", "interest", "amort", "annuity", "rate") if show_rate else (
            "p", "crd", "interest", "amort", "annuity"
        )
        self._tree.configure(displaycolumns=display_cols)

        # Remplissage rapide du Treeview
        for item in self._tree.get_children():
            self._tree.delete(item)

        rows = (
            filter_schedule_rows(sched, self._active_filter_periods)
            if self._active_filter_periods
            else sched.rows
        )
        is_filtered = len(rows) != len(sched.rows)

        for idx, row in enumerate(rows):
            tag = "odd" if idx % 2 == 1 else "even"
            self._tree.insert(
                "",
                "end",
                values=(
                    str(row.period),
                    self.app.fmt_money(row.opening_balance),
                    self.app.fmt_money(row.interest),
                    self.app.fmt_money(row.amortization),
                    self.app.fmt_money(row.annuity),
                    f"{row.applied_rate * 100:.3f} %",
                ),
                tags=(tag,),
            )

        if is_filtered:
            self._tree.insert(
                "",
                "end",
                values=(
                    "Extrait",
                    f"{len(rows)} / {sched.periods} lignes",
                    self.app.fmt_money(sum(r.interest for r in rows)),
                    self.app.fmt_money(sum(r.amortization for r in rows)),
                    self.app.fmt_money(sum(r.annuity for r in rows)),
                    "—",
                ),
                tags=("odd",),
            )

        self._tree.insert(
            "",
            "end",
            values=(
                "Total",
                "—",
                self.app.fmt_money(sched.total_interest),
                self.app.fmt_money(sched.total_amortization),
                self.app.fmt_money(sched.total_annuities),
                "—",
            ),
            tags=("total",),
        )

        # Mise à jour de l'inspecteur sur p=1 par défaut
        self._show_period_inspection(min(1, sched.periods))

    def _apply_filter(self) -> None:
        if self._schedule is None:
            self.app.show_error("Aucun tableau", "Calculez d'abord un tableau d'amortissement.")
            return
        try:
            raw = self._filter_entry.get().strip()
            self._active_filter_periods = (
                parse_period_filter(raw, self._schedule.periods) if raw else None
            )
            self._render_schedule()
        except ValueError as exc:
            self.app.show_error("Filtre invalide", str(exc))

    def _clear_filter(self) -> None:
        self._filter_entry.delete(0, "end")
        self._active_filter_periods = None
        if self._schedule is not None:
            self._render_schedule()

    def _inspect_period_action(self) -> None:
        if self._schedule is None:
            self.app.show_error("Aucun tableau", "Calculez d'abord un tableau d'amortissement.")
            return
        try:
            p = parse_int(
                self._insp_entry.get(),
                "La période p",
                min_value=1,
                max_value=self._schedule.periods,
            )
            self._show_period_inspection(p)
        except ValueError as exc:
            self.app.show_error("Période invalide", str(exc))

    def _on_tree_row_select(self, _event: object) -> None:
        if self._schedule is None:
            return
        sel = self._tree.selection()
        if not sel:
            return
        vals = self._tree.item(sel[0], "values")
        if not vals:
            return
        try:
            p = int(vals[0])
            self._insp_entry.delete(0, "end")
            self._insp_entry.insert(0, str(p))
            self._show_period_inspection(p)
        except (ValueError, TypeError):
            pass

    def _show_period_inspection(self, period: int) -> None:
        if self._schedule is None:
            return
        insp = inspect_period(self._schedule, period)
        self._insp_result_lbl.configure(
            text=(
                f"Après p={insp.period} : Rₚ (Dette amortie) = {self.app.fmt_money(insp.amortized_debt)} "
                f"({insp.amortized_ratio * 100:.1f} %)  |  C₀ - Rₚ (Restant dû) = {self.app.fmt_money(insp.remaining_debt)}"
            ),
            text_color=COLORS["text_primary"],
        )

    # ------------------------------------------------------------------
    # Exports Excel (.xlsx) & PDF (.pdf)
    # ------------------------------------------------------------------

    def _export_excel(self) -> None:
        if self._schedule is None:
            self.app.show_error("Export impossible", "Calculez d'abord un tableau d'amortissement.")
            return
        path = filedialog.asksaveasfilename(
            parent=self.app,
            title="Exporter le tableau d'amortissement en Excel",
            defaultextension=".xlsx",
            initialfile="tableau_amortissement.xlsx",
            filetypes=[("Classeur Excel", "*.xlsx")],
        )
        if not path:
            return
        try:
            out = export_schedule_to_excel(
                self._schedule,
                path,
                currency=self.app.get_currency(),
                decimals=self.app.get_decimals(),
                selected_periods=self._active_filter_periods,
            )
            self.app.show_info("Export Excel réussi", f"Fichier enregistré avec succès :\n{out}")
        except Exception as exc:
            self.app.show_error("Erreur d'export Excel", str(exc))

    def _export_pdf(self) -> None:
        if self._schedule is None:
            self.app.show_error("Export impossible", "Calculez d'abord un tableau d'amortissement.")
            return
        path = filedialog.asksaveasfilename(
            parent=self.app,
            title="Exporter le tableau d'amortissement en PDF",
            defaultextension=".pdf",
            initialfile="tableau_amortissement.pdf",
            filetypes=[("Document PDF", "*.pdf")],
        )
        if not path:
            return
        try:
            out = export_schedule_to_pdf(
                self._schedule,
                path,
                currency=self.app.get_currency(),
                decimals=self.app.get_decimals(),
                selected_periods=self._active_filter_periods,
            )
            self.app.show_info("Export PDF réussi", f"Fichier enregistré avec succès :\n{out}")
        except Exception as exc:
            self.app.show_error("Erreur d'export PDF", str(exc))

    # ------------------------------------------------------------------
    # Synchronisation devise / thème
    # ------------------------------------------------------------------

    def on_currency_changed(self) -> None:
        if self._schedule is not None:
            self._render_schedule()

    def on_theme_changed(self, mode: str) -> None:
        apply_treeview_row_tags(self._tree, mode)
        self._loan_formula_widget.set_theme(mode)
