"""Interface graphique CustomTkinter pour l'application Finance ENSI."""

from __future__ import annotations

from io import BytesIO
from tkinter import ttk
from typing import Dict, Optional

import customtkinter as ctk
import matplotlib
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from PIL import Image

# Utilise la police mathématique LaTeX STIX (délimiteurs extensibles propres sans bug cmex)
matplotlib.rcParams["mathtext.fontset"] = "stix"

# Palette cohérente pour les modes Clair et Sombre (tuples (light, dark))
COLORS: Dict[str, tuple] = {
    "bg_main": ("#F3F6FA", "#0F172A"),
    "bg_sidebar": ("#1E3A5F", "#111827"),
    "bg_card": ("#FFFFFF", "#1E293B"),
    "bg_card_alt": ("#EAF0F7", "#263449"),
    "border": ("#CBD5E1", "#334155"),
    "text_primary": ("#0F172A", "#F8FAFC"),
    "text_secondary": ("#475569", "#94A3B8"),
    "accent": ("#1D4ED8", "#3B82F6"),
    "accent_hover": ("#1E40AF", "#2563EB"),
    "success": ("#15803D", "#22C55E"),
    "success_bg": ("#DCFCE7", "#14532D"),
    "warning": ("#B45309", "#F59E0B"),
    "warning_bg": ("#FEF3C7", "#451A03"),
    "danger": ("#B91C1C", "#EF4444"),
    "danger_bg": ("#FEE2E2", "#450A0A"),
}


class LatexFormulaWidget(ctk.CTkFrame):
    """Affiche une formule mathématique rendue en LaTeX haute netteté (image pré-rendue, zéro lag au redimensionnement)."""

    def __init__(
        self,
        parent: ctk.CTkBaseClass,
        *,
        height: int = 96,
        fontsize: int = 21,
        appearance_mode: str = "Light",
        placeholder: str = "Effectuez un calcul pour afficher la formule mathématique.",
    ) -> None:
        super().__init__(
            parent,
            fg_color=COLORS["bg_card_alt"],
            corner_radius=8,
            border_width=1,
            border_color=COLORS["border"],
            height=height,
        )
        self.grid_propagate(False)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self._height_px = height
        self._fontsize = fontsize
        self._mode = appearance_mode
        self._placeholder = placeholder
        self._latex_expr: str = ""
        self._fallback_text: str = ""
        self._ctk_img: Optional[ctk.CTkImage] = None

        self._label = ctk.CTkLabel(
            self,
            text=placeholder,
            font=ctk.CTkFont(family="Segoe UI", size=13),
            text_color=COLORS["text_secondary"],
            anchor="center",
        )
        self._label.grid(row=0, column=0, sticky="nsew", padx=8, pady=4)

    def set_formula(self, latex_expr: str = "", fallback: str = "") -> None:
        """Met à jour la formule LaTeX affichée."""
        new_latex = latex_expr.strip()
        new_fallback = fallback.strip()
        if new_latex == self._latex_expr and new_fallback == self._fallback_text and self._ctk_img is not None:
            return
        self._latex_expr = new_latex
        self._fallback_text = new_fallback
        self._render_image()

    def set_theme(self, appearance_mode: str) -> None:
        """Adapte la couleur du texte LaTeX au thème actif."""
        if self._mode == appearance_mode:
            return
        self._mode = appearance_mode
        self._render_image()

    def _render_image(self) -> None:
        if not self._latex_expr:
            self._ctk_img = None
            self._label.configure(
                image=None,
                text=self._fallback_text or self._placeholder,
                text_color=COLORS["text_secondary"],
            )
            return

        is_dark = self._mode.lower() == "dark"
        fg_hex = "#93C5FD" if is_dark else "#1E3A5F"

        expr = self._latex_expr
        if "$" not in expr:
            expr = f"${expr}$"

        size = self._fontsize
        if len(expr) > 125:
            size = max(17, self._fontsize - 3)
        elif len(expr) > 90:
            size = max(18, self._fontsize - 2)

        try:
            dpi = 180
            fig = Figure(figsize=(10.0, 1.6), dpi=dpi)
            fig.patch.set_alpha(0.0)
            canvas = FigureCanvasAgg(fig)
            ax = fig.add_axes([0.0, 0.0, 1.0, 1.0])
            ax.patch.set_alpha(0.0)
            ax.axis("off")
            ax.text(
                0.5,
                0.5,
                expr,
                ha="center",
                va="center",
                fontsize=size,
                color=fg_hex,
                transform=ax.transAxes,
            )

            buf = BytesIO()
            canvas.print_png(buf)
            buf.seek(0)
            img = Image.open(buf).convert("RGBA")

            bbox = img.getbbox()
            if bbox is not None:
                pad = 8
                left = max(0, bbox[0] - pad)
                top = max(0, bbox[1] - pad)
                right = min(img.width, bbox[2] + pad)
                bottom = min(img.height, bbox[3] + pad)
                img = img.crop((left, top, right, bottom))

            scale_factor = dpi / 100.0
            logical_w = max(1, int(round(img.width / scale_factor)))
            logical_h = max(1, int(round(img.height / scale_factor)))
            max_h = max(24, self._height_px - 10)
            if logical_h > max_h:
                ratio = max_h / float(logical_h)
                logical_h = max_h
                logical_w = max(1, int(round(logical_w * ratio)))

            self._ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=(logical_w, logical_h))
            self._label.configure(image=self._ctk_img, text="")
        except Exception:
            self._ctk_img = None
            self._label.configure(
                image=None,
                text=self._fallback_text or self._latex_expr,
                text_color=COLORS["accent"],
            )


def configure_treeview_style(root: ctk.CTk, appearance_mode: str) -> None:
    """Configure le style ttk.Treeview (grands nombres lisibles) pour le mode clair ou sombre."""
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except Exception:
        pass

    is_dark = appearance_mode.lower() == "dark"
    if is_dark:
        bg = "#1E293B"
        fg = "#F1F5F9"
        field_bg = "#1E293B"
        heading_bg = "#0F172A"
        heading_fg = "#F8FAFC"
        sel_bg = "#2563EB"
        sel_fg = "#FFFFFF"
        border_col = "#334155"
    else:
        bg = "#FFFFFF"
        fg = "#0F172A"
        field_bg = "#FFFFFF"
        heading_bg = "#1E3A5F"
        heading_fg = "#FFFFFF"
        sel_bg = "#1D4ED8"
        sel_fg = "#FFFFFF"
        border_col = "#CBD5E1"

    style.configure(
        "Finance.Treeview",
        background=bg,
        foreground=fg,
        fieldbackground=field_bg,
        rowheight=36,
        font=("Segoe UI", 13),
        bordercolor=border_col,
        borderwidth=1,
    )
    style.map(
        "Finance.Treeview",
        background=[("selected", sel_bg)],
        foreground=[("selected", sel_fg)],
    )
    style.configure(
        "Finance.Treeview.Heading",
        background=heading_bg,
        foreground=heading_fg,
        font=("Segoe UI", 12, "bold"),
        relief="flat",
        padding=(8, 8),
    )
    style.map(
        "Finance.Treeview.Heading",
        background=[("active", "#2B547E" if not is_dark else "#1E293B")],
    )


def apply_treeview_row_tags(tree: ttk.Treeview, appearance_mode: str) -> None:
    """Applique les couleurs zébrées et de ligne Total (police agrandie) sur un Treeview."""
    is_dark = appearance_mode.lower() == "dark"
    if is_dark:
        tree.tag_configure("even", background="#1E293B", foreground="#F1F5F9", font=("Segoe UI", 13))
        tree.tag_configure("odd", background="#263449", foreground="#F1F5F9", font=("Segoe UI", 13))
        tree.tag_configure("total", background="#1E3A5F", foreground="#FFFFFF", font=("Segoe UI", 13, "bold"))
        tree.tag_configure("best", background="#14532D", foreground="#DCFCE7", font=("Segoe UI", 13, "bold"))
    else:
        tree.tag_configure("even", background="#FFFFFF", foreground="#0F172A", font=("Segoe UI", 13))
        tree.tag_configure("odd", background="#F4F7FB", foreground="#0F172A", font=("Segoe UI", 13))
        tree.tag_configure("total", background="#D9E4F2", foreground="#1E3A5F", font=("Segoe UI", 13, "bold"))
        tree.tag_configure("best", background="#DCFCE7", foreground="#14532D", font=("Segoe UI", 13, "bold"))


def make_kpi_card(
    parent: ctk.CTkBaseClass,
    title: str,
    initial_value: str = "—",
    *,
    accent: bool = False,
) -> tuple:
    """Crée une carte KPI compacte et retourne (frame, value_label)."""
    fg = COLORS["bg_card_alt"] if accent else COLORS["bg_card"]
    card = ctk.CTkFrame(
        parent,
        fg_color=fg,
        corner_radius=10,
        border_width=1,
        border_color=COLORS["border"],
    )
    lbl_title = ctk.CTkLabel(
        card,
        text=title,
        font=ctk.CTkFont(family="Segoe UI", size=12),
        text_color=COLORS["text_secondary"],
        anchor="w",
    )
    lbl_title.pack(fill="x", padx=12, pady=(8, 2))

    lbl_value = ctk.CTkLabel(
        card,
        text=initial_value,
        font=ctk.CTkFont(family="Segoe UI", size=17, weight="bold"),
        text_color=COLORS["accent"] if accent else COLORS["text_primary"],
        anchor="w",
    )
    lbl_value.pack(fill="x", padx=12, pady=(0, 8))
    return card, lbl_value
