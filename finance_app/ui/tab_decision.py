"""Onglet 3 : Outils d'Aide à la Décision (Comparateur d'offres, Refinancement, Achat vs Location)."""

from __future__ import annotations

from tkinter import filedialog, ttk
from typing import TYPE_CHECKING, Dict, List, Optional, Tuple

import customtkinter as ctk

from core.exporter import export_schedule_to_excel, export_schedule_to_pdf
from core.loan_engine import (
    build_loan_schedule,
    compare_buy_vs_rent,
    compare_loan_offers,
    simulate_refinancing,
)
from core.models import (
    AnnuityTiming,
    BuyVsRentResult,
    LoanComparisonResult,
    LoanMode,
    LoanSchedule,
    Periodicity,
    RateConvention,
    RefinancingResult,
)
from core.validators import format_rate, parse_float, parse_int, parse_rate_percent
from ui import COLORS, LatexFormulaWidget, apply_treeview_row_tags, make_kpi_card

if TYPE_CHECKING:
    from ui.app_window import AppWindow


_PERIODICITY_MAP: Dict[str, Periodicity] = {p.label_fr: p for p in Periodicity}
_CONVENTION_MAP: Dict[str, RateConvention] = {c.label_fr: c for c in RateConvention}
_TIMING_MAP: Dict[str, AnnuityTiming] = {t.label_fr: t for t in AnnuityTiming}

_OFFER_MODES: Dict[str, LoanMode] = {
    LoanMode.CONSTANT_ANNUITY.label_fr: LoanMode.CONSTANT_ANNUITY,
    LoanMode.CONSTANT_AMORTIZATION.label_fr: LoanMode.CONSTANT_AMORTIZATION,
    LoanMode.IN_FINE.label_fr: LoanMode.IN_FINE,
    LoanMode.GEOMETRIC_ANNUITY.label_fr: LoanMode.GEOMETRIC_ANNUITY,
    LoanMode.GEOMETRIC_AMORTIZATION.label_fr: LoanMode.GEOMETRIC_AMORTIZATION,
}

_REFI_NEW_MODES: Dict[str, LoanMode] = {
    LoanMode.CONSTANT_AMORTIZATION.label_fr: LoanMode.CONSTANT_AMORTIZATION,
    LoanMode.CONSTANT_ANNUITY.label_fr: LoanMode.CONSTANT_ANNUITY,
    LoanMode.IN_FINE.label_fr: LoanMode.IN_FINE,
}


class DecisionTab(ctk.CTkFrame):
    """Onglet 3 : Comparateur multi-offres, Remboursement anticipé/Refinancement, Achat vs Location."""

    def __init__(self, parent: ctk.CTkBaseClass, app: AppWindow) -> None:
        super().__init__(parent, fg_color=COLORS["bg_main"], corner_radius=0)
        self.app = app

        self._last_comp: Optional[LoanComparisonResult] = None
        self._last_refi: Optional[RefinancingResult] = None
        self._last_bvr: Optional[BuyVsRentResult] = None

        self._build_ui()

    # ------------------------------------------------------------------
    # Construction globale
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=20, pady=(16, 8))
        header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            header,
            text="Outils d'Aide à la Décision Financière",
            font=ctk.CTkFont(family="Segoe UI", size=20, weight="bold"),
            text_color=COLORS["text_primary"],
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

        self._seg = ctk.CTkSegmentedButton(
            header,
            values=["Comparateur d'offres", "Anticipation & Refinancement", "Achat vs Location"],
            command=self._switch_section,
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
        )
        self._seg.set("Comparateur d'offres")
        self._seg.grid(row=0, column=1, sticky="e")

        self._stack = ctk.CTkFrame(self, fg_color="transparent")
        self._stack.grid(row=1, column=0, sticky="nsew", padx=20, pady=(4, 16))
        self._stack.grid_columnconfigure(0, weight=1)
        self._stack.grid_rowconfigure(0, weight=1)

        self._view_comp = self._build_comparator_section(self._stack)
        self._view_refi = self._build_refinancing_section(self._stack)
        self._view_bvr = self._build_buy_vs_rent_section(self._stack)

        self._section_views: Dict[str, ctk.CTkBaseClass] = {
            "Comparateur d'offres": self._view_comp,
            "Anticipation & Refinancement": self._view_refi,
            "Achat vs Location": self._view_bvr,
        }
        for view in self._section_views.values():
            view.grid(row=0, column=0, sticky="nsew")
            view.grid_remove()

        self._switch_section("Comparateur d'offres")

    def _switch_section(self, name: str) -> None:
        for key, view in self._section_views.items():
            if key == name:
                view.grid(row=0, column=0, sticky="nsew")
            else:
                view.grid_remove()

    # ------------------------------------------------------------------
    # Outil 1 : Comparateur d'offres d'emprunt (jusqu'à 3 organismes)
    # ------------------------------------------------------------------

    def _build_comparator_section(self, parent: ctk.CTkBaseClass) -> ctk.CTkScrollableFrame:
        frame = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        frame.grid_columnconfigure(0, weight=1)

        # Barre Capital partagé + Preset TD05 Ex 4
        top_bar = ctk.CTkFrame(
            frame,
            fg_color=COLORS["bg_card"],
            corner_radius=10,
            border_width=1,
            border_color=COLORS["border"],
        )
        top_bar.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        top_bar.grid_columnconfigure(2, weight=1)

        ctk.CTkLabel(
            top_bar,
            text="Capital commun C₀ :",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
        ).grid(row=0, column=0, padx=(14, 6), pady=10, sticky="w")

        self._comp_c0_entry = ctk.CTkEntry(top_bar, width=150, placeholder_text="60000")
        self._comp_c0_entry.insert(0, "60000")
        self._comp_c0_entry.grid(row=0, column=1, padx=6, pady=10, sticky="w")

        ctk.CTkButton(
            top_bar,
            text="Charger exemple TD05 Ex 4 (Org 1 vs Org 2)",
            fg_color="#0F766E",
            hover_color="#115E59",
            command=self._load_td05_ex4_preset,
        ).grid(row=0, column=2, padx=10, pady=10, sticky="e")

        ctk.CTkButton(
            top_bar,
            text="Comparer les offres",
            width=165,
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            command=self._run_comparison,
        ).grid(row=0, column=3, padx=(4, 14), pady=10)

        # 3 cartes d'offres côte à côte
        offers_row = ctk.CTkFrame(frame, fg_color="transparent")
        offers_row.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        for col in range(3):
            offers_row.grid_columnconfigure(col, weight=1)

        self._offer_widgets: List[Dict[str, object]] = []
        defaults = [
            {
                "name": "Organisme 1",
                "enabled": True,
                "mode": LoanMode.CONSTANT_ANNUITY.label_fr,
                "n": "8",
                "per": Periodicity.ANNUAL.label_fr,
                "conv": RateConvention.EQUIVALENT.label_fr,
                "rate_type": "Taux annuel converti",
                "rate": "8",
                "growth": "0",
            },
            {
                "name": "Organisme 2",
                "enabled": True,
                "mode": LoanMode.CONSTANT_ANNUITY.label_fr,
                "n": "4",
                "per": Periodicity.BIENNIAL.label_fr,
                "conv": RateConvention.EQUIVALENT.label_fr,
                "rate_type": "Taux annuel converti",
                "rate": "8",
                "growth": "0",
            },
            {
                "name": "Organisme 3",
                "enabled": False,
                "mode": LoanMode.CONSTANT_AMORTIZATION.label_fr,
                "n": "8",
                "per": Periodicity.ANNUAL.label_fr,
                "conv": RateConvention.EQUIVALENT.label_fr,
                "rate_type": "Taux annuel converti",
                "rate": "8.5",
                "growth": "0",
            },
        ]

        for idx, cfg in enumerate(defaults):
            pad_l = 0 if idx == 0 else 6
            pad_r = 0 if idx == 2 else 6
            card = ctk.CTkFrame(
                offers_row,
                fg_color=COLORS["bg_card"],
                corner_radius=10,
                border_width=1,
                border_color=COLORS["border"],
            )
            card.grid(row=0, column=idx, sticky="nsew", padx=(pad_l, pad_r))
            card.grid_columnconfigure(1, weight=1)

            enabled_var = ctk.BooleanVar(value=bool(cfg["enabled"]))
            if idx == 2:
                ctk.CTkCheckBox(
                    card,
                    text="Activer l'offre 3",
                    variable=enabled_var,
                    font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
                ).grid(row=0, column=0, columnspan=2, padx=12, pady=(10, 6), sticky="w")
            else:
                ctk.CTkLabel(
                    card,
                    text=f"Offre {idx + 1}",
                    font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
                    text_color=COLORS["accent"],
                ).grid(row=0, column=0, columnspan=2, padx=12, pady=(10, 6), sticky="w")

            def _row_field(r: int, label_txt: str, widget: ctk.CTkBaseClass) -> None:
                ctk.CTkLabel(card, text=label_txt, font=ctk.CTkFont(family="Segoe UI", size=13), anchor="w").grid(
                    row=r, column=0, padx=(12, 6), pady=4, sticky="w"
                )
                widget.grid(row=r, column=1, padx=(0, 12), pady=4, sticky="ew")

            name_e = ctk.CTkEntry(card)
            name_e.insert(0, str(cfg["name"]))
            _row_field(1, "Nom :", name_e)

            mode_v = ctk.StringVar(value=str(cfg["mode"]))
            mode_m = ctk.CTkOptionMenu(card, values=list(_OFFER_MODES.keys()), variable=mode_v, dynamic_resizing=False)
            _row_field(2, "Mode :", mode_m)

            n_e = ctk.CTkEntry(card)
            n_e.insert(0, str(cfg["n"]))
            _row_field(3, "Durée n :", n_e)

            per_v = ctk.StringVar(value=str(cfg["per"]))
            per_m = ctk.CTkOptionMenu(card, values=list(_PERIODICITY_MAP.keys()), variable=per_v, dynamic_resizing=False)
            _row_field(4, "Périodicité :", per_m)

            conv_v = ctk.StringVar(value=str(cfg["conv"]))
            conv_m = ctk.CTkOptionMenu(card, values=list(_CONVENTION_MAP.keys()), variable=conv_v, dynamic_resizing=False)
            _row_field(5, "Convention :", conv_m)

            rt_v = ctk.StringVar(value=str(cfg["rate_type"]))
            rt_m = ctk.CTkOptionMenu(
                card, values=["Taux annuel converti", "Taux périodique direct"], variable=rt_v, dynamic_resizing=False
            )
            _row_field(6, "Type taux :", rt_m)

            rate_e = ctk.CTkEntry(card)
            rate_e.insert(0, str(cfg["rate"]))
            _row_field(7, "Taux (%) :", rate_e)

            growth_e = ctk.CTkEntry(card)
            growth_e.insert(0, str(cfg["growth"]))
            _row_field(8, "Croiss. t/k % :", growth_e)
            card.grid_rowconfigure(9, minsize=8)

            self._offer_widgets.append(
                {
                    "enabled": enabled_var,
                    "name": name_e,
                    "mode": mode_v,
                    "n": n_e,
                    "per": per_v,
                    "conv": conv_v,
                    "rate_type": rt_v,
                    "rate": rate_e,
                    "growth": growth_e,
                }
            )

        # Bannière verdict comparaison + tableau récapitulatif
        self._comp_verdict_lbl = ctk.CTkLabel(
            frame,
            text="Cliquez sur « Comparer les offres » ou chargez l'exemple TD05 Ex 4.",
            fg_color=COLORS["bg_card_alt"],
            text_color=COLORS["text_primary"],
            corner_radius=8,
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            anchor="w",
            padx=14,
            pady=10,
        )
        self._comp_verdict_lbl.grid(row=2, column=0, sticky="ew", pady=(0, 10))

        comp_table_card = ctk.CTkFrame(
            frame,
            fg_color=COLORS["bg_card"],
            corner_radius=10,
            border_width=1,
            border_color=COLORS["border"],
        )
        comp_table_card.grid(row=3, column=0, sticky="ew")
        comp_table_card.grid_columnconfigure(0, weight=1)

        cols = ("name", "mode", "n", "rate", "a1", "an", "interest", "total", "status")
        self._comp_tree = ttk.Treeview(
            comp_table_card, columns=cols, show="headings", height=5, style="Finance.Treeview"
        )
        headers = [
            ("name", "Organisme", 150, "w"),
            ("mode", "Mode", 190, "w"),
            ("n", "n", 60, "center"),
            ("rate", "Taux pér.", 105, "e"),
            ("a1", "1ère annuité", 145, "e"),
            ("an", "Dern. annuité", 145, "e"),
            ("interest", "Total intérêts", 155, "e"),
            ("total", "Coût total", 155, "e"),
            ("status", "Verdict", 125, "center"),
        ]
        for col_id, txt, w, anc in headers:
            self._comp_tree.heading(col_id, text=txt)
            self._comp_tree.column(col_id, width=w, anchor=anc)
        self._comp_tree.grid(row=0, column=0, sticky="ew", padx=10, pady=10)
        apply_treeview_row_tags(self._comp_tree, self.app.appearance_mode)

        return frame

    def _load_td05_ex4_preset(self) -> None:
        self._comp_c0_entry.delete(0, "end")
        self._comp_c0_entry.insert(0, "60000")

        o1 = self._offer_widgets[0]
        o1["name"].delete(0, "end")  # type: ignore[union-attr]
        o1["name"].insert(0, "Organisme 1 (Annuel)")  # type: ignore[union-attr]
        o1["mode"].set(LoanMode.CONSTANT_ANNUITY.label_fr)  # type: ignore[union-attr]
        o1["n"].delete(0, "end")  # type: ignore[union-attr]
        o1["n"].insert(0, "8")  # type: ignore[union-attr]
        o1["per"].set(Periodicity.ANNUAL.label_fr)  # type: ignore[union-attr]
        o1["conv"].set(RateConvention.EQUIVALENT.label_fr)  # type: ignore[union-attr]
        o1["rate_type"].set("Taux annuel converti")  # type: ignore[union-attr]
        o1["rate"].delete(0, "end")  # type: ignore[union-attr]
        o1["rate"].insert(0, "8")  # type: ignore[union-attr]

        o2 = self._offer_widgets[1]
        o2["name"].delete(0, "end")  # type: ignore[union-attr]
        o2["name"].insert(0, "Organisme 2 (Biennal)")  # type: ignore[union-attr]
        o2["mode"].set(LoanMode.CONSTANT_ANNUITY.label_fr)  # type: ignore[union-attr]
        o2["n"].delete(0, "end")  # type: ignore[union-attr]
        o2["n"].insert(0, "4")  # type: ignore[union-attr]
        o2["per"].set(Periodicity.BIENNIAL.label_fr)  # type: ignore[union-attr]
        o2["conv"].set(RateConvention.EQUIVALENT.label_fr)  # type: ignore[union-attr]
        o2["rate_type"].set("Taux annuel converti")  # type: ignore[union-attr]
        o2["rate"].delete(0, "end")  # type: ignore[union-attr]
        o2["rate"].insert(0, "8")  # type: ignore[union-attr]

        self._offer_widgets[2]["enabled"].set(False)  # type: ignore[union-attr]
        self._run_comparison()

    def _run_comparison(self) -> None:
        try:
            principal = parse_float(self._comp_c0_entry.get(), "Le capital C_0", min_value=0.0, strict_min=True)
            offers: List[Tuple[str, LoanSchedule]] = []

            for idx, w in enumerate(self._offer_widgets, start=1):
                if idx == 3 and not w["enabled"].get():  # type: ignore[union-attr]
                    continue
                name = w["name"].get().strip() or f"Organisme {idx}"  # type: ignore[union-attr]
                mode = _OFFER_MODES[w["mode"].get()]  # type: ignore[union-attr]
                n = parse_int(w["n"].get(), f"Durée n ({name})", min_value=1, max_value=1200)  # type: ignore[union-attr]
                per = _PERIODICITY_MAP[w["per"].get()]  # type: ignore[union-attr]
                conv = _CONVENTION_MAP[w["conv"].get()]  # type: ignore[union-attr]
                is_annual = w["rate_type"].get() == "Taux annuel converti"  # type: ignore[union-attr]
                rate = parse_rate_percent(w["rate"].get(), f"Taux ({name})")  # type: ignore[union-attr]
                growth = None
                if mode in (LoanMode.GEOMETRIC_ANNUITY, LoanMode.GEOMETRIC_AMORTIZATION):
                    growth = parse_rate_percent(
                        w["growth"].get(), f"Croissance ({name})", allow_negative=True  # type: ignore[union-attr]
                    )

                sched = build_loan_schedule(
                    principal=principal,
                    mode=mode,
                    periods=n,
                    periodic_rate=None if is_annual else rate,
                    annual_rate=rate if is_annual else None,
                    periodicity=per,
                    rate_convention=conv,
                    growth_rate=growth,
                    label=name,
                )
                offers.append((name, sched))

            res = compare_loan_offers(offers)
            self._last_comp = res
            self._render_comparison()
            self.app.set_active_comparison(res)
        except ValueError as exc:
            self.app.show_error("Erreur de comparaison", str(exc))

    def _render_comparison(self) -> None:
        res = self._last_comp
        if res is None:
            return
        self._comp_verdict_lbl.configure(
            text=(
                f"Meilleure offre : {res.best_offer_name}   |   "
                f"Économie maximale par rapport à l'offre la plus coûteuse : {self.app.fmt_money(res.max_savings)}"
            ),
            fg_color=COLORS["success_bg"],
            text_color=COLORS["success"],
        )
        for item in self._comp_tree.get_children():
            self._comp_tree.delete(item)
        for idx, it in enumerate(res.items):
            tag = "best" if it.is_best else ("odd" if idx % 2 == 1 else "even")
            self._comp_tree.insert(
                "",
                "end",
                values=(
                    it.name,
                    it.schedule.mode.label_fr,
                    str(it.schedule.periods),
                    format_rate(it.schedule.periodic_rate, 4),
                    self.app.fmt_money(it.first_annuity),
                    self.app.fmt_money(it.last_annuity),
                    self.app.fmt_money(it.total_interest),
                    self.app.fmt_money(it.total_cost),
                    "★ Meilleure" if it.is_best else "",
                ),
                tags=(tag,),
            )

    # ------------------------------------------------------------------
    # Outil 2 : Remboursement par anticipation & Refinancement (TD05 Ex 5)
    # ------------------------------------------------------------------

    def _build_refinancing_section(self, parent: ctk.CTkBaseClass) -> ctk.CTkScrollableFrame:
        frame = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        frame.grid_columnconfigure(0, weight=1)

        # Barre Preset TD05 Ex 5
        preset_card = ctk.CTkFrame(
            frame,
            fg_color=COLORS["bg_card"],
            corner_radius=10,
            border_width=1,
            border_color=COLORS["border"],
        )
        preset_card.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        preset_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            preset_card,
            text="Simulateur de remboursement par anticipation & refinancement",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            anchor="w",
        ).grid(row=0, column=0, padx=14, pady=10, sticky="w")

        ctk.CTkButton(
            preset_card,
            text="Charger exemple TD05 Ex 5",
            fg_color="#0F766E",
            hover_color="#115E59",
            command=self._load_td05_ex5_preset,
        ).grid(row=0, column=1, padx=6, pady=10)

        ctk.CTkButton(
            preset_card,
            text="Simuler le refinancement",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            command=self._run_refinancing,
        ).grid(row=0, column=2, padx=(4, 14), pady=10)

        # Formulaire initial + nouveau prêt
        form = ctk.CTkFrame(
            frame,
            fg_color=COLORS["bg_card"],
            corner_radius=10,
            border_width=1,
            border_color=COLORS["border"],
        )
        form.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        for col in range(5):
            form.grid_columnconfigure(col, weight=1)

        ctk.CTkLabel(
            form, text="Emprunt initial", font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"), text_color=COLORS["accent"]
        ).grid(row=0, column=0, columnspan=5, padx=14, pady=(10, 4), sticky="w")

        ctk.CTkLabel(form, text="Capital C₀ :", anchor="w").grid(row=1, column=0, padx=(14, 6), sticky="w")
        self._refi_c0 = ctk.CTkEntry(form)
        self._refi_c0.insert(0, "100000")
        self._refi_c0.grid(row=2, column=0, padx=(14, 6), pady=(0, 8), sticky="ew")

        ctk.CTkLabel(form, text="Durée initiale n :", anchor="w").grid(row=1, column=1, padx=6, sticky="w")
        self._refi_n = ctk.CTkEntry(form)
        self._refi_n.insert(0, "12")
        self._refi_n.grid(row=2, column=1, padx=6, pady=(0, 8), sticky="ew")

        ctk.CTkLabel(form, text="Taux initial i (%) :", anchor="w").grid(row=1, column=2, padx=6, sticky="w")
        self._refi_i1 = ctk.CTkEntry(form)
        self._refi_i1.insert(0, "13.2")
        self._refi_i1.grid(row=2, column=2, padx=6, pady=(0, 8), sticky="ew")

        ctk.CTkLabel(form, text="Mode initial :", anchor="w").grid(row=1, column=3, padx=6, sticky="w")
        self._refi_mode1 = ctk.StringVar(value=LoanMode.CONSTANT_ANNUITY.label_fr)
        ctk.CTkOptionMenu(
            form,
            values=list(_REFI_NEW_MODES.keys()),
            variable=self._refi_mode1,
            dynamic_resizing=False,
        ).grid(row=2, column=3, padx=6, pady=(0, 8), sticky="ew")

        ctk.CTkLabel(form, text="Périodicité :", anchor="w").grid(row=1, column=4, padx=(6, 14), sticky="w")
        self._refi_per = ctk.StringVar(value=Periodicity.ANNUAL.label_fr)
        ctk.CTkOptionMenu(
            form,
            values=list(_PERIODICITY_MAP.keys()),
            variable=self._refi_per,
            dynamic_resizing=False,
        ).grid(row=2, column=4, padx=(6, 14), pady=(0, 8), sticky="ew")

        ctk.CTkLabel(
            form, text="Conditions d'anticipation et du nouvel emprunt", font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"), text_color=COLORS["accent"]
        ).grid(row=3, column=0, columnspan=5, padx=14, pady=(4, 4), sticky="w")

        ctk.CTkLabel(form, text="Date d'anticipation p :", anchor="w").grid(row=4, column=0, padx=(14, 6), sticky="w")
        self._refi_p = ctk.CTkEntry(form)
        self._refi_p.insert(0, "4")
        self._refi_p.grid(row=5, column=0, padx=(14, 6), pady=(0, 12), sticky="ew")

        ctk.CTkLabel(form, text="Nouveau taux i' (%) :", anchor="w").grid(row=4, column=1, padx=6, sticky="w")
        self._refi_i2 = ctk.CTkEntry(form)
        self._refi_i2.insert(0, "11")
        self._refi_i2.grid(row=5, column=1, padx=6, pady=(0, 12), sticky="ew")

        ctk.CTkLabel(form, text="Mode du nouvel emprunt :", anchor="w").grid(row=4, column=2, columnspan=2, padx=6, sticky="w")
        self._refi_mode2 = ctk.StringVar(value=LoanMode.CONSTANT_AMORTIZATION.label_fr)
        ctk.CTkOptionMenu(
            form,
            values=list(_REFI_NEW_MODES.keys()),
            variable=self._refi_mode2,
            dynamic_resizing=False,
        ).grid(row=5, column=2, columnspan=2, padx=6, pady=(0, 12), sticky="ew")

        exp_box = ctk.CTkFrame(form, fg_color="transparent")
        exp_box.grid(row=5, column=4, padx=(6, 14), pady=(0, 12), sticky="ew")
        exp_box.grid_columnconfigure(0, weight=1)
        exp_box.grid_columnconfigure(1, weight=1)
        ctk.CTkButton(
            exp_box, text="Excel", height=28, fg_color="#15803D", hover_color="#166534", command=self._export_refi_excel
        ).grid(row=0, column=0, padx=(0, 3), sticky="ew")
        ctk.CTkButton(
            exp_box, text="PDF", height=28, fg_color="#B91C1C", hover_color="#991B1B", command=self._export_refi_pdf
        ).grid(row=0, column=1, padx=(3, 0), sticky="ew")

        # Bannière Verdict
        self._refi_verdict_lbl = ctk.CTkLabel(
            frame,
            text="Lancez une simulation ou chargez l'exemple TD05 Ex 5.",
            fg_color=COLORS["bg_card_alt"],
            text_color=COLORS["text_primary"],
            corner_radius=8,
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            anchor="w",
            padx=14,
            pady=10,
        )
        self._refi_verdict_lbl.grid(row=2, column=0, sticky="ew", pady=(0, 10))

        # KPI Refinancement (6 cartes)
        kpi_grid = ctk.CTkFrame(frame, fg_color="transparent")
        kpi_grid.grid(row=3, column=0, sticky="ew", pady=(0, 10))
        for col in range(3):
            kpi_grid.grid_columnconfigure(col, weight=1)

        c1, self._refi_k_ap = make_kpi_card(kpi_grid, "Annuité échue à p (aₚ)", "—")
        c1.grid(row=0, column=0, padx=(0, 6), pady=4, sticky="ew")
        c2, self._refi_k_cp = make_kpi_card(kpi_grid, "Capital restant dû (Cₚ)", "—")
        c2.grid(row=0, column=1, padx=4, pady=4, sticky="ew")
        c3, self._refi_k_sp = make_kpi_card(kpi_grid, "Total à verser à p (Sₚ = aₚ + Cₚ)", "—", accent=True)
        c3.grid(row=0, column=2, padx=(6, 0), pady=4, sticky="ew")

        c4, self._refi_k_rem = make_kpi_card(kpi_grid, "Décaissements restants (Initial)", "—")
        c4.grid(row=1, column=0, padx=(0, 6), pady=4, sticky="ew")
        c5, self._refi_k_new = make_kpi_card(kpi_grid, "Total du nouvel emprunt", "—")
        c5.grid(row=1, column=1, padx=4, pady=4, sticky="ew")
        c6, self._refi_k_sav = make_kpi_card(kpi_grid, "Économie nette", "—", accent=True)
        c6.grid(row=1, column=2, padx=(6, 0), pady=4, sticky="ew")

        self._refi_formula_widget = LatexFormulaWidget(
            frame,
            height=88,
            fontsize=20,
            appearance_mode=self.app.appearance_mode,
        )
        self._refi_formula_widget.set_formula(
            r"$S_p = a_p + C_p \qquad ; \qquad \mathrm{\acute{E}conomie} = \sum_{k=p+1}^{n} a_k - \sum_{k=1}^{n-p} a'_k$"
        )
        self._refi_formula_widget.grid(row=4, column=0, sticky="ew", pady=(0, 10))

        # Tableau d'amortissement du nouvel emprunt
        tbl_card = ctk.CTkFrame(
            frame,
            fg_color=COLORS["bg_card"],
            corner_radius=10,
            border_width=1,
            border_color=COLORS["border"],
        )
        tbl_card.grid(row=5, column=0, sticky="ew")
        tbl_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            tbl_card,
            text="Tableau d'amortissement du nouvel emprunt (refinancement sur n - p périodes)",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            anchor="w",
        ).grid(row=0, column=0, padx=12, pady=(10, 4), sticky="w")

        cols = ("p", "crd", "interest", "amort", "annuity")
        self._refi_tree = ttk.Treeview(
            tbl_card, columns=cols, show="headings", height=9, style="Finance.Treeview"
        )
        self._refi_tree.heading("p", text="p")
        self._refi_tree.heading("crd", text="Cₚ₋₁ (CRD début)")
        self._refi_tree.heading("interest", text="Iₚ")
        self._refi_tree.heading("amort", text="mₚ")
        self._refi_tree.heading("annuity", text="aₚ")
        self._refi_tree.column("p", width=80, anchor="center")
        self._refi_tree.column("crd", width=215, anchor="e")
        self._refi_tree.column("interest", width=185, anchor="e")
        self._refi_tree.column("amort", width=185, anchor="e")
        self._refi_tree.column("annuity", width=185, anchor="e")

        vsb = ttk.Scrollbar(tbl_card, orient="vertical", command=self._refi_tree.yview)
        self._refi_tree.configure(yscrollcommand=vsb.set)
        self._refi_tree.grid(row=1, column=0, sticky="ew", padx=(10, 0), pady=(0, 10))
        vsb.grid(row=1, column=1, sticky="ns", padx=(0, 10), pady=(0, 10))
        apply_treeview_row_tags(self._refi_tree, self.app.appearance_mode)

        return frame

    def _load_td05_ex5_preset(self) -> None:
        for entry, val in (
            (self._refi_c0, "100000"),
            (self._refi_n, "12"),
            (self._refi_i1, "13.2"),
            (self._refi_p, "4"),
            (self._refi_i2, "11"),
        ):
            entry.delete(0, "end")
            entry.insert(0, val)
        self._refi_mode1.set(LoanMode.CONSTANT_ANNUITY.label_fr)
        self._refi_mode2.set(LoanMode.CONSTANT_AMORTIZATION.label_fr)
        self._refi_per.set(Periodicity.ANNUAL.label_fr)
        self._run_refinancing()

    def _run_refinancing(self) -> None:
        try:
            c0 = parse_float(self._refi_c0.get(), "Le capital C_0", min_value=0.0, strict_min=True)
            n = parse_int(self._refi_n.get(), "La durée n", min_value=2, max_value=1200)
            i1 = parse_rate_percent(self._refi_i1.get(), "Le taux initial i")
            p = parse_int(self._refi_p.get(), "La date d'anticipation p", min_value=1, max_value=n - 1)
            i2 = parse_rate_percent(self._refi_i2.get(), "Le nouveau taux i'")
            m1 = _REFI_NEW_MODES[self._refi_mode1.get()]
            m2 = _REFI_NEW_MODES[self._refi_mode2.get()]
            per = _PERIODICITY_MAP[self._refi_per.get()]

            orig = build_loan_schedule(
                principal=c0,
                periods=n,
                mode=m1,
                periodic_rate=i1,
                periodicity=per,
                label="Emprunt initial",
            )
            res = simulate_refinancing(
                original_schedule=orig,
                repayment_period=p,
                new_periodic_rate=i2,
                new_mode=m2,
                new_periodicity=per,
            )
            self._last_refi = res
            self._render_refinancing()
            self.app.set_active_refinancing(res)
        except ValueError as exc:
            self.app.show_error("Erreur de simulation", str(exc))

    def _render_refinancing(self) -> None:
        res = self._last_refi
        if res is None:
            return

        self._refi_k_ap.configure(text=self.app.fmt_money(res.annuity_at_p))
        self._refi_k_cp.configure(text=self.app.fmt_money(res.remaining_principal_at_p))
        self._refi_k_sp.configure(text=self.app.fmt_money(res.total_due_at_p))
        self._refi_k_rem.configure(text=self.app.fmt_money(res.remaining_original_outflows))
        self._refi_k_new.configure(text=self.app.fmt_money(res.new_total_outflows))
        self._refi_k_sav.configure(text=self.app.fmt_money(res.net_savings))

        if res.is_opportune:
            self._refi_verdict_lbl.configure(
                text=(
                    f"✔ Refinancement OPPORTUN — Économie nette de {self.app.fmt_money(res.net_savings)} "
                    f"(nouveau total {self.app.fmt_money(res.new_total_outflows)} vs {self.app.fmt_money(res.remaining_original_outflows)})."
                ),
                fg_color=COLORS["success_bg"],
                text_color=COLORS["success"],
            )
        else:
            self._refi_verdict_lbl.configure(
                text=(
                    f"✖ Refinancement NON OPPORTUN — Surcoût de {self.app.fmt_money(-res.net_savings)} "
                    f"(nouveau total {self.app.fmt_money(res.new_total_outflows)} vs {self.app.fmt_money(res.remaining_original_outflows)})."
                ),
                fg_color=COLORS["danger_bg"],
                text_color=COLORS["danger"],
            )

        for item in self._refi_tree.get_children():
            self._refi_tree.delete(item)
        sched = res.new_schedule
        for idx, row in enumerate(sched.rows):
            tag = "odd" if idx % 2 == 1 else "even"
            self._refi_tree.insert(
                "",
                "end",
                values=(
                    str(row.period),
                    self.app.fmt_money(row.opening_balance),
                    self.app.fmt_money(row.interest),
                    self.app.fmt_money(row.amortization),
                    self.app.fmt_money(row.annuity),
                ),
                tags=(tag,),
            )
        self._refi_tree.insert(
            "",
            "end",
            values=(
                "Total",
                "—",
                self.app.fmt_money(sched.total_interest),
                self.app.fmt_money(sched.total_amortization),
                self.app.fmt_money(sched.total_annuities),
            ),
            tags=("total",),
        )

    def _export_refi_excel(self) -> None:
        if self._last_refi is None:
            self.app.show_error("Export impossible", "Lancez d'abord une simulation de refinancement.")
            return
        path = filedialog.asksaveasfilename(
            parent=self.app,
            title="Exporter le tableau de refinancement (Excel)",
            defaultextension=".xlsx",
            initialfile="refinancement.xlsx",
            filetypes=[("Classeur Excel", "*.xlsx")],
        )
        if not path:
            return
        try:
            out = export_schedule_to_excel(
                self._last_refi.new_schedule,
                path,
                currency=self.app.get_currency(),
                decimals=self.app.get_decimals(),
                title="Tableau d'amortissement — Nouvel emprunt (Refinancement)",
            )
            self.app.show_info("Export Excel réussi", f"Fichier enregistré :\n{out}")
        except Exception as exc:
            self.app.show_error("Erreur d'export Excel", str(exc))

    def _export_refi_pdf(self) -> None:
        if self._last_refi is None:
            self.app.show_error("Export impossible", "Lancez d'abord une simulation de refinancement.")
            return
        path = filedialog.asksaveasfilename(
            parent=self.app,
            title="Exporter le tableau de refinancement (PDF)",
            defaultextension=".pdf",
            initialfile="refinancement.pdf",
            filetypes=[("Document PDF", "*.pdf")],
        )
        if not path:
            return
        try:
            out = export_schedule_to_pdf(
                self._last_refi.new_schedule,
                path,
                currency=self.app.get_currency(),
                decimals=self.app.get_decimals(),
                title="Tableau d'amortissement - Nouvel emprunt (Refinancement)",
            )
            self.app.show_info("Export PDF réussi", f"Fichier enregistré :\n{out}")
        except Exception as exc:
            self.app.show_error("Erreur d'export PDF", str(exc))

    # ------------------------------------------------------------------
    # Outil 3 : Comparateur Achat vs Location (TD04 Ex 8 — Début de période par défaut)
    # ------------------------------------------------------------------

    def _build_buy_vs_rent_section(self, parent: ctk.CTkBaseClass) -> ctk.CTkScrollableFrame:
        frame = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        frame.grid_columnconfigure(0, weight=1)

        # En-tête + Preset TD04 Ex 8
        preset_card = ctk.CTkFrame(
            frame,
            fg_color=COLORS["bg_card"],
            corner_radius=10,
            border_width=1,
            border_color=COLORS["border"],
        )
        preset_card.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        preset_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            preset_card,
            text="Comparateur Achat (emprunt + valeur de revente) vs Location",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            anchor="w",
        ).grid(row=0, column=0, padx=14, pady=10, sticky="w")

        ctk.CTkButton(
            preset_card,
            text="Charger exemple TD04 Ex 8",
            fg_color="#0F766E",
            hover_color="#115E59",
            command=self._load_td04_ex8_preset,
        ).grid(row=0, column=1, padx=6, pady=10)

        ctk.CTkButton(
            preset_card,
            text="Comparer Achat vs Location",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            command=self._run_buy_vs_rent,
        ).grid(row=0, column=2, padx=(4, 14), pady=10)

        # Formulaire
        form = ctk.CTkFrame(
            frame,
            fg_color=COLORS["bg_card"],
            corner_radius=10,
            border_width=1,
            border_color=COLORS["border"],
        )
        form.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        for col in range(4):
            form.grid_columnconfigure(col, weight=1)

        ctk.CTkLabel(form, text="Prix d'achat (P) :", anchor="w").grid(row=0, column=0, padx=(14, 6), pady=(10, 2), sticky="w")
        self._bvr_price = ctk.CTkEntry(form)
        self._bvr_price.insert(0, "9500")
        self._bvr_price.grid(row=1, column=0, padx=(14, 6), pady=(0, 8), sticky="ew")

        ctk.CTkLabel(form, text="Apport initial (E) :", anchor="w").grid(row=0, column=1, padx=6, pady=(10, 2), sticky="w")
        self._bvr_down = ctk.CTkEntry(form)
        self._bvr_down.insert(0, "0")
        self._bvr_down.grid(row=1, column=1, padx=6, pady=(0, 8), sticky="ew")

        ctk.CTkLabel(form, text="Valeur de revente (Vᵣ) :", anchor="w").grid(row=0, column=2, padx=6, pady=(10, 2), sticky="w")
        self._bvr_resale = ctk.CTkEntry(form)
        self._bvr_resale.insert(0, "3000")
        self._bvr_resale.grid(row=1, column=2, padx=6, pady=(0, 8), sticky="ew")

        ctk.CTkLabel(form, text="Loyer périodique (L) :", anchor="w").grid(row=0, column=3, padx=(6, 14), pady=(10, 2), sticky="w")
        self._bvr_rent = ctk.CTkEntry(form)
        self._bvr_rent.insert(0, "300")
        self._bvr_rent.grid(row=1, column=3, padx=(6, 14), pady=(0, 8), sticky="ew")

        ctk.CTkLabel(form, text="Durée (n périodes) :", anchor="w").grid(row=2, column=0, padx=(14, 6), pady=(2, 2), sticky="w")
        self._bvr_n = ctk.CTkEntry(form)
        self._bvr_n.insert(0, "36")
        self._bvr_n.grid(row=3, column=0, padx=(14, 6), pady=(0, 12), sticky="ew")

        ctk.CTkLabel(form, text="Taux annuel (%) :", anchor="w").grid(row=2, column=1, padx=6, pady=(2, 2), sticky="w")
        self._bvr_rate = ctk.CTkEntry(form)
        self._bvr_rate.insert(0, "12")
        self._bvr_rate.grid(row=3, column=1, padx=6, pady=(0, 12), sticky="ew")

        ctk.CTkLabel(form, text="Périodicité & Convention :", anchor="w").grid(row=2, column=2, padx=6, pady=(2, 2), sticky="w")
        per_conv = ctk.CTkFrame(form, fg_color="transparent")
        per_conv.grid(row=3, column=2, padx=6, pady=(0, 12), sticky="ew")
        per_conv.grid_columnconfigure(0, weight=1)
        per_conv.grid_columnconfigure(1, weight=1)
        self._bvr_per = ctk.StringVar(value=Periodicity.MONTHLY.label_fr)
        ctk.CTkOptionMenu(
            per_conv, values=list(_PERIODICITY_MAP.keys()), variable=self._bvr_per, dynamic_resizing=False
        ).grid(row=0, column=0, padx=(0, 3), sticky="ew")
        self._bvr_conv = ctk.StringVar(value=RateConvention.EQUIVALENT.label_fr)
        ctk.CTkOptionMenu(
            per_conv, values=list(_CONVENTION_MAP.keys()), variable=self._bvr_conv, dynamic_resizing=False
        ).grid(row=0, column=1, padx=(3, 0), sticky="ew")

        # Début de période par défaut (conforme TD04 Ex 8)
        ctk.CTkLabel(form, text="Position des versements :", anchor="w").grid(
            row=2, column=3, padx=(6, 14), pady=(2, 2), sticky="w"
        )
        self._bvr_timing = ctk.StringVar(value=AnnuityTiming.BEGINNING_OF_PERIOD.label_fr)
        ctk.CTkOptionMenu(
            form, values=list(_TIMING_MAP.keys()), variable=self._bvr_timing, dynamic_resizing=False
        ).grid(row=3, column=3, padx=(6, 14), pady=(0, 12), sticky="ew")

        # Bannière verdict Achat vs Location
        self._bvr_verdict_lbl = ctk.CTkLabel(
            frame,
            text="Lancez le calcul ou chargez l'exemple TD04 Ex 8 (début de période par défaut).",
            fg_color=COLORS["bg_card_alt"],
            text_color=COLORS["text_primary"],
            corner_radius=8,
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            anchor="w",
            padx=14,
            pady=10,
        )
        self._bvr_verdict_lbl.grid(row=2, column=0, sticky="ew", pady=(0, 10))

        # KPI Achat vs Location (6 cartes)
        kpi = ctk.CTkFrame(frame, fg_color="transparent")
        kpi.grid(row=3, column=0, sticky="ew")
        for col in range(3):
            kpi.grid_columnconfigure(col, weight=1)

        c1, self._bvr_k_net = make_kpi_card(kpi, "Mensualité réelle nette (Achat)", "—", accent=True)
        c1.grid(row=0, column=0, padx=(0, 6), pady=4, sticky="ew")
        c2, self._bvr_k_rent = make_kpi_card(kpi, "Loyer périodique (Location)", "—")
        c2.grid(row=0, column=1, padx=4, pady=4, sticky="ew")
        c3, self._bvr_k_be = make_kpi_card(kpi, "Valeur de revente d'équilibre (Vᵣ*)", "—", accent=True)
        c3.grid(row=0, column=2, padx=(6, 0), pady=4, sticky="ew")

        c4, self._bvr_k_loan = make_kpi_card(kpi, "Mensualité d'emprunt brute", "—")
        c4.grid(row=1, column=0, padx=(0, 6), pady=4, sticky="ew")
        c5, self._bvr_k_pvb = make_kpi_card(kpi, "Coût actuel net Achat (V₀)", "—")
        c5.grid(row=1, column=1, padx=4, pady=4, sticky="ew")
        c6, self._bvr_k_pvr = make_kpi_card(kpi, "Coût actuel net Location (V₀)", "—")
        c6.grid(row=1, column=2, padx=(6, 0), pady=4, sticky="ew")

        self._bvr_formula_widget = LatexFormulaWidget(
            frame,
            height=96,
            fontsize=20,
            appearance_mode=self.app.appearance_mode,
        )
        self._bvr_formula_widget.set_formula(
            r"$V_0^{\mathrm{achat}} = P - V_r(1 + i)^{-n} \quad ; \quad V_r^* = \left(P - V_0^{\mathrm{loc}}\right)(1 + i)^n$"
        )
        self._bvr_formula_widget.grid(row=4, column=0, sticky="ew", pady=(10, 0))

        return frame

    def _load_td04_ex8_preset(self) -> None:
        for entry, val in (
            (self._bvr_price, "9500"),
            (self._bvr_down, "0"),
            (self._bvr_resale, "3000"),
            (self._bvr_rent, "300"),
            (self._bvr_n, "36"),
            (self._bvr_rate, "12"),
        ):
            entry.delete(0, "end")
            entry.insert(0, val)
        self._bvr_per.set(Periodicity.MONTHLY.label_fr)
        self._bvr_conv.set(RateConvention.EQUIVALENT.label_fr)
        self._bvr_timing.set(AnnuityTiming.BEGINNING_OF_PERIOD.label_fr)
        self._run_buy_vs_rent()

    def _run_buy_vs_rent(self) -> None:
        try:
            price = parse_float(self._bvr_price.get(), "Le prix d'achat P", min_value=0.0, strict_min=True)
            down = parse_float(self._bvr_down.get() or "0", "L'apport initial E", min_value=0.0)
            resale = parse_float(self._bvr_resale.get(), "La valeur de revente V_r", min_value=0.0)
            rent = parse_float(self._bvr_rent.get(), "Le loyer L", min_value=0.0, strict_min=True)
            n = parse_int(self._bvr_n.get(), "La durée n", min_value=1, max_value=1200)
            annual_rate = parse_rate_percent(self._bvr_rate.get(), "Le taux annuel")
            per = _PERIODICITY_MAP[self._bvr_per.get()]
            conv = _CONVENTION_MAP[self._bvr_conv.get()]
            timing = _TIMING_MAP[self._bvr_timing.get()]

            res = compare_buy_vs_rent(
                purchase_price=price,
                resale_value=resale,
                monthly_rent=rent,
                periods=n,
                annual_rate=annual_rate,
                periodicity=per,
                rate_convention=conv,
                down_payment=down,
                timing=timing,
            )
            self._last_bvr = res
            self._render_buy_vs_rent()
            self.app.set_active_buy_vs_rent(res)
        except ValueError as exc:
            self.app.show_error("Erreur de calcul", str(exc))

    def _render_buy_vs_rent(self) -> None:
        res = self._last_bvr
        if res is None:
            return
        self._bvr_k_net.configure(text=self.app.fmt_money(res.net_real_monthly_payment))
        self._bvr_k_rent.configure(text=self.app.fmt_money(res.monthly_rent))
        self._bvr_k_be.configure(text=self.app.fmt_money(res.breakeven_resale_value))
        self._bvr_k_loan.configure(text=self.app.fmt_money(res.loan_monthly_payment))
        self._bvr_k_pvb.configure(text=self.app.fmt_money(res.net_present_cost_buy))
        self._bvr_k_pvr.configure(text=self.app.fmt_money(res.net_present_cost_rent))
        if res.formula_info is not None:
            self._bvr_formula_widget.set_formula(
                res.formula_info.latex, fallback=res.formula_info.formula
            )

        if res.recommended_option == "Achat":
            self._bvr_verdict_lbl.configure(
                text=(
                    f"✔ ACHAT recommandé — Mensualité réelle nette {self.app.fmt_money(res.net_real_monthly_payment)} "
                    f"vs loyer {self.app.fmt_money(res.monthly_rent)} "
                    f"(économie {self.app.fmt_money(res.monthly_advantage_buy)}/période, taux pér. {format_rate(res.periodic_rate, 4)})."
                ),
                fg_color=COLORS["success_bg"],
                text_color=COLORS["success"],
            )
        elif res.recommended_option == "Location":
            self._bvr_verdict_lbl.configure(
                text=(
                    f"✔ LOCATION recommandée — Loyer {self.app.fmt_money(res.monthly_rent)} "
                    f"vs mensualité réelle nette d'achat {self.app.fmt_money(res.net_real_monthly_payment)} "
                    f"(économie {self.app.fmt_money(-res.monthly_advantage_buy)}/période)."
                ),
                fg_color=COLORS["warning_bg"],
                text_color=COLORS["warning"],
            )
        else:
            self._bvr_verdict_lbl.configure(
                text="≈ Achat et Location financièrement équivalents.",
                fg_color=COLORS["bg_card_alt"],
                text_color=COLORS["text_primary"],
            )

    # ------------------------------------------------------------------
    # Synchronisation devise / thème
    # ------------------------------------------------------------------

    def on_currency_changed(self) -> None:
        self._render_comparison()
        self._render_refinancing()
        self._render_buy_vs_rent()

    def on_theme_changed(self, mode: str) -> None:
        apply_treeview_row_tags(self._comp_tree, mode)
        apply_treeview_row_tags(self._refi_tree, mode)
        self._refi_formula_widget.set_theme(mode)
        self._bvr_formula_widget.set_theme(mode)
