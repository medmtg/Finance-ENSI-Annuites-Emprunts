"""Exportation professionnelle des tableaux d'amortissement en Excel (.xlsx) et PDF (.pdf)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import List, Optional, Sequence, Tuple, Union

from fpdf import FPDF
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from core.loan_engine import filter_schedule_rows
from core.models import AmortizationRow, Currency, LoanMode, LoanSchedule
from core.validators import format_currency, format_rate

# Remplacements garantissant une compatibilité stricte Latin-1 pour les polices PDF core
_LATIN1_REPLACEMENTS: Tuple[Tuple[str, str], ...] = (
    ("\u0153", "oe"),  # œ
    ("\u0152", "OE"),  # Œ
    ("\u20ac", "EUR"),  # €
    ("\u2019", "'"),  # ’
    ("\u2018", "'"),  # ‘
    ("\u201c", '"'),  # “
    ("\u201d", '"'),  # ”
    ("\u2014", "-"),  # —
    ("\u2013", "-"),  # –
    ("\u2026", "..."),  # …
    ("\u202f", " "),  # espace fine insécable
    ("\u00a0", " "),  # espace insécable
    ("\u2192", "->"),  # →
    ("\u03a3", "Somme"),  # Σ
    ("\u03a0", "Produit"),  # Π
    ("\u2264", "<="),  # ≤
    ("\u2265", ">="),  # ≥
    ("\u2260", "!="),  # ≠
    ("\u2248", "~"),  # ≈
    ("\u2212", "-"),  # −
    ("\u00b7", "*"),  # ·
)


def to_latin1_safe(text: str) -> str:
    """Convertit un texte français/mathématique en chaîne strictement encodable en latin-1."""
    cleaned = text
    for src, dst in _LATIN1_REPLACEMENTS:
        cleaned = cleaned.replace(src, dst)
    return cleaned.encode("latin-1", errors="replace").decode("latin-1")


def _resolve_currency(currency: Union[Currency, str]) -> Currency:
    return currency if isinstance(currency, Currency) else Currency(currency)


def _resolve_rows(
    schedule: LoanSchedule,
    selected_periods: Optional[Sequence[int]] = None,
) -> Tuple[List[AmortizationRow], bool]:
    """Retourne les lignes à exporter et un booléen indiquant si un filtre est actif."""
    if not selected_periods:
        return list(schedule.rows), False
    filtered = filter_schedule_rows(schedule, selected_periods)
    is_filtered = len(filtered) != len(schedule.rows)
    return filtered, is_filtered


def _build_metadata_pairs(
    schedule: LoanSchedule,
    currency: Currency,
    decimals: int,
    is_filtered: bool,
    displayed_count: int,
) -> List[Tuple[str, str]]:
    """Construit les paires (libellé, valeur) de synthèse pour l'en-tête des exports."""
    pairs: List[Tuple[str, str]] = [
        ("Mode d'amortissement", schedule.mode.label_fr),
        ("Capital emprunté (C_0)", format_currency(schedule.principal, currency, decimals)),
        ("Nombre de périodes (n)", str(schedule.periods)),
        ("Périodicité", schedule.periodicity.label_fr),
        ("Convention de taux", schedule.rate_convention.label_fr),
    ]

    if schedule.mode is LoanMode.STEP_RATE and schedule.effective_rate is not None:
        pairs.append(("Taux effectif unique (i_eff)", format_rate(schedule.effective_rate, 4)))
        if schedule.tiers:
            tiers_txt = ", ".join(f"({t.periods} pér. à {t.rate * 100:.3f} %)" for t in schedule.tiers)
            pairs.append(("Paliers de taux", tiers_txt))
        mode_tab = (
            "Taux par palier ligne par ligne"
            if schedule.step_rate_row_by_step
            else "Taux effectif unique i_eff"
        )
        pairs.append(("Méthode du tableau", mode_tab))
    else:
        pairs.append(("Taux périodique (i)", format_rate(schedule.periodic_rate, 4)))
        if schedule.annual_rate is not None:
            pairs.append(("Taux annuel", format_rate(schedule.annual_rate, 4)))

    if schedule.constant_annuity is not None:
        pairs.append(
            ("Annuité constante (a)", format_currency(schedule.constant_annuity, currency, decimals))
        )

    if schedule.growth_rate is not None:
        param_name = (
            "Taux de croissance des annuités (t)"
            if schedule.mode is LoanMode.GEOMETRIC_ANNUITY
            else "Taux de croissance des amortissements (k)"
        )
        pairs.append((param_name, format_rate(schedule.growth_rate, 4)))

    pairs.extend(
        [
            ("Total des intérêts (Σ I_p)", format_currency(schedule.total_interest, currency, decimals)),
            (
                "Total amorti (Σ m_p)",
                format_currency(schedule.total_amortization, currency, decimals),
            ),
            (
                "Coût total remboursé (Σ a_p)",
                format_currency(schedule.total_annuities, currency, decimals),
            ),
        ]
    )

    if is_filtered:
        pairs.append(
            ("Affichage", f"Extrait filtré ({displayed_count} ligne(s) sur {schedule.periods})")
        )

    return pairs


# ===========================================================================
# Export Excel (.xlsx) via openpyxl
# ===========================================================================


def export_schedule_to_excel(
    schedule: LoanSchedule,
    filepath: Union[str, Path],
    *,
    currency: Union[Currency, str] = Currency.DT,
    decimals: Optional[int] = None,
    selected_periods: Optional[Sequence[int]] = None,
    title: Optional[str] = None,
) -> Path:
    """Exporte un LoanSchedule dans un classeur Excel (.xlsx) stylisé."""
    curr = _resolve_currency(currency)
    dec = curr.default_decimals if decimals is None else decimals
    rows, is_filtered = _resolve_rows(schedule, selected_periods)
    show_rate_col = schedule.mode is LoanMode.STEP_RATE and schedule.step_rate_row_by_step

    out_path = Path(filepath)
    if out_path.suffix.lower() != ".xlsx":
        out_path = out_path.with_suffix(".xlsx")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    wb = Workbook()
    ws = wb.active
    ws.title = "Tableau d'amortissement"

    # Palette professionnelle marine / ardoise
    navy_fill = PatternFill(start_color="1E3A5F", end_color="1E3A5F", fill_type="solid")
    sub_fill = PatternFill(start_color="2B547E", end_color="2B547E", fill_type="solid")
    meta_label_fill = PatternFill(start_color="EAF0F7", end_color="EAF0F7", fill_type="solid")
    zebra_fill = PatternFill(start_color="F5F8FC", end_color="F5F8FC", fill_type="solid")
    total_fill = PatternFill(start_color="D9E4F2", end_color="D9E4F2", fill_type="solid")
    warn_fill = PatternFill(start_color="FFF4D6", end_color="FFF4D6", fill_type="solid")

    title_font = Font(name="Calibri", size=14, bold=True, color="FFFFFF")
    subtitle_font = Font(name="Calibri", size=10, italic=True, color="EAF0F7")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    meta_key_font = Font(name="Calibri", size=10, bold=True, color="1E3A5F")
    meta_val_font = Font(name="Calibri", size=10, color="1F2937")
    body_font = Font(name="Calibri", size=10, color="111827")
    total_font = Font(name="Calibri", size=11, bold=True, color="1E3A5F")
    warn_font = Font(name="Calibri", size=10, bold=True, color="92400E")

    thin_side = Side(style="thin", color="CBD5E1")
    med_navy = Side(style="medium", color="1E3A5F")
    cell_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)
    total_border = Border(left=thin_side, right=thin_side, top=med_navy, bottom=med_navy)

    num_cols = 6 if show_rate_col else 5
    last_col_letter = get_column_letter(num_cols)

    # Bannière de titre
    doc_title = title or (
        f"Tableau d'amortissement — {schedule.label}"
        if schedule.label
        else f"Tableau d'amortissement — {schedule.mode.label_fr}"
    )
    ws.merge_cells(f"A1:{last_col_letter}1")
    ws["A1"] = doc_title
    ws["A1"].font = title_font
    ws["A1"].fill = navy_fill
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 28

    ws.merge_cells(f"A2:{last_col_letter}2")
    timestamp = datetime.now().strftime("%d/%m/%Y %H:%M")
    ws["A2"] = f"ENSI — Mathématiques Financières (Emprunts Indivis)  |  Devise : {curr.value}  |  Généré le {timestamp}"
    ws["A2"].font = subtitle_font
    ws["A2"].fill = sub_fill
    ws["A2"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[2].height = 20

    # Bloc de synthèse
    current_row = 4
    meta_pairs = _build_metadata_pairs(schedule, curr, dec, is_filtered, len(rows))
    for key, val in meta_pairs:
        ws.merge_cells(start_row=current_row, start_column=1, end_row=current_row, end_column=2)
        ws.merge_cells(start_row=current_row, start_column=3, end_row=current_row, end_column=num_cols)

        c_key = ws.cell(row=current_row, column=1, value=key)
        c_key.font = meta_key_font
        c_key.fill = meta_label_fill
        c_key.alignment = Alignment(horizontal="left", vertical="center", indent=1)

        c_val = ws.cell(row=current_row, column=3, value=val)
        c_val.font = meta_val_font
        c_val.alignment = Alignment(horizontal="left", vertical="center", indent=1)

        for col_idx in range(1, num_cols + 1):
            ws.cell(row=current_row, column=col_idx).border = cell_border
        ws.row_dimensions[current_row].height = 19
        current_row += 1

    # Avertissements éventuels (ex. amortissement négatif)
    for warning_msg in schedule.warnings:
        current_row += 1
        ws.merge_cells(start_row=current_row, start_column=1, end_row=current_row, end_column=num_cols)
        c_warn = ws.cell(row=current_row, column=1, value=warning_msg)
        c_warn.font = warn_font
        c_warn.fill = warn_fill
        c_warn.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True, indent=1)
        ws.row_dimensions[current_row].height = 28

    current_row += 2
    header_row = current_row

    headers = [
        "p",
        f"C_(p-1) (CRD début) [{curr.value}]",
        f"I_p [{curr.value}]",
        f"m_p [{curr.value}]",
        f"a_p [{curr.value}]",
    ]
    if show_rate_col:
        headers.append("Taux appliqué")

    for col_idx, header_text in enumerate(headers, start=1):
        cell = ws.cell(row=header_row, column=col_idx, value=header_text)
        cell.font = header_font
        cell.fill = navy_fill
        cell.border = cell_border
        cell.alignment = Alignment(
            horizontal="center" if col_idx == 1 else "right",
            vertical="center",
            wrap_text=True,
        )
    ws.row_dimensions[header_row].height = 24

    # Format numérique Excel (ex. '#,##0.000' pour DT, '#,##0.00' pour EUR/USD)
    num_fmt = "#,##0." + ("0" * dec) if dec > 0 else "#,##0"
    current_row = header_row + 1

    for idx, row in enumerate(rows):
        values: List[object] = [
            row.period,
            row.opening_balance,
            row.interest,
            row.amortization,
            row.annuity,
        ]
        if show_rate_col:
            values.append(row.applied_rate)

        is_zebra = (idx % 2) == 1
        for col_idx, value in enumerate(values, start=1):
            cell = ws.cell(row=current_row, column=col_idx, value=value)
            cell.font = body_font
            cell.border = cell_border
            if is_zebra:
                cell.fill = zebra_fill

            if col_idx == 1:
                cell.alignment = Alignment(horizontal="center", vertical="center")
                cell.number_format = "0"
            elif show_rate_col and col_idx == 6:
                cell.alignment = Alignment(horizontal="right", vertical="center")
                cell.number_format = "0.000%"
            else:
                cell.alignment = Alignment(horizontal="right", vertical="center")
                cell.number_format = num_fmt

        ws.row_dimensions[current_row].height = 19
        current_row += 1

    # Ligne Total (toujours vérifiée sur l'emprunt complet ; si filtré, affiche aussi le sous-total)
    if is_filtered:
        sub_i = sum(r.interest for r in rows)
        sub_m = sum(r.amortization for r in rows)
        sub_a = sum(r.annuity for r in rows)
        _write_excel_total_row(
            ws,
            current_row,
            "Sous-total extrait",
            sub_i,
            sub_m,
            sub_a,
            num_cols,
            num_fmt,
            total_font,
            zebra_fill,
            cell_border,
        )
        current_row += 1

    _write_excel_total_row(
        ws,
        current_row,
        "Total emprunt" if is_filtered else "Total",
        schedule.total_interest,
        schedule.total_amortization,
        schedule.total_annuities,
        num_cols,
        num_fmt,
        total_font,
        total_fill,
        total_border,
    )

    # Largeurs de colonnes confortables
    widths = [10, 26, 20, 20, 20, 16]
    for col_idx in range(1, num_cols + 1):
        ws.column_dimensions[get_column_letter(col_idx)].width = widths[col_idx - 1]

    ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True

    wb.save(str(out_path))
    return out_path


def _write_excel_total_row(
    ws: object,
    row_idx: int,
    label: str,
    total_i: float,
    total_m: float,
    total_a: float,
    num_cols: int,
    num_fmt: str,
    font: Font,
    fill: PatternFill,
    border: Border,
) -> None:
    values: List[object] = [label, "", total_i, total_m, total_a]
    if num_cols == 6:
        values.append("")

    for col_idx, val in enumerate(values, start=1):
        cell = ws.cell(row=row_idx, column=col_idx, value=val)
        cell.font = font
        cell.fill = fill
        cell.border = border
        if col_idx == 1:
            cell.alignment = Alignment(horizontal="center", vertical="center")
        elif isinstance(val, (int, float)):
            cell.alignment = Alignment(horizontal="right", vertical="center")
            cell.number_format = num_fmt
        else:
            cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[row_idx].height = 22


# ===========================================================================
# Export PDF (.pdf) via fpdf2 (sécurisé Latin-1)
# ===========================================================================


class _SchedulePDF(FPDF):
    """Document PDF stylisé avec en-tête et pied de page numérotés."""

    def __init__(self, doc_title: str, subtitle: str) -> None:
        super().__init__(orientation="P", unit="mm", format="A4")
        self._doc_title = to_latin1_safe(doc_title)
        self._subtitle = to_latin1_safe(subtitle)
        self.set_auto_page_break(auto=True, margin=16)
        self.alias_nb_pages()

    def header(self) -> None:
        self.set_fill_color(30, 58, 95)
        self.rect(0, 0, self.w, 22, style="F")
        self.set_xy(12, 4.5)
        self.set_font("Helvetica", "B", 13)
        self.set_text_color(255, 255, 255)
        self.cell(0, 6.5, self._doc_title, ln=True)
        self.set_x(12)
        self.set_font("Helvetica", "", 8.5)
        self.set_text_color(226, 236, 248)
        self.cell(0, 5, self._subtitle, ln=True)
        self.ln(6)

    def footer(self) -> None:
        self.set_y(-12)
        self.set_draw_color(203, 213, 225)
        self.line(12, self.get_y(), self.w - 12, self.get_y())
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(100, 116, 139)
        self.set_x(12)
        self.cell(
            90,
            6,
            to_latin1_safe("ENSI - Mathématiques Financières (Emprunts Indivis)"),
            align="L",
        )
        self.cell(0, 6, f"Page {self.page_no()} / {{nb}}", align="R")


def export_schedule_to_pdf(
    schedule: LoanSchedule,
    filepath: Union[str, Path],
    *,
    currency: Union[Currency, str] = Currency.DT,
    decimals: Optional[int] = None,
    selected_periods: Optional[Sequence[int]] = None,
    title: Optional[str] = None,
) -> Path:
    """Exporte un LoanSchedule en document PDF (.pdf) propre et compatible Latin-1."""
    curr = _resolve_currency(currency)
    dec = curr.default_decimals if decimals is None else decimals
    rows, is_filtered = _resolve_rows(schedule, selected_periods)
    show_rate_col = schedule.mode is LoanMode.STEP_RATE and schedule.step_rate_row_by_step

    out_path = Path(filepath)
    if out_path.suffix.lower() != ".pdf":
        out_path = out_path.with_suffix(".pdf")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    doc_title = title or (
        f"Tableau d'amortissement - {schedule.label}"
        if schedule.label
        else f"Tableau d'amortissement - {schedule.mode.label_fr}"
    )
    timestamp = datetime.now().strftime("%d/%m/%Y %H:%M")
    subtitle = f"Devise : {curr.value}  |  Durée : {schedule.periods} périodes  |  Généré le {timestamp}"

    pdf = _SchedulePDF(doc_title=doc_title, subtitle=subtitle)
    pdf.set_margins(12, 26, 12)
    pdf.add_page()

    usable_w = pdf.w - 24  # 186 mm sur A4

    # Section 1 : Synthèse de l'emprunt
    pdf.set_font("Helvetica", "B", 10.5)
    pdf.set_text_color(30, 58, 95)
    pdf.cell(0, 7, to_latin1_safe("Synthèse des paramètres et indicateurs clés"), ln=True)

    meta_pairs = _build_metadata_pairs(schedule, curr, dec, is_filtered, len(rows))
    key_w = 64.0
    val_w = usable_w - key_w
    pdf.set_draw_color(210, 220, 232)

    for idx, (key, val) in enumerate(meta_pairs):
        pdf.set_fill_color(240, 245, 251)
        pdf.set_font("Helvetica", "B", 8.5)
        pdf.set_text_color(30, 58, 95)
        pdf.cell(key_w, 6, to_latin1_safe(f" {key}"), border=1, fill=True)

        pdf.set_fill_color(255, 255, 255) if idx % 2 == 0 else pdf.set_fill_color(249, 251, 253)
        pdf.set_font("Helvetica", "", 8.5)
        pdf.set_text_color(31, 41, 55)
        pdf.cell(val_w, 6, to_latin1_safe(f" {val}"), border=1, fill=True, ln=True)

    if schedule.formula_info is not None:
        pdf.ln(2)
        pdf.set_fill_color(245, 248, 252)
        pdf.set_font("Helvetica", "I", 8.5)
        pdf.set_text_color(51, 65, 85)
        pdf.multi_cell(
            usable_w,
            5.5,
            to_latin1_safe(f"Formule du cours : {schedule.formula_info.formula}"),
            border=1,
            fill=True,
        )

    for warning_msg in schedule.warnings:
        pdf.ln(2)
        pdf.set_fill_color(255, 244, 214)
        pdf.set_font("Helvetica", "B", 8.5)
        pdf.set_text_color(146, 64, 14)
        pdf.multi_cell(usable_w, 5.5, to_latin1_safe(warning_msg), border=1, fill=True)

    pdf.ln(4)

    # Section 2 : Tableau d'amortissement
    pdf.set_font("Helvetica", "B", 10.5)
    pdf.set_text_color(30, 58, 95)
    pdf.cell(0, 7, to_latin1_safe("Tableau d'amortissement"), ln=True)

    if show_rate_col:
        col_widths = [14.0, 40.0, 34.0, 34.0, 38.0, 26.0]
        headers = [
            "p",
            f"C_(p-1) (CRD début)",
            f"I_p ({curr.value})",
            f"m_p ({curr.value})",
            f"a_p ({curr.value})",
            "Taux",
        ]
    else:
        col_widths = [16.0, 46.0, 41.0, 41.0, 42.0]
        headers = [
            "p",
            f"C_(p-1) (CRD début)",
            f"I_p ({curr.value})",
            f"m_p ({curr.value})",
            f"a_p ({curr.value})",
        ]

    def _draw_table_header() -> None:
        pdf.set_fill_color(30, 58, 95)
        pdf.set_text_color(255, 255, 255)
        pdf.set_draw_color(30, 58, 95)
        pdf.set_font("Helvetica", "B", 8.5)
        for col_idx, text in enumerate(headers):
            align = "C" if col_idx == 0 else "R"
            pdf.cell(col_widths[col_idx], 7, to_latin1_safe(text), border=1, align=align, fill=True)
        pdf.ln()

    _draw_table_header()

    row_h = 5.8
    pdf.set_draw_color(203, 213, 225)
    for idx, row in enumerate(rows):
        if pdf.get_y() + row_h > pdf.h - 18:
            pdf.add_page()
            _draw_table_header()
            pdf.set_draw_color(203, 213, 225)

        if idx % 2 == 1:
            pdf.set_fill_color(245, 248, 252)
        else:
            pdf.set_fill_color(255, 255, 255)

        pdf.set_font("Helvetica", "", 8.2)
        pdf.set_text_color(17, 24, 39)

        cells = [
            str(row.period),
            format_currency(row.opening_balance, curr, dec, include_symbol=False),
            format_currency(row.interest, curr, dec, include_symbol=False),
            format_currency(row.amortization, curr, dec, include_symbol=False),
            format_currency(row.annuity, curr, dec, include_symbol=False),
        ]
        if show_rate_col:
            cells.append(f"{row.applied_rate * 100:.3f} %")

        for col_idx, cell_text in enumerate(cells):
            align = "C" if col_idx == 0 else "R"
            pdf.cell(col_widths[col_idx], row_h, to_latin1_safe(cell_text), border=1, align=align, fill=True)
        pdf.ln()

    # Ligne(s) Total
    def _draw_total(label_text: str, ti: float, tm: float, ta: float, fill_rgb: Tuple[int, int, int]) -> None:
        if pdf.get_y() + 7 > pdf.h - 18:
            pdf.add_page()
            _draw_table_header()
        pdf.set_fill_color(*fill_rgb)
        pdf.set_text_color(30, 58, 95)
        pdf.set_draw_color(30, 58, 95)
        pdf.set_font("Helvetica", "B", 8.5)
        vals = [
            label_text,
            "-",
            format_currency(ti, curr, dec, include_symbol=False),
            format_currency(tm, curr, dec, include_symbol=False),
            format_currency(ta, curr, dec, include_symbol=False),
        ]
        if show_rate_col:
            vals.append("-")
        for col_idx, val_text in enumerate(vals):
            align = "C" if col_idx <= 1 else "R"
            pdf.cell(col_widths[col_idx], 7, to_latin1_safe(val_text), border=1, align=align, fill=True)
        pdf.ln()

    if is_filtered:
        _draw_total(
            "Sous-tot.",
            sum(r.interest for r in rows),
            sum(r.amortization for r in rows),
            sum(r.annuity for r in rows),
            (240, 245, 251),
        )

    _draw_total(
        "Total",
        schedule.total_interest,
        schedule.total_amortization,
        schedule.total_annuities,
        (217, 228, 242),
    )

    pdf.output(str(out_path))
    return out_path
