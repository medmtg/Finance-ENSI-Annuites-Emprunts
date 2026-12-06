"""Onglet 1 : Calculateur d'Annuités (constantes & variables), Convertisseur de Taux & Presets TD04."""

from __future__ import annotations

from tkinter import ttk
from typing import TYPE_CHECKING, Dict, List, Optional, Tuple

import customtkinter as ctk

from core.annuity_engine import (
    annual_to_periodic_rate,
    capitalize,
    compute_annuity,
    compute_future_value,
    compute_periods,
    compute_present_value,
    convert_rate_detailed,
    discount,
    evaluate_variable_annuities,
    periodic_to_annual_rate,
    solve_rate,
)
from core.models import (
    AnnuityResult,
    AnnuityTiming,
    Periodicity,
    RateConvention,
    VariableAnnuityResult,
)
from core.validators import format_rate, parse_float, parse_int, parse_rate_percent
from ui import COLORS, LatexFormulaWidget, apply_treeview_row_tags, make_kpi_card

if TYPE_CHECKING:
    from ui.app_window import AppWindow


_PERIODICITY_MAP: Dict[str, Periodicity] = {p.label_fr: p for p in Periodicity}
_CONVENTION_MAP: Dict[str, RateConvention] = {c.label_fr: c for c in RateConvention}
_TIMING_MAP: Dict[str, AnnuityTiming] = {t.label_fr: t for t in AnnuityTiming}

_TARGET_LABELS: List[str] = [
    "Valeur acquise (Vₙ)",
    "Valeur actuelle (V₀)",
    "Annuité constante (a)",
    "Nombre de périodes (n)",
    "Taux périodique (i)",
]

_TD04_PRESETS: Dict[str, Dict[str, str]] = {
    "TD04 Ex 1 — Valeur acquise Vₙ (a=500, n=5, i=12%)": {
        "target": "Valeur acquise (Vₙ)",
        "basis": "Depuis Vₙ",
        "timing": AnnuityTiming.END_OF_PERIOD.label_fr,
        "rate_input": "Taux périodique direct",
        "periodicity": Periodicity.ANNUAL.label_fr,
        "convention": RateConvention.EQUIVALENT.label_fr,
        "annuity": "500",
        "periods": "5",
        "rate": "12",
        "target_val": "",
        "shift": "0",
        "deferred": "0",
    },
    "TD04 Ex 2 (prop.) — Annuité a (Vₙ=5 000, 12 trim., 8% prop.)": {
        "target": "Annuité constante (a)",
        "basis": "Depuis Vₙ",
        "timing": AnnuityTiming.END_OF_PERIOD.label_fr,
        "rate_input": "Taux annuel converti",
        "periodicity": Periodicity.QUARTERLY.label_fr,
        "convention": RateConvention.PROPORTIONAL.label_fr,
        "annuity": "",
        "periods": "12",
        "rate": "8",
        "target_val": "5000",
        "shift": "0",
        "deferred": "0",
    },
    "TD04 Ex 2 (équiv.) — Annuité a (Vₙ=5 000, 12 trim., 8% équiv.)": {
        "target": "Annuité constante (a)",
        "basis": "Depuis Vₙ",
        "timing": AnnuityTiming.END_OF_PERIOD.label_fr,
        "rate_input": "Taux annuel converti",
        "periodicity": Periodicity.QUARTERLY.label_fr,
        "convention": RateConvention.EQUIVALENT.label_fr,
        "annuity": "",
        "periods": "12",
        "rate": "8",
        "target_val": "5000",
        "shift": "0",
        "deferred": "0",
    },
    "TD04 Ex 3 — Valeur actuelle V₀ (a=750, n=5, i=10%)": {
        "target": "Valeur actuelle (V₀)",
        "basis": "Depuis V₀",
        "timing": AnnuityTiming.END_OF_PERIOD.label_fr,
        "rate_input": "Taux périodique direct",
        "periodicity": Periodicity.ANNUAL.label_fr,
        "convention": RateConvention.EQUIVALENT.label_fr,
        "annuity": "750",
        "periods": "5",
        "rate": "10",
        "target_val": "",
        "shift": "0",
        "deferred": "0",
    },
    "TD04 Ex 6 — Durée n non entière (V₀=90 000, a=5 000, 1.0025% sem. équiv.)": {
        "target": "Nombre de périodes (n)",
        "basis": "Depuis V₀",
        "timing": AnnuityTiming.END_OF_PERIOD.label_fr,
        "rate_input": "Taux annuel converti",
        "periodicity": Periodicity.SEMIANNUAL.label_fr,
        "convention": RateConvention.EQUIVALENT.label_fr,
        "annuity": "5000",
        "periods": "",
        "rate": "1.0025",
        "target_val": "90000",
        "shift": "0",
        "deferred": "0",
    },
    "TD04 Ex 7 — Capitalisation décalée (a=1 000, n=16, i=10%, +4 ans)": {
        "target": "Valeur acquise (Vₙ)",
        "basis": "Depuis Vₙ",
        "timing": AnnuityTiming.END_OF_PERIOD.label_fr,
        "rate_input": "Taux périodique direct",
        "periodicity": Periodicity.ANNUAL.label_fr,
        "convention": RateConvention.EQUIVALENT.label_fr,
        "annuity": "1000",
        "periods": "16",
        "rate": "10",
        "target_val": "",
        "shift": "4",
        "deferred": "0",
    },
}


class AnnuitiesTab(ctk.CTkFrame):
    """Onglet 1 : Annuités constantes, Annuités variables et Convertisseur de taux."""

    def __init__(self, parent: ctk.CTkBaseClass, app: AppWindow) -> None:
        super().__init__(parent, fg_color=COLORS["bg_main"], corner_radius=0)
        self.app = app

        self._last_const_result: Optional[AnnuityResult] = None
        self._last_var_result: Optional[VariableAnnuityResult] = None
        self._var_cashflows: List[Tuple[int, float]] = [(0, 1000.0), (1, 1500.0), (2, 2000.0), (3, 1200.0)]

        self._build_ui()
        self._refresh_var_tree()
        self._refresh_converter_table()

    # ------------------------------------------------------------------
    # Construction générale
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # Barre d'en-tête + sélecteur de sous-section
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=20, pady=(16, 8))
        header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            header,
            text="Calculateur d'Annuités & Convertisseur de Taux",
            font=ctk.CTkFont(family="Segoe UI", size=20, weight="bold"),
            text_color=COLORS["text_primary"],
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

        self._section_seg = ctk.CTkSegmentedButton(
            header,
            values=["Annuités constantes", "Annuités variables", "Convertisseur de taux"],
            command=self._switch_section,
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
        )
        self._section_seg.set("Annuités constantes")
        self._section_seg.grid(row=0, column=1, sticky="e")

        # Conteneur des 3 sous-vues
        self._stack = ctk.CTkFrame(self, fg_color="transparent")
        self._stack.grid(row=1, column=0, sticky="nsew", padx=20, pady=(4, 16))
        self._stack.grid_columnconfigure(0, weight=1)
        self._stack.grid_rowconfigure(0, weight=1)

        self._view_const = self._build_constant_section(self._stack)
        self._view_var = self._build_variable_section(self._stack)
        self._view_conv = self._build_converter_section(self._stack)

        self._section_views: Dict[str, ctk.CTkBaseClass] = {
            "Annuités constantes": self._view_const,
            "Annuités variables": self._view_var,
            "Convertisseur de taux": self._view_conv,
        }
        for view in self._section_views.values():
            view.grid(row=0, column=0, sticky="nsew")
            view.grid_remove()

        self._switch_section("Annuités constantes")
        self._update_constant_field_states()

    def _switch_section(self, name: str) -> None:
        for key, view in self._section_views.items():
            if key == name:
                view.grid(row=0, column=0, sticky="nsew")
            else:
                view.grid_remove()

    # ------------------------------------------------------------------
    # Sous-section 1 : Annuités constantes
    # ------------------------------------------------------------------

    def _build_constant_section(self, parent: ctk.CTkBaseClass) -> ctk.CTkScrollableFrame:
        frame = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        frame.grid_columnconfigure(0, weight=1)

        # Barre de presets TD04
        preset_card = ctk.CTkFrame(
            frame,
            fg_color=COLORS["bg_card"],
            corner_radius=10,
            border_width=1,
            border_color=COLORS["border"],
        )
        preset_card.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        preset_card.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            preset_card,
            text="Charger un exemple du TD :",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            text_color=COLORS["text_primary"],
        ).grid(row=0, column=0, padx=(14, 8), pady=10, sticky="w")

        self._td04_preset_var = ctk.StringVar(value=list(_TD04_PRESETS.keys())[0])
        ctk.CTkOptionMenu(
            preset_card,
            values=list(_TD04_PRESETS.keys()),
            variable=self._td04_preset_var,
            dynamic_resizing=False,
        ).grid(row=0, column=1, padx=6, pady=10, sticky="ew")

        ctk.CTkButton(
            preset_card,
            text="Charger & Calculer",
            width=155,
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            command=self._load_td04_preset,
        ).grid(row=0, column=2, padx=(6, 14), pady=10)

        # Formulaire de saisie
        form_card = ctk.CTkFrame(
            frame,
            fg_color=COLORS["bg_card"],
            corner_radius=10,
            border_width=1,
            border_color=COLORS["border"],
        )
        form_card.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        for col in range(4):
            form_card.grid_columnconfigure(col, weight=1)

        ctk.CTkLabel(
            form_card,
            text="Paramètres de la suite d'annuités constantes",
            font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"),
            text_color=COLORS["text_primary"],
            anchor="w",
        ).grid(row=0, column=0, columnspan=4, padx=16, pady=(12, 8), sticky="w")

        # Ligne 1 : Inconnue, Base, Position
        ctk.CTkLabel(form_card, text="Paramètre à calculer :", anchor="w").grid(
            row=1, column=0, padx=16, pady=(4, 2), sticky="w"
        )
        self._target_var = ctk.StringVar(value=_TARGET_LABELS[0])
        ctk.CTkOptionMenu(
            form_card,
            values=_TARGET_LABELS,
            variable=self._target_var,
            command=lambda _: self._update_constant_field_states(),
        ).grid(row=2, column=0, padx=16, pady=(0, 10), sticky="ew")

        ctk.CTkLabel(form_card, text="Base connue (pour a, n ou i) :", anchor="w").grid(
            row=1, column=1, padx=12, pady=(4, 2), sticky="w"
        )
        self._basis_var = ctk.StringVar(value="Depuis V₀")
        self._basis_menu = ctk.CTkOptionMenu(
            form_card,
            values=["Depuis V₀", "Depuis Vₙ"],
            variable=self._basis_var,
            command=lambda _: self._update_constant_field_states(),
        )
        self._basis_menu.grid(row=2, column=1, padx=12, pady=(0, 10), sticky="ew")

        ctk.CTkLabel(form_card, text="Position des versements :", anchor="w").grid(
            row=1, column=2, columnspan=2, padx=12, pady=(4, 2), sticky="w"
        )
        self._timing_var = ctk.StringVar(value=AnnuityTiming.END_OF_PERIOD.label_fr)
        ctk.CTkOptionMenu(
            form_card,
            values=list(_TIMING_MAP.keys()),
            variable=self._timing_var,
        ).grid(row=2, column=2, columnspan=2, padx=(12, 16), pady=(0, 10), sticky="ew")

        # Ligne 2 : Type de taux, Périodicité, Convention
        ctk.CTkLabel(form_card, text="Mode de saisie du taux :", anchor="w").grid(
            row=3, column=0, padx=16, pady=(4, 2), sticky="w"
        )
        self._rate_input_var = ctk.StringVar(value="Taux périodique direct")
        ctk.CTkOptionMenu(
            form_card,
            values=["Taux périodique direct", "Taux annuel converti"],
            variable=self._rate_input_var,
            command=lambda _: self._update_constant_field_states(),
        ).grid(row=4, column=0, padx=16, pady=(0, 10), sticky="ew")

        ctk.CTkLabel(form_card, text="Périodicité :", anchor="w").grid(
            row=3, column=1, padx=12, pady=(4, 2), sticky="w"
        )
        self._per_var = ctk.StringVar(value=Periodicity.ANNUAL.label_fr)
        self._per_menu = ctk.CTkOptionMenu(
            form_card,
            values=list(_PERIODICITY_MAP.keys()),
            variable=self._per_var,
        )
        self._per_menu.grid(row=4, column=1, padx=12, pady=(0, 10), sticky="ew")

        ctk.CTkLabel(form_card, text="Convention de conversion :", anchor="w").grid(
            row=3, column=2, columnspan=2, padx=12, pady=(4, 2), sticky="w"
        )
        self._conv_var = ctk.StringVar(value=RateConvention.EQUIVALENT.label_fr)
        self._conv_menu = ctk.CTkOptionMenu(
            form_card,
            values=list(_CONVENTION_MAP.keys()),
            variable=self._conv_var,
        )
        self._conv_menu.grid(row=4, column=2, columnspan=2, padx=(12, 16), pady=(0, 10), sticky="ew")

        # Ligne 3 : Champs numériques
        ctk.CTkLabel(form_card, text="Annuité constante (a) :", anchor="w").grid(
            row=5, column=0, padx=16, pady=(4, 2), sticky="w"
        )
        self._annuity_entry = ctk.CTkEntry(form_card, placeholder_text="ex. 500")
        self._annuity_entry.insert(0, "500")
        self._annuity_entry.grid(row=6, column=0, padx=16, pady=(0, 10), sticky="ew")

        ctk.CTkLabel(form_card, text="Nombre de périodes (n) :", anchor="w").grid(
            row=5, column=1, padx=12, pady=(4, 2), sticky="w"
        )
        self._periods_entry = ctk.CTkEntry(form_card, placeholder_text="ex. 5")
        self._periods_entry.insert(0, "5")
        self._periods_entry.grid(row=6, column=1, padx=12, pady=(0, 10), sticky="ew")

        self._rate_lbl = ctk.CTkLabel(form_card, text="Taux périodique i (%) :", anchor="w")
        self._rate_lbl.grid(row=5, column=2, padx=12, pady=(4, 2), sticky="w")
        self._rate_entry = ctk.CTkEntry(form_card, placeholder_text="ex. 12")
        self._rate_entry.insert(0, "12")
        self._rate_entry.grid(row=6, column=2, padx=12, pady=(0, 10), sticky="ew")

        self._target_val_lbl = ctk.CTkLabel(form_card, text="Valeur connue (V₀ ou Vₙ) :", anchor="w")
        self._target_val_lbl.grid(row=5, column=3, padx=(12, 16), pady=(4, 2), sticky="w")
        self._target_val_entry = ctk.CTkEntry(form_card, placeholder_text="ex. 5000")
        self._target_val_entry.grid(row=6, column=3, padx=(12, 16), pady=(0, 10), sticky="ew")

        # Ligne 4 : Options temporelles (décalage, différé) + Bouton Calculer
        ctk.CTkLabel(form_card, text="Capitalisation décalée (+d périodes) :", anchor="w").grid(
            row=7, column=0, padx=16, pady=(4, 2), sticky="w"
        )
        self._shift_entry = ctk.CTkEntry(form_card, placeholder_text="0")
        self._shift_entry.insert(0, "0")
        self._shift_entry.grid(row=8, column=0, padx=16, pady=(0, 14), sticky="ew")

        ctk.CTkLabel(form_card, text="Différé (d périodes avant début) :", anchor="w").grid(
            row=7, column=1, padx=12, pady=(4, 2), sticky="w"
        )
        self._deferred_entry = ctk.CTkEntry(form_card, placeholder_text="0")
        self._deferred_entry.insert(0, "0")
        self._deferred_entry.grid(row=8, column=1, padx=12, pady=(0, 14), sticky="ew")

        ctk.CTkButton(
            form_card,
            text="Calculer l'annuité",
            height=38,
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            command=self._calculate_constant,
        ).grid(row=8, column=2, columnspan=2, padx=(12, 16), pady=(0, 14), sticky="ew")

        # Zone résultats KPI
        res_frame = ctk.CTkFrame(frame, fg_color="transparent")
        res_frame.grid(row=2, column=0, sticky="ew", pady=(0, 10))
        for col in range(3):
            res_frame.grid_columnconfigure(col, weight=1)

        c_main, self._kpi_main_val = make_kpi_card(res_frame, "Résultat calculé", "—", accent=True)
        c_main.grid(row=0, column=0, padx=(0, 8), pady=4, sticky="ew")

        c_v0, self._kpi_v0_val = make_kpi_card(res_frame, "Valeur actuelle (V₀)", "—")
        c_v0.grid(row=0, column=1, padx=4, pady=4, sticky="ew")

        c_vn, self._kpi_vn_val = make_kpi_card(res_frame, "Valeur acquise (Vₙ)", "—")
        c_vn.grid(row=0, column=2, padx=(8, 0), pady=4, sticky="ew")

        c_a, self._kpi_a_val = make_kpi_card(res_frame, "Terme constant (a)", "—")
        c_a.grid(row=1, column=0, padx=(0, 8), pady=4, sticky="ew")

        c_n, self._kpi_n_val = make_kpi_card(res_frame, "Nombre de périodes (n)", "—")
        c_n.grid(row=1, column=1, padx=4, pady=4, sticky="ew")

        c_i, self._kpi_i_val = make_kpi_card(res_frame, "Taux périodique effectif (i)", "—")
        c_i.grid(row=1, column=2, padx=(8, 0), pady=4, sticky="ew")

        # Panneau décalage / différé & décomposition n non entier
        self._extra_card = ctk.CTkFrame(
            frame,
            fg_color=COLORS["bg_card"],
            corner_radius=10,
            border_width=1,
            border_color=COLORS["border"],
        )
        self._extra_card.grid(row=3, column=0, sticky="ew", pady=(0, 10))
        self._extra_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            self._extra_card,
            text="Formule LaTeX & détails complémentaires (décalage, différé, n non entier)",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            text_color=COLORS["text_primary"],
            anchor="w",
        ).grid(row=0, column=0, padx=16, pady=(10, 4), sticky="w")

        self._const_formula_widget = LatexFormulaWidget(
            self._extra_card,
            height=96,
            fontsize=21,
            appearance_mode=self.app.appearance_mode,
            placeholder="Lancez un calcul ou chargez un exemple du TD pour afficher la formule.",
        )
        self._const_formula_widget.grid(row=1, column=0, padx=16, pady=(2, 6), sticky="ew")

        self._extra_text = ctk.CTkLabel(
            self._extra_card,
            text="",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            text_color=COLORS["text_secondary"],
            justify="left",
            anchor="w",
            wraplength=920,
        )
        self._extra_text.grid(row=2, column=0, padx=16, pady=(0, 12), sticky="w")

        return frame

    def _update_constant_field_states(self) -> None:
        target = self._target_var.get()
        is_annual_input = self._rate_input_var.get() == "Taux annuel converti"
        is_solving_inverse = target in (
            "Annuité constante (a)",
            "Nombre de périodes (n)",
            "Taux périodique (i)",
        )

        self._basis_menu.configure(state="normal" if is_solving_inverse else "disabled")
        self._per_menu.configure(state="normal" if is_annual_input else "disabled")
        self._conv_menu.configure(state="normal" if is_annual_input else "disabled")
        self._rate_lbl.configure(
            text="Taux annuel t (%) :" if is_annual_input else "Taux périodique i (%) :"
        )

        self._annuity_entry.configure(
            state="disabled" if target == "Annuité constante (a)" else "normal"
        )
        self._periods_entry.configure(
            state="disabled" if target == "Nombre de périodes (n)" else "normal"
        )
        self._rate_entry.configure(
            state="disabled" if target == "Taux périodique (i)" else "normal"
        )
        self._target_val_entry.configure(state="normal" if is_solving_inverse else "disabled")

        if is_solving_inverse:
            basis = self._basis_var.get()
            self._target_val_lbl.configure(
                text="Valeur actuelle V₀ :" if basis == "Depuis V₀" else "Valeur acquise Vₙ :"
            )
        else:
            self._target_val_lbl.configure(text="Valeur connue (non requise) :")

        # Options décalage / différé
        use_shift = (target == "Valeur acquise (Vₙ)") or (
            is_solving_inverse and self._basis_var.get() == "Depuis Vₙ"
        )
        use_deferred = (target == "Valeur actuelle (V₀)") or (
            is_solving_inverse and self._basis_var.get() == "Depuis V₀"
        )
        self._shift_entry.configure(state="normal" if use_shift else "disabled")
        self._deferred_entry.configure(state="normal" if use_deferred else "disabled")

    def _load_td04_preset(self) -> None:
        key = self._td04_preset_var.get()
        preset = _TD04_PRESETS.get(key)
        if not preset:
            return

        self._target_var.set(preset["target"])
        self._basis_var.set(preset["basis"])
        self._timing_var.set(preset["timing"])
        self._rate_input_var.set(preset["rate_input"])
        self._per_var.set(preset["periodicity"])
        self._conv_var.set(preset["convention"])
        self._update_constant_field_states()

        self._set_entry(self._annuity_entry, preset["annuity"])
        self._set_entry(self._periods_entry, preset["periods"])
        self._set_entry(self._rate_entry, preset["rate"])
        self._set_entry(self._target_val_entry, preset["target_val"])
        self._set_entry(self._shift_entry, preset["shift"])
        self._set_entry(self._deferred_entry, preset["deferred"])
        self._calculate_constant()

    def _set_entry(self, entry: ctk.CTkEntry, value: str) -> None:
        prev_state = entry.cget("state")
        entry.configure(state="normal")
        entry.delete(0, "end")
        entry.insert(0, value)
        entry.configure(state=prev_state)

    def _resolve_periodic_rate_from_form(self) -> float:
        raw_rate = parse_rate_percent(self._rate_entry.get(), "Le taux d'intérêt")
        if self._rate_input_var.get() == "Taux annuel converti":
            periodicity = _PERIODICITY_MAP[self._per_var.get()]
            convention = _CONVENTION_MAP[self._conv_var.get()]
            return annual_to_periodic_rate(raw_rate, periodicity, convention)
        return raw_rate

    def _calculate_constant(self) -> None:
        try:
            target = self._target_var.get()
            timing = _TIMING_MAP[self._timing_var.get()]
            basis = self._basis_var.get()
            shift = parse_int(self._shift_entry.get() or "0", "Le décalage +d", min_value=0)
            deferred = parse_int(self._deferred_entry.get() or "0", "Le différé d", min_value=0)

            if target == "Valeur acquise (Vₙ)":
                a = parse_float(self._annuity_entry.get(), "L'annuité a", min_value=0.0, strict_min=True)
                n = parse_float(self._periods_entry.get(), "Le nombre de périodes n", min_value=0.0, strict_min=True)
                i = self._resolve_periodic_rate_from_form()
                res = compute_future_value(a, i, n, timing=timing, shift_periods=shift)
            elif target == "Valeur actuelle (V₀)":
                a = parse_float(self._annuity_entry.get(), "L'annuité a", min_value=0.0, strict_min=True)
                n = parse_float(self._periods_entry.get(), "Le nombre de périodes n", min_value=0.0, strict_min=True)
                i = self._resolve_periodic_rate_from_form()
                res = compute_present_value(a, i, n, timing=timing, deferred_periods=deferred)
            elif target == "Annuité constante (a)":
                n = parse_float(self._periods_entry.get(), "Le nombre de périodes n", min_value=0.0, strict_min=True)
                i = self._resolve_periodic_rate_from_form()
                known = parse_float(self._target_val_entry.get(), "La valeur connue", min_value=0.0, strict_min=True)
                if basis == "Depuis V₀":
                    res = compute_annuity(
                        periodic_rate=i, periods=n, v0=known, timing=timing, deferred_periods=deferred
                    )
                else:
                    res = compute_annuity(
                        periodic_rate=i, periods=n, vn=known, timing=timing, shift_periods=shift
                    )
            elif target == "Nombre de périodes (n)":
                a = parse_float(self._annuity_entry.get(), "L'annuité a", min_value=0.0, strict_min=True)
                i = self._resolve_periodic_rate_from_form()
                known = parse_float(self._target_val_entry.get(), "La valeur connue", min_value=0.0, strict_min=True)
                if basis == "Depuis V₀":
                    res = compute_periods(
                        annuity=a, periodic_rate=i, v0=known, timing=timing, deferred_periods=deferred
                    )
                else:
                    res = compute_periods(
                        annuity=a, periodic_rate=i, vn=known, timing=timing, shift_periods=shift
                    )
            else:
                a = parse_float(self._annuity_entry.get(), "L'annuité a", min_value=0.0, strict_min=True)
                n = parse_float(self._periods_entry.get(), "Le nombre de périodes n", min_value=0.0, strict_min=True)
                known = parse_float(self._target_val_entry.get(), "La valeur connue", min_value=0.0, strict_min=True)
                if basis == "Depuis V₀":
                    res = solve_rate(
                        annuity=a, periods=n, v0=known, timing=timing, deferred_periods=deferred
                    )
                else:
                    res = solve_rate(
                        annuity=a, periods=n, vn=known, timing=timing, shift_periods=shift
                    )

            self._last_const_result = res
            self._render_constant_result()
            self.app.set_active_formula(res.formula_info)
        except ValueError as exc:
            self.app.show_error("Erreur de saisie / calcul", str(exc))

    def _render_constant_result(self) -> None:
        res = self._last_const_result
        if res is None:
            return

        if res.target == "n":
            main_str = f"n = {res.value:.4f} périodes"
        elif res.target == "i":
            main_str = f"i = {format_rate(res.value, 6)}"
        elif res.target == "Vn" and res.v_shifted is not None:
            main_str = f"Vₙ₊ᵈ = {self.app.fmt_money(res.v_shifted)}"
        elif res.target == "V0" and res.v0_deferred is not None:
            main_str = f"V₀ᵈⁱᶠᶠ = {self.app.fmt_money(res.v0_deferred)}"
        elif res.target == "Vn":
            main_str = f"Vₙ = {self.app.fmt_money(res.value)}"
        elif res.target == "V0":
            main_str = f"V₀ = {self.app.fmt_money(res.value)}"
        else:
            main_str = f"{res.target} = {self.app.fmt_money(res.value)}"

        self._kpi_main_val.configure(text=main_str)
        self._kpi_v0_val.configure(text=self.app.fmt_money(res.v0))
        self._kpi_vn_val.configure(text=self.app.fmt_money(res.vn))
        self._kpi_a_val.configure(text=self.app.fmt_money(res.annuity))
        self._kpi_n_val.configure(text=f"{res.periods:.4f}" if abs(res.periods - round(res.periods)) > 1e-6 else f"{int(round(res.periods))}")
        self._kpi_i_val.configure(text=format_rate(res.periodic_rate, 6))

        if res.formula_info is not None:
            self._const_formula_widget.set_formula(res.formula_info.latex, fallback=res.formula_info.formula)

        lines: List[str] = []
        if res.v_shifted is not None:
            lines.append(
                f"Capitalisation décalée (+{res.shift_periods} périodes) : "
                f"Vₙ = {self.app.fmt_money(res.vn)}  →  Vₙ₊ᵈ = {self.app.fmt_money(res.v_shifted)}"
            )
        if res.v0_deferred is not None:
            lines.append(
                f"Annuité différée ({res.deferred_periods} périodes) : "
                f"V₀ = {self.app.fmt_money(res.v0)}  →  V₀ᵈⁱᶠᶠ = {self.app.fmt_money(res.v0_deferred)}"
            )
        if res.non_integer_breakdown is not None:
            bd = res.non_integer_breakdown
            lines.append(f"Décomposition automatique de n non entier (n = {bd.n_exact:.4f}) :")
            lines.append(f"  • Nombre de versements complets : n₀ = {bd.n_floor} versements de {self.app.fmt_money(res.annuity)}")
            lines.append(f"  • Valeur actuelle du reliquat R₀ : {self.app.fmt_money(bd.remaining_present_value)}")
            lines.append(
                f"  • Option 1 — Complément X ajouté au {bd.n_floor}-ième versement : {self.app.fmt_money(bd.additional_payment_x)}"
            )
            lines.append(
                f"  • Option 2 — Versement unique Y effectué 1 période après : {self.app.fmt_money(bd.subsequent_payment_y)}"
            )
        for w in res.warnings:
            lines.append(f"⚠ {w}")

        self._extra_text.configure(
            text="\n".join(lines) if lines else "Calcul exact effectué en double précision.",
            text_color=COLORS["text_primary"],
        )

    # ------------------------------------------------------------------
    # Sous-section 2 : Annuités variables
    # ------------------------------------------------------------------

    def _build_variable_section(self, parent: ctk.CTkBaseClass) -> ctk.CTkFrame:
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(1, weight=1)

        # Panneau d'ajout et paramètres
        top_card = ctk.CTkFrame(
            frame,
            fg_color=COLORS["bg_card"],
            corner_radius=10,
            border_width=1,
            border_color=COLORS["border"],
        )
        top_card.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        for col in range(6):
            top_card.grid_columnconfigure(col, weight=1)

        ctk.CTkLabel(
            top_card,
            text="Suites d'annuités variables (flux Aₖ aux dates k = 0, 1, ..., n)",
            font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"),
            text_color=COLORS["text_primary"],
            anchor="w",
        ).grid(row=0, column=0, columnspan=6, padx=16, pady=(12, 8), sticky="w")

        ctk.CTkLabel(top_card, text="Date k (entier >= 0) :", anchor="w").grid(
            row=1, column=0, padx=(16, 6), pady=(2, 2), sticky="w"
        )
        self._var_k_entry = ctk.CTkEntry(top_card, placeholder_text="ex. 4")
        self._var_k_entry.grid(row=2, column=0, padx=(16, 6), pady=(0, 10), sticky="ew")

        ctk.CTkLabel(top_card, text="Montant du flux Aₖ :", anchor="w").grid(
            row=1, column=1, padx=6, pady=(2, 2), sticky="w"
        )
        self._var_amt_entry = ctk.CTkEntry(top_card, placeholder_text="ex. 2500")
        self._var_amt_entry.grid(row=2, column=1, padx=6, pady=(0, 10), sticky="ew")

        ctk.CTkButton(
            top_card, text="Ajouter flux", command=self._add_var_cashflow
        ).grid(row=2, column=2, padx=6, pady=(0, 10), sticky="ew")

        ctk.CTkButton(
            top_card,
            text="Supprimer sélection",
            fg_color="#64748B",
            hover_color="#475569",
            command=self._delete_var_cashflow,
        ).grid(row=2, column=3, padx=6, pady=(0, 10), sticky="ew")

        ctk.CTkButton(
            top_card,
            text="Vider",
            fg_color="#B91C1C",
            hover_color="#991B1B",
            command=self._clear_var_cashflows,
        ).grid(row=2, column=4, padx=6, pady=(0, 10), sticky="ew")

        ctk.CTkButton(
            top_card,
            text="Exemple",
            fg_color="#0F766E",
            hover_color="#115E59",
            command=self._load_var_example,
        ).grid(row=2, column=5, padx=(6, 16), pady=(0, 10), sticky="ew")

        # Taux + Horizon + Calculer
        ctk.CTkLabel(top_card, text="Taux périodique i (%) :", anchor="w").grid(
            row=3, column=0, padx=(16, 6), pady=(2, 2), sticky="w"
        )
        self._var_rate_entry = ctk.CTkEntry(top_card, placeholder_text="ex. 6")
        self._var_rate_entry.insert(0, "6")
        self._var_rate_entry.grid(row=4, column=0, padx=(16, 6), pady=(0, 12), sticky="ew")

        ctk.CTkLabel(top_card, text="Horizon n (optionnel, défaut max k) :", anchor="w").grid(
            row=3, column=1, columnspan=2, padx=6, pady=(2, 2), sticky="w"
        )
        self._var_horizon_entry = ctk.CTkEntry(top_card, placeholder_text="Laisser vide pour max(k)")
        self._var_horizon_entry.grid(row=4, column=1, columnspan=2, padx=6, pady=(0, 12), sticky="ew")

        ctk.CTkButton(
            top_card,
            text="Évaluer V₀ et Vₙ",
            height=36,
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            command=self._calculate_variable,
        ).grid(row=4, column=3, columnspan=3, padx=(6, 16), pady=(0, 12), sticky="ew")

        self._var_formula_widget = LatexFormulaWidget(
            top_card,
            height=88,
            fontsize=20,
            appearance_mode=self.app.appearance_mode,
        )
        self._var_formula_widget.set_formula(
            r"$V_0 = \sum_{k=0}^{n} (1 + i)^{-k} A_k \qquad ; \qquad V_n = \sum_{k=0}^{n} (1 + i)^{n-k} A_k$"
        )
        self._var_formula_widget.grid(row=5, column=0, columnspan=6, padx=16, pady=(0, 12), sticky="ew")

        # Tableau des flux (Treeview)
        table_card = ctk.CTkFrame(
            frame,
            fg_color=COLORS["bg_card"],
            corner_radius=10,
            border_width=1,
            border_color=COLORS["border"],
        )
        table_card.grid(row=1, column=0, sticky="nsew", pady=(0, 12))
        table_card.grid_columnconfigure(0, weight=1)
        table_card.grid_rowconfigure(0, weight=1)

        cols = ("k", "amount", "pv_contrib", "fv_contrib")
        self._var_tree = ttk.Treeview(
            table_card, columns=cols, show="headings", style="Finance.Treeview", selectmode="extended"
        )
        self._var_tree.heading("k", text="Date k")
        self._var_tree.heading("amount", text="Flux Aₖ")
        self._var_tree.heading("pv_contrib", text="Valeur actualisée (t = 0)")
        self._var_tree.heading("fv_contrib", text="Valeur capitalisée (t = n)")
        self._var_tree.column("k", width=95, anchor="center")
        self._var_tree.column("amount", width=210, anchor="e")
        self._var_tree.column("pv_contrib", width=240, anchor="e")
        self._var_tree.column("fv_contrib", width=240, anchor="e")

        vsb = ttk.Scrollbar(table_card, orient="vertical", command=self._var_tree.yview)
        self._var_tree.configure(yscrollcommand=vsb.set)
        self._var_tree.grid(row=0, column=0, sticky="nsew", padx=(10, 0), pady=10)
        vsb.grid(row=0, column=1, sticky="ns", padx=(0, 10), pady=10)
        apply_treeview_row_tags(self._var_tree, self.app.appearance_mode)

        # Cartes KPI résultats variables
        kpi_bar = ctk.CTkFrame(frame, fg_color="transparent")
        kpi_bar.grid(row=2, column=0, sticky="ew")
        for col in range(4):
            kpi_bar.grid_columnconfigure(col, weight=1)

        c1, self._var_kpi_v0 = make_kpi_card(kpi_bar, "Valeur actuelle (V₀)", "—", accent=True)
        c1.grid(row=0, column=0, padx=(0, 6), sticky="ew")
        c2, self._var_kpi_vn = make_kpi_card(kpi_bar, "Valeur acquise (Vₙ)", "—", accent=True)
        c2.grid(row=0, column=1, padx=4, sticky="ew")
        c3, self._var_kpi_sum = make_kpi_card(kpi_bar, "Total des flux (Σ Aₖ)", "—")
        c3.grid(row=0, column=2, padx=4, sticky="ew")
        c4, self._var_kpi_int = make_kpi_card(kpi_bar, "Intérêts de capitalisation", "—")
        c4.grid(row=0, column=3, padx=(6, 0), sticky="ew")

        return frame

    def _add_var_cashflow(self) -> None:
        try:
            k = parse_int(self._var_k_entry.get(), "La date k", min_value=0)
            amount = parse_float(self._var_amt_entry.get(), "Le montant A_k")
            self._var_cashflows.append((k, amount))
            self._var_cashflows.sort(key=lambda item: item[0])
            self._var_k_entry.delete(0, "end")
            self._var_amt_entry.delete(0, "end")
            self._last_var_result = None
            self._refresh_var_tree()
        except ValueError as exc:
            self.app.show_error("Erreur de saisie", str(exc))

    def _delete_var_cashflow(self) -> None:
        selection = self._var_tree.selection()
        if not selection:
            return
        indices = sorted((self._var_tree.index(item) for item in selection), reverse=True)
        for idx in indices:
            if 0 <= idx < len(self._var_cashflows):
                self._var_cashflows.pop(idx)
        self._last_var_result = None
        self._refresh_var_tree()

    def _clear_var_cashflows(self) -> None:
        self._var_cashflows.clear()
        self._last_var_result = None
        self._refresh_var_tree()

    def _load_var_example(self) -> None:
        self._var_cashflows = [(0, 1000.0), (1, 1500.0), (2, 2000.0), (4, 500.0)]
        self._var_rate_entry.delete(0, "end")
        self._var_rate_entry.insert(0, "6")
        self._var_horizon_entry.delete(0, "end")
        self._calculate_variable()

    def _calculate_variable(self) -> None:
        try:
            rate = parse_rate_percent(self._var_rate_entry.get(), "Le taux périodique i")
            raw_h = self._var_horizon_entry.get().strip()
            horizon = parse_int(raw_h, "L'horizon n", min_value=0) if raw_h else None
            res = evaluate_variable_annuities(self._var_cashflows, rate, horizon=horizon)
            self._last_var_result = res
            self._refresh_var_tree()
            self._render_variable_kpis()
            self.app.set_active_formula(res.formula_info)
        except ValueError as exc:
            self.app.show_error("Erreur de calcul", str(exc))

    def _refresh_var_tree(self) -> None:
        for item in self._var_tree.get_children():
            self._var_tree.delete(item)
        res = self._last_var_result
        for idx, (k, amt) in enumerate(self._var_cashflows):
            tag = "odd" if idx % 2 == 1 else "even"
            if res is not None:
                pv_c = self.app.fmt_money(amt * ((1.0 + res.periodic_rate) ** (-k)))
                fv_c = self.app.fmt_money(amt * ((1.0 + res.periodic_rate) ** (res.horizon - k)))
            else:
                pv_c = "—"
                fv_c = "—"
            self._var_tree.insert(
                "", "end", values=(str(k), self.app.fmt_money(amt), pv_c, fv_c), tags=(tag,)
            )

    def _render_variable_kpis(self) -> None:
        res = self._last_var_result
        if res is None:
            return
        self._var_kpi_v0.configure(text=self.app.fmt_money(res.v0))
        self._var_kpi_vn.configure(text=self.app.fmt_money(res.vn))
        self._var_kpi_sum.configure(text=self.app.fmt_money(res.total_payments))
        self._var_kpi_int.configure(text=self.app.fmt_money(res.capitalization_interest))

    # ------------------------------------------------------------------
    # Sous-section 3 : Convertisseur de taux & Intérêts composés
    # ------------------------------------------------------------------

    def _build_converter_section(self, parent: ctk.CTkBaseClass) -> ctk.CTkScrollableFrame:
        frame = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        frame.grid_columnconfigure(0, weight=1)

        # Carte 1 : Convertisseur de taux
        conv_card = ctk.CTkFrame(
            frame,
            fg_color=COLORS["bg_card"],
            corner_radius=10,
            border_width=1,
            border_color=COLORS["border"],
        )
        conv_card.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        for col in range(4):
            conv_card.grid_columnconfigure(col, weight=1)

        ctk.CTkLabel(
            conv_card,
            text="Convertisseur de taux d'intérêt (Équivalent vs Proportionnel)",
            font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"),
            text_color=COLORS["text_primary"],
            anchor="w",
        ).grid(row=0, column=0, columnspan=4, padx=16, pady=(12, 8), sticky="w")

        ctk.CTkLabel(conv_card, text="Sens de conversion :", anchor="w").grid(
            row=1, column=0, padx=16, pady=(2, 2), sticky="w"
        )
        self._conv_dir_var = ctk.StringVar(value="Annuel → Périodique")
        ctk.CTkOptionMenu(
            conv_card,
            values=["Annuel → Périodique", "Périodique → Annuel"],
            variable=self._conv_dir_var,
        ).grid(row=2, column=0, padx=16, pady=(0, 10), sticky="ew")

        ctk.CTkLabel(conv_card, text="Taux saisi (%) :", anchor="w").grid(
            row=1, column=1, padx=10, pady=(2, 2), sticky="w"
        )
        self._conv_rate_entry = ctk.CTkEntry(conv_card, placeholder_text="ex. 8")
        self._conv_rate_entry.insert(0, "8")
        self._conv_rate_entry.grid(row=2, column=1, padx=10, pady=(0, 10), sticky="ew")

        ctk.CTkLabel(conv_card, text="Périodicité cible / source :", anchor="w").grid(
            row=1, column=2, padx=10, pady=(2, 2), sticky="w"
        )
        self._conv_per_var = ctk.StringVar(value=Periodicity.QUARTERLY.label_fr)
        ctk.CTkOptionMenu(
            conv_card,
            values=list(_PERIODICITY_MAP.keys()),
            variable=self._conv_per_var,
        ).grid(row=2, column=2, padx=10, pady=(0, 10), sticky="ew")

        ctk.CTkButton(
            conv_card,
            text="Convertir",
            height=34,
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            command=self._refresh_converter_table,
        ).grid(row=2, column=3, padx=(10, 16), pady=(0, 10), sticky="ew")

        self._conv_summary_lbl = ctk.CTkLabel(
            conv_card,
            text="",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            text_color=COLORS["accent"],
            anchor="w",
        )
        self._conv_summary_lbl.grid(row=3, column=0, columnspan=4, padx=16, pady=(0, 8), sticky="w")

        self._conv_formula_widget = LatexFormulaWidget(
            conv_card,
            height=88,
            fontsize=20,
            appearance_mode=self.app.appearance_mode,
        )
        self._conv_formula_widget.grid(row=4, column=0, columnspan=4, padx=16, pady=(0, 10), sticky="ew")

        # Tableau récapitulatif des 5 périodicités
        cols = ("periodicity", "equiv", "prop")
        self._conv_tree = ttk.Treeview(
            conv_card, columns=cols, show="headings", height=6, style="Finance.Treeview"
        )
        self._conv_tree.heading("periodicity", text="Périodicité")
        self._conv_tree.heading("equiv", text="Taux équivalent (par défaut)")
        self._conv_tree.heading("prop", text="Taux proportionnel")
        self._conv_tree.column("periodicity", width=250, anchor="w")
        self._conv_tree.column("equiv", width=230, anchor="e")
        self._conv_tree.column("prop", width=230, anchor="e")
        self._conv_tree.grid(row=5, column=0, columnspan=4, padx=16, pady=(0, 14), sticky="ew")
        apply_treeview_row_tags(self._conv_tree, self.app.appearance_mode)

        # Carte 2 : Capitalisation / Actualisation simple (intérêts composés)
        ci_card = ctk.CTkFrame(
            frame,
            fg_color=COLORS["bg_card"],
            corner_radius=10,
            border_width=1,
            border_color=COLORS["border"],
        )
        ci_card.grid(row=1, column=0, sticky="ew")
        for col in range(5):
            ci_card.grid_columnconfigure(col, weight=1)

        ctk.CTkLabel(
            ci_card,
            text="Capitalisation & Actualisation à intérêts composés (flux unique)",
            font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"),
            text_color=COLORS["text_primary"],
            anchor="w",
        ).grid(row=0, column=0, columnspan=5, padx=16, pady=(12, 8), sticky="w")

        ctk.CTkLabel(ci_card, text="Opération :", anchor="w").grid(row=1, column=0, padx=(16, 6), sticky="w")
        self._ci_op_var = ctk.StringVar(value="Capitalisation (V₀ → Vₙ)")
        ctk.CTkOptionMenu(
            ci_card,
            values=["Capitalisation (V₀ → Vₙ)", "Actualisation (Vₙ → V₀)"],
            variable=self._ci_op_var,
        ).grid(row=2, column=0, padx=(16, 6), pady=(0, 12), sticky="ew")

        ctk.CTkLabel(ci_card, text="Montant (V₀ ou Vₙ) :", anchor="w").grid(row=1, column=1, padx=6, sticky="w")
        self._ci_amt_entry = ctk.CTkEntry(ci_card, placeholder_text="10000")
        self._ci_amt_entry.insert(0, "10000")
        self._ci_amt_entry.grid(row=2, column=1, padx=6, pady=(0, 12), sticky="ew")

        ctk.CTkLabel(ci_card, text="Taux périodique i (%) :", anchor="w").grid(row=1, column=2, padx=6, sticky="w")
        self._ci_rate_entry = ctk.CTkEntry(ci_card, placeholder_text="8")
        self._ci_rate_entry.insert(0, "8")
        self._ci_rate_entry.grid(row=2, column=2, padx=6, pady=(0, 12), sticky="ew")

        ctk.CTkLabel(ci_card, text="Nombre de périodes n :", anchor="w").grid(row=1, column=3, padx=6, sticky="w")
        self._ci_n_entry = ctk.CTkEntry(ci_card, placeholder_text="5")
        self._ci_n_entry.insert(0, "5")
        self._ci_n_entry.grid(row=2, column=3, padx=6, pady=(0, 12), sticky="ew")

        ctk.CTkButton(
            ci_card,
            text="Calculer",
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            command=self._calculate_compound_interest,
        ).grid(row=2, column=4, padx=(6, 16), pady=(0, 12), sticky="ew")

        self._ci_res_lbl = ctk.CTkLabel(
            ci_card,
            text="Résultat : —",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            text_color=COLORS["accent"],
            anchor="w",
        )
        self._ci_res_lbl.grid(row=3, column=0, columnspan=5, padx=16, pady=(0, 14), sticky="w")

        return frame

    def _refresh_converter_table(self) -> None:
        try:
            rate = parse_rate_percent(self._conv_rate_entry.get(), "Le taux saisi")
            periodicity = _PERIODICITY_MAP[self._conv_per_var.get()]
            direction = self._conv_dir_var.get()

            if direction == "Annuel → Périodique":
                annual_rate = rate
                res_eq = convert_rate_detailed(annual_rate, periodicity, RateConvention.EQUIVALENT)
                res_pr = convert_rate_detailed(annual_rate, periodicity, RateConvention.PROPORTIONAL)
                self._conv_summary_lbl.configure(
                    text=(
                        f"{periodicity.label_fr} — "
                        f"Équivalent : {format_rate(res_eq.periodic_rate, 6)}   |   "
                        f"Proportionnel : {format_rate(res_pr.periodic_rate, 6)}"
                    )
                )
                self._conv_formula_widget.set_formula(
                    rf"{res_eq.formula_info.latex[:-1]} \qquad ; \qquad {res_pr.formula_info.latex[1:]}"
                )
                self.app.set_active_formula(res_eq.formula_info)
            else:
                annual_eq = periodic_to_annual_rate(rate, periodicity, RateConvention.EQUIVALENT)
                annual_pr = periodic_to_annual_rate(rate, periodicity, RateConvention.PROPORTIONAL)
                annual_rate = annual_eq
                if periodicity.is_multi_year:
                    m = int(round(periodicity.years_per_period))
                    inv_latex = rf"$t = (1 + t^{{({m})}})^{{\frac{{1}}{{{m}}}}} - 1 \qquad ; \qquad i = \frac{{i^{{({m})}}}}{{{m}}}$"
                elif periodicity is Periodicity.ANNUAL:
                    inv_latex = r"$t = i$"
                else:
                    k = int(round(periodicity.periods_per_year))
                    inv_latex = rf"$t = (1 + t_{{{k}}})^{{{k}}} - 1 \qquad ; \qquad i = {k} \cdot i_{{{k}}}$"
                self._conv_formula_widget.set_formula(inv_latex)
                self._conv_summary_lbl.configure(
                    text=(
                        f"Depuis taux {periodicity.value} {format_rate(rate, 4)} — "
                        f"Taux annuel équivalent : {format_rate(annual_eq, 6)}   |   "
                        f"Taux annuel proportionnel : {format_rate(annual_pr, 6)}"
                    )
                )

            for item in self._conv_tree.get_children():
                self._conv_tree.delete(item)
            for idx, per in enumerate(Periodicity):
                eq_r = annual_to_periodic_rate(annual_rate, per, RateConvention.EQUIVALENT)
                pr_r = annual_to_periodic_rate(annual_rate, per, RateConvention.PROPORTIONAL)
                tag = "odd" if idx % 2 == 1 else "even"
                self._conv_tree.insert(
                    "",
                    "end",
                    values=(per.label_fr, format_rate(eq_r, 6), format_rate(pr_r, 6)),
                    tags=(tag,),
                )
        except ValueError as exc:
            self.app.show_error("Erreur de conversion", str(exc))

    def _calculate_compound_interest(self) -> None:
        try:
            amount = parse_float(self._ci_amt_entry.get(), "Le montant", min_value=0.0, strict_min=True)
            rate = parse_rate_percent(self._ci_rate_entry.get(), "Le taux i")
            n = parse_float(self._ci_n_entry.get(), "Le nombre de périodes n", min_value=0.0)
            if self._ci_op_var.get().startswith("Capitalisation"):
                val = capitalize(amount, rate, n)
                self._ci_res_lbl.configure(
                    text=f"Vₙ = {self.app.fmt_money(val)}   (intérêts générés : {self.app.fmt_money(val - amount)})"
                )
            else:
                val = discount(amount, rate, n)
                self._ci_res_lbl.configure(
                    text=f"V₀ = {self.app.fmt_money(val)}   (escompte / actualisation : {self.app.fmt_money(amount - val)})"
                )
        except ValueError as exc:
            self.app.show_error("Erreur de calcul", str(exc))

    # ------------------------------------------------------------------
    # Synchronisation devise / thème
    # ------------------------------------------------------------------

    def on_currency_changed(self) -> None:
        self._render_constant_result()
        self._refresh_var_tree()
        self._render_variable_kpis()

    def on_theme_changed(self, mode: str) -> None:
        apply_treeview_row_tags(self._var_tree, mode)
        apply_treeview_row_tags(self._conv_tree, mode)
        self._const_formula_widget.set_theme(mode)
        self._var_formula_widget.set_theme(mode)
        self._conv_formula_widget.set_theme(mode)
