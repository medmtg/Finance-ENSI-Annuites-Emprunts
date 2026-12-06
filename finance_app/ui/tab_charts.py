"""Onglet 4 : Graphiques Matplotlib intégrés (TkAgg) & Panneau Pédagogique."""

from __future__ import annotations

from tkinter import filedialog
from typing import TYPE_CHECKING, List, Optional

import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator

from core.models import FormulaInfo
from ui import COLORS, LatexFormulaWidget

if TYPE_CHECKING:
    from ui.app_window import AppWindow


_CHART_VIEWS = [
    ("combined", "Vue combinée"),
    ("stacked", "Intérêts vs Amortissement"),
    ("crd", "Capital Restant Dû"),
    ("comparison", "Comparaison de scénarios"),
]
_VIEW_LABEL_TO_KEY = {label: key for key, label in _CHART_VIEWS}
_VIEW_KEY_TO_LABEL = {key: label for key, label in _CHART_VIEWS}


class ChartsTab(ctk.CTkFrame):
    """Onglet 4 : Visualisations Matplotlib synchronisées & formules exactes du cours."""

    def __init__(self, parent: ctk.CTkBaseClass, app: AppWindow) -> None:
        super().__init__(parent, fg_color=COLORS["bg_main"], corner_radius=0)
        self.app = app
        self._current_chart_key: str = "combined"

        self._build_ui()
        self.refresh()

    # ------------------------------------------------------------------
    # Construction de l'interface
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=3)
        self.grid_rowconfigure(2, weight=1)

        # Barre supérieure : titre, sélecteur de graphique, bouton enregistrer PNG
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=20, pady=(14, 8))
        header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            header,
            text="Graphiques & Panneau Pédagogique",
            font=ctk.CTkFont(family="Segoe UI", size=20, weight="bold"),
            text_color=COLORS["text_primary"],
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

        self._chart_seg = ctk.CTkSegmentedButton(
            header,
            values=[label for _, label in _CHART_VIEWS],
            command=self._on_chart_select,
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
        )
        self._chart_seg.set(_VIEW_KEY_TO_LABEL["combined"])
        self._chart_seg.grid(row=0, column=1, padx=(10, 8), sticky="e")

        ctk.CTkButton(
            header,
            text="Exporter PNG",
            width=115,
            height=30,
            fg_color="#0F766E",
            hover_color="#115E59",
            command=self._save_png,
        ).grid(row=0, column=2, sticky="e")

        # Zone graphique Matplotlib
        self._chart_card = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            corner_radius=10,
            border_width=1,
            border_color=COLORS["border"],
        )
        self._chart_card.grid(row=1, column=0, sticky="nsew", padx=20, pady=(0, 10))
        self._chart_card.grid_columnconfigure(0, weight=1)
        self._chart_card.grid_rowconfigure(0, weight=1)

        self._figure = Figure(figsize=(9.5, 4.4), dpi=100)
        self._mpl_canvas = FigureCanvasTkAgg(self._figure, master=self._chart_card)
        self._mpl_canvas_widget = self._mpl_canvas.get_tk_widget()
        self._mpl_canvas_widget.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)

        # Panneau pédagogique (Formule exacte du cours + paramètres clés)
        edu_card = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            corner_radius=10,
            border_width=1,
            border_color=COLORS["border"],
        )
        edu_card.grid(row=2, column=0, sticky="nsew", padx=20, pady=(0, 14))
        edu_card.grid_columnconfigure(0, weight=1)
        edu_card.grid_rowconfigure(2, weight=1)

        self._edu_title = ctk.CTkLabel(
            edu_card,
            text="Panneau Pédagogique — Formule du cours",
            font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"),
            text_color=COLORS["text_primary"],
            anchor="w",
        )
        self._edu_title.grid(row=0, column=0, padx=16, pady=(10, 4), sticky="w")

        self._edu_formula_widget = LatexFormulaWidget(
            edu_card,
            height=104,
            fontsize=22,
            appearance_mode=self.app.appearance_mode,
            placeholder="Effectuez un calcul dans les onglets 1, 2 ou 3 pour afficher la formule mathématique.",
        )
        self._edu_formula_widget.grid(row=1, column=0, padx=16, pady=(2, 6), sticky="ew")

        self._edu_params_box = ctk.CTkTextbox(
            edu_card,
            height=95,
            font=ctk.CTkFont(family="Segoe UI", size=13),
            fg_color="transparent",
            text_color=COLORS["text_primary"],
            activate_scrollbars=True,
        )
        self._edu_params_box.grid(row=2, column=0, padx=14, pady=(0, 10), sticky="nsew")
        self._edu_params_box.configure(state="disabled")

    # ------------------------------------------------------------------
    # Rendu des graphiques
    # ------------------------------------------------------------------

    def _on_chart_select(self, label: str) -> None:
        self._current_chart_key = _VIEW_LABEL_TO_KEY.get(label, "combined")
        self._redraw_figure()

    def refresh(self, preferred_chart: Optional[str] = None) -> None:
        if preferred_chart and preferred_chart in _VIEW_KEY_TO_LABEL:
            self._current_chart_key = preferred_chart
            self._chart_seg.set(_VIEW_KEY_TO_LABEL[preferred_chart])
        self._redraw_figure()
        if self.app.active_formula is not None:
            self.update_formula_panel(self.app.active_formula)

    def _theme_palette(self) -> dict:
        is_dark = self.app.appearance_mode.lower() == "dark"
        if is_dark:
            return {
                "fig_bg": "#1E293B",
                "ax_bg": "#0F172A",
                "text": "#F1F5F9",
                "muted": "#94A3B8",
                "grid": "#334155",
                "interest": "#F59E0B",
                "amort": "#3B82F6",
                "crd": "#38BDF8",
                "comp_a": "#3B82F6",
                "comp_b": "#22C55E",
            }
        return {
            "fig_bg": "#FFFFFF",
            "ax_bg": "#F8FAFC",
            "text": "#0F172A",
            "muted": "#475569",
            "grid": "#CBD5E1",
            "interest": "#D97706",
            "amort": "#1D4ED8",
            "crd": "#0F766E",
            "comp_a": "#1D4ED8",
            "comp_b": "#15803D",
        }

    def _style_axis(self, ax: object, pal: dict) -> None:
        ax.set_facecolor(pal["ax_bg"])
        ax.tick_params(colors=pal["text"], labelsize=9)
        ax.xaxis.label.set_color(pal["text"])
        ax.yaxis.label.set_color(pal["text"])
        ax.title.set_color(pal["text"])
        ax.grid(True, linestyle="--", alpha=0.45, color=pal["grid"])
        for spine in ax.spines.values():
            spine.set_color(pal["grid"])

    def _redraw_figure(self) -> None:
        pal = self._theme_palette()
        self._figure.clear()
        self._figure.patch.set_facecolor(pal["fig_bg"])

        key = self._current_chart_key
        curr = self.app.get_currency().value

        if key == "comparison":
            self._plot_comparison(pal, curr)
        elif self.app.active_schedule is None:
            ax = self._figure.add_subplot(111)
            ax.set_facecolor(pal["ax_bg"])
            ax.axis("off")
            ax.text(
                0.5,
                0.5,
                "Aucun tableau d'amortissement actif.\n"
                "Calculez un emprunt dans l'onglet 2 ou lancez une comparaison dans l'onglet 3.",
                ha="center",
                va="center",
                fontsize=12,
                color=pal["muted"],
                transform=ax.transAxes,
            )
        elif key == "stacked":
            ax = self._figure.add_subplot(111)
            self._plot_stacked_bars(ax, pal, curr)
        elif key == "crd":
            ax = self._figure.add_subplot(111)
            self._plot_crd_curve(ax, pal, curr)
        else:
            ax1 = self._figure.add_subplot(121)
            ax2 = self._figure.add_subplot(122)
            self._plot_stacked_bars(ax1, pal, curr)
            self._plot_crd_curve(ax2, pal, curr)

        self._figure.tight_layout(pad=2.0)
        self._mpl_canvas.draw_idle()

    def _plot_stacked_bars(self, ax: object, pal: dict, curr: str) -> None:
        sched = self.app.active_schedule
        assert sched is not None
        periods = [r.period for r in sched.rows]
        interests = [r.interest for r in sched.rows]
        amorts = [r.amortization for r in sched.rows]

        # Gère proprement un amortissement négatif éventuel (Mode 4)
        bar_width = 0.72 if len(periods) <= 40 else 0.9
        ax.bar(periods, amorts, width=bar_width, label=r"Amortissement ($m_p$)", color=pal["amort"])
        bottoms = [max(0.0, m) for m in amorts]
        ax.bar(
            periods,
            interests,
            width=bar_width,
            bottom=bottoms,
            label=r"Intérêts ($I_p$)",
            color=pal["interest"],
        )

        title = sched.label or sched.mode.label_fr
        ax.set_title(f"Intérêts vs Amortissement — {title}", fontsize=11, fontweight="bold")
        ax.set_xlabel(r"Période ($p$)")
        ax.set_ylabel(f"Montant ({curr})")
        ax.xaxis.set_major_locator(MaxNLocator(integer=True, nbins=10))
        self._style_axis(ax, pal)
        legend = ax.legend(frameon=True, facecolor=pal["fig_bg"], edgecolor=pal["grid"], fontsize=9)
        for txt in legend.get_texts():
            txt.set_color(pal["text"])

    def _plot_crd_curve(self, ax: object, pal: dict, curr: str) -> None:
        sched = self.app.active_schedule
        assert sched is not None
        periods = [r.period for r in sched.rows]
        crd_start = [r.opening_balance for r in sched.rows]

        marker = "o" if len(periods) <= 30 else None
        ax.plot(
            periods,
            crd_start,
            color=pal["crd"],
            linewidth=2.3,
            marker=marker,
            markersize=4.5,
            label=r"CRD début ($C_{p-1}$)",
        )
        ax.fill_between(periods, crd_start, color=pal["crd"], alpha=0.16)

        ax.set_title(r"Évolution du Capital Restant Dû ($C_{p-1}$)", fontsize=11, fontweight="bold")
        ax.set_xlabel(r"Période ($p$)")
        ax.set_ylabel(f"Capital restant dû ({curr})")
        ax.xaxis.set_major_locator(MaxNLocator(integer=True, nbins=10))
        self._style_axis(ax, pal)
        legend = ax.legend(frameon=True, facecolor=pal["fig_bg"], edgecolor=pal["grid"], fontsize=9)
        for txt in legend.get_texts():
            txt.set_color(pal["text"])

    def _plot_comparison(self, pal: dict, curr: str) -> None:
        ax = self._figure.add_subplot(111)
        kind = self.app.active_comparison_kind

        if kind == "offers" and self.app.active_comparison is not None:
            comp = self.app.active_comparison
            names = [it.name for it in comp.items]
            capitals = [it.schedule.principal for it in comp.items]
            interests = [it.total_interest for it in comp.items]
            x = list(range(len(names)))

            ax.bar(x, capitals, width=0.5, label=r"Capital ($C_0$)", color=pal["amort"])
            ax.bar(
                x,
                interests,
                width=0.5,
                bottom=capitals,
                label=r"Total des intérêts ($\sum I_p$)",
                color=pal["interest"],
            )
            for idx, it in enumerate(comp.items):
                ax.text(
                    idx,
                    it.total_cost * 1.015,
                    self.app.fmt_money(it.total_cost),
                    ha="center",
                    va="bottom",
                    fontsize=9,
                    fontweight="bold",
                    color=pal["text"],
                )
            ax.set_xticks(x)
            ax.set_xticklabels(names)
            ax.set_title("Comparaison du coût total entre offres d'emprunt", fontsize=11, fontweight="bold")
            ax.set_ylabel(f"Coût total ({curr})")
            ax.set_ylim(0, max(it.total_cost for it in comp.items) * 1.16)
            self._style_axis(ax, pal)
            legend = ax.legend(frameon=True, facecolor=pal["fig_bg"], edgecolor=pal["grid"], fontsize=9)
            for txt in legend.get_texts():
                txt.set_color(pal["text"])
            return

        if kind == "refinancing" and self.app.active_refinancing is not None:
            refi = self.app.active_refinancing
            labels = ["Décaissements restants\n(Emprunt initial)", "Total remboursé\n(Nouvel emprunt)"]
            vals = [refi.remaining_original_outflows, refi.new_total_outflows]
            colors = [pal["interest"], pal["comp_b"] if refi.is_opportune else pal["amort"]]
            bars = ax.bar(labels, vals, width=0.45, color=colors)
            for bar, val in zip(bars, vals):
                ax.text(
                    bar.get_x() + bar.get_width() / 2.0,
                    val * 1.015,
                    self.app.fmt_money(val),
                    ha="center",
                    va="bottom",
                    fontsize=10,
                    fontweight="bold",
                    color=pal["text"],
                )
            ax.set_title("Refinancement : Comparaison des décaissements futurs", fontsize=11, fontweight="bold")
            ax.set_ylabel(f"Montant total ({curr})")
            ax.set_ylim(0, max(vals) * 1.18)
            self._style_axis(ax, pal)
            return

        if kind == "buy_vs_rent" and self.app.active_buy_vs_rent is not None:
            bvr = self.app.active_buy_vs_rent
            labels = ["Mensualité réelle nette\n(Achat)", "Loyer périodique\n(Location)"]
            vals = [bvr.net_real_monthly_payment, bvr.monthly_rent]
            bars = ax.bar(labels, vals, width=0.45, color=[pal["comp_b"], pal["interest"]])
            for bar, val in zip(bars, vals):
                ax.text(
                    bar.get_x() + bar.get_width() / 2.0,
                    val * 1.02,
                    self.app.fmt_money(val),
                    ha="center",
                    va="bottom",
                    fontsize=10,
                    fontweight="bold",
                    color=pal["text"],
                )
            ax.set_title("Achat vs Location : Charge périodique nette", fontsize=11, fontweight="bold")
            ax.set_ylabel(f"Montant par période ({curr})")
            ax.set_ylim(0, max(vals) * 1.2)
            self._style_axis(ax, pal)
            return

        ax.set_facecolor(pal["ax_bg"])
        ax.axis("off")
        ax.text(
            0.5,
            0.5,
            "Aucune comparaison active.\n"
            "Lancez une comparaison d'offres, un refinancement ou Achat vs Location dans l'onglet 3.",
            ha="center",
            va="center",
            fontsize=11,
            color=pal["muted"],
            transform=ax.transAxes,
        )

    # ------------------------------------------------------------------
    # Panneau pédagogique & export PNG
    # ------------------------------------------------------------------

    def update_formula_panel(self, info: FormulaInfo) -> None:
        self._edu_title.configure(text=f"Panneau Pédagogique — {info.title}")
        self._edu_formula_widget.set_formula(info.latex, fallback=info.formula)

        lines: List[str] = []
        if info.parameters:
            lines.append("Paramètres et résultats clés :")
            for key, val in info.parameters.items():
                lines.append(f"  • {key} : {val}")
        if info.notes:
            lines.append("")
            lines.append("Remarques pédagogiques :")
            for note in info.notes:
                lines.append(f"  → {note}")

        self._edu_params_box.configure(state="normal")
        self._edu_params_box.delete("1.0", "end")
        self._edu_params_box.insert("1.0", "\n".join(lines))
        self._edu_params_box.configure(state="disabled")

    def _save_png(self) -> None:
        path = filedialog.asksaveasfilename(
            parent=self.app,
            title="Enregistrer le graphique en image PNG",
            defaultextension=".png",
            initialfile="graphique_finance_ensi.png",
            filetypes=[("Image PNG", "*.png")],
        )
        if not path:
            return
        try:
            self._figure.savefig(path, dpi=180, bbox_inches="tight")
            self.app.show_info("Graphique enregistré", f"Image enregistrée :\n{path}")
        except Exception as exc:
            self.app.show_error("Erreur d'enregistrement", str(exc))

    # ------------------------------------------------------------------
    # Synchronisation devise / thème
    # ------------------------------------------------------------------

    def on_currency_changed(self) -> None:
        self._redraw_figure()

    def on_theme_changed(self, mode: str) -> None:
        self._edu_formula_widget.set_theme(mode)
        self._redraw_figure()
