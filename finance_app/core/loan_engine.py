"""Moteur d'emprunts indivis (6 modes), remboursement anticipé et aide à la décision."""

from __future__ import annotations

import math
from typing import List, Optional, Sequence, Tuple

from core.annuity_engine import (
    ZERO_RATE_TOL,
    annual_to_periodic_rate,
    periodic_to_annual_rate,
    solve_rate,
    v0_factor,
)
from core.models import (
    AmortizationRow,
    AnnuityTiming,
    BuyVsRentResult,
    FormulaInfo,
    LoanComparisonItem,
    LoanComparisonResult,
    LoanMode,
    LoanSchedule,
    PeriodInspection,
    Periodicity,
    RateConvention,
    RateTier,
    RefinancingResult,
)


# ---------------------------------------------------------------------------
# Formules analytiques auxiliaires (Mode 2 : Annuités constantes)
# ---------------------------------------------------------------------------


def constant_annuity_amortized_debt(
    principal: float,
    periodic_rate: float,
    total_periods: int,
    period: int,
) -> float:
    """Dette amortie R_p après la p-ième annuité pour un emprunt à annuités constantes."""
    if period < 0 or period > total_periods:
        raise ValueError(f"La période p doit être comprise entre 0 et {total_periods}.")
    if period == 0:
        return 0.0
    if period == total_periods:
        return float(principal)
    if abs(periodic_rate) < ZERO_RATE_TOL:
        return principal * (period / total_periods)
    return principal * (((1.0 + periodic_rate) ** period - 1.0) / ((1.0 + periodic_rate) ** total_periods - 1.0))


def constant_annuity_remaining_debt(
    principal: float,
    periodic_rate: float,
    total_periods: int,
    period: int,
) -> float:
    """Dette non amortie C_p = C_0 - R_p après la p-ième annuité (mode anc)."""
    return principal - constant_annuity_amortized_debt(principal, periodic_rate, total_periods, period)


# ---------------------------------------------------------------------------
# Générateur principal de tableaux d'amortissement (6 modes)
# ---------------------------------------------------------------------------


def build_loan_schedule(
    *,
    principal: float,
    mode: LoanMode,
    periods: Optional[int] = None,
    periodic_rate: Optional[float] = None,
    annual_rate: Optional[float] = None,
    periodicity: Periodicity = Periodicity.ANNUAL,
    rate_convention: RateConvention = RateConvention.EQUIVALENT,
    growth_rate: Optional[float] = None,
    tiers: Optional[Sequence[RateTier]] = None,
    step_rate_row_by_step: bool = False,
    label: str = "",
) -> LoanSchedule:
    """Construit le tableau d'amortissement complet pour l'un des 6 modes d'emprunt indivis."""
    if not math.isfinite(principal) or principal <= 0.0:
        raise ValueError("Le capital emprunté C_0 doit être strictement positif.")

    if mode is LoanMode.STEP_RATE:
        return _build_step_rate_schedule(
            principal=principal,
            tiers=tiers,
            periodicity=periodicity,
            rate_convention=rate_convention,
            step_rate_row_by_step=step_rate_row_by_step,
            label=label,
        )

    if periods is None or not isinstance(periods, int) or isinstance(periods, bool) or periods < 1:
        raise ValueError("Le nombre de périodes n doit être un entier >= 1.")

    resolved_periodic, resolved_annual = _resolve_rates(
        periodic_rate=periodic_rate,
        annual_rate=annual_rate,
        periodicity=periodicity,
        rate_convention=rate_convention,
    )

    if mode is LoanMode.IN_FINE:
        return _build_in_fine_schedule(
            principal, periods, resolved_periodic, resolved_annual, periodicity, rate_convention, label
        )
    if mode is LoanMode.CONSTANT_ANNUITY:
        return _build_constant_annuity_schedule(
            principal, periods, resolved_periodic, resolved_annual, periodicity, rate_convention, label
        )
    if mode is LoanMode.CONSTANT_AMORTIZATION:
        return _build_constant_amortization_schedule(
            principal, periods, resolved_periodic, resolved_annual, periodicity, rate_convention, label
        )
    if mode is LoanMode.GEOMETRIC_ANNUITY:
        if growth_rate is None:
            raise ValueError("Le taux de progression des annuités t est obligatoire pour le Mode 4.")
        return _build_geometric_annuity_schedule(
            principal,
            periods,
            resolved_periodic,
            resolved_annual,
            growth_rate,
            periodicity,
            rate_convention,
            label,
        )
    if mode is LoanMode.GEOMETRIC_AMORTIZATION:
        if growth_rate is None:
            raise ValueError("Le taux de progression des amortissements k est obligatoire pour le Mode 5.")
        return _build_geometric_amortization_schedule(
            principal,
            periods,
            resolved_periodic,
            resolved_annual,
            growth_rate,
            periodicity,
            rate_convention,
            label,
        )

    raise ValueError(f"Mode d'emprunt non supporté : {mode}")


def _resolve_rates(
    *,
    periodic_rate: Optional[float],
    annual_rate: Optional[float],
    periodicity: Periodicity,
    rate_convention: RateConvention,
) -> Tuple[float, float]:
    """Résout le couple (taux périodique, taux annuel) sans arrondi intermédiaire."""
    if periodic_rate is None and annual_rate is None:
        raise ValueError("Veuillez fournir soit un taux périodique, soit un taux annuel.")

    if periodic_rate is not None:
        if not math.isfinite(periodic_rate) or periodic_rate < 0.0:
            raise ValueError("Le taux périodique i doit être positif ou nul.")
        p_rate = float(periodic_rate)
        a_rate = (
            float(annual_rate)
            if annual_rate is not None
            else periodic_to_annual_rate(p_rate, periodicity, rate_convention)
        )
    else:
        assert annual_rate is not None
        if not math.isfinite(annual_rate) or annual_rate < 0.0:
            raise ValueError("Le taux annuel doit être positif ou nul.")
        a_rate = float(annual_rate)
        p_rate = annual_to_periodic_rate(a_rate, periodicity, rate_convention)

    return p_rate, a_rate


def _build_in_fine_schedule(
    principal: float,
    periods: int,
    i: float,
    annual_rate: float,
    periodicity: Periodicity,
    rate_convention: RateConvention,
    label: str,
) -> LoanSchedule:
    """Mode 1 : Remboursement In Fine."""
    rows: List[AmortizationRow] = []
    cumulative_m = 0.0

    for p in range(1, periods + 1):
        c_prev = principal
        interest = c_prev * i
        amort = principal if p == periods else 0.0
        annuity = interest + amort
        c_next = 0.0 if p == periods else principal
        cumulative_m += amort
        rows.append(
            AmortizationRow(
                period=p,
                opening_balance=c_prev,
                interest=interest,
                amortization=amort,
                annuity=annuity,
                closing_balance=c_next,
                cumulative_amortized=cumulative_m,
                applied_rate=i,
            )
        )

    total_i = sum(r.interest for r in rows)
    total_m = sum(r.amortization for r in rows)
    total_a = sum(r.annuity for r in rows)

    info = FormulaInfo(
        title="Mode 1 — Emprunt indivis : Remboursement In Fine",
        formula="I_p = C_0 · i  |  m_1 = ... = m_(n-1) = 0, m_n = C_0  |  a_n = C_0 · (1 + i)",
        latex=r"$I_p = C_0 \cdot i \quad ; \quad m_1 = \dots = m_{n-1} = 0,\; m_n = C_0 \quad ; \quad a_n = C_0(1 + i)$",
        parameters={
            "Capital C₀": f"{principal:.3f}",
            "Durée n": str(periods),
            "Taux périodique i": f"{i * 100:.4f} %",
            "Intérêt périodique Iₚ": f"{principal * i:.3f}",
            "Dernière annuité aₙ": f"{rows[-1].annuity:.3f}",
            "Total des intérêts Σ Iₚ": f"{total_i:.3f}",
        },
    )
    return LoanSchedule(
        mode=LoanMode.IN_FINE,
        principal=principal,
        periods=periods,
        periodic_rate=i,
        annual_rate=annual_rate,
        periodicity=periodicity,
        rate_convention=rate_convention,
        rows=rows,
        total_interest=total_i,
        total_amortization=total_m,
        total_annuities=total_a,
        formula_info=info,
        label=label,
    )


def _build_constant_annuity_schedule(
    principal: float,
    periods: int,
    i: float,
    annual_rate: float,
    periodicity: Periodicity,
    rate_convention: RateConvention,
    label: str,
) -> LoanSchedule:
    """Mode 2 : Remboursement par Annuités Constantes (anc)."""
    if abs(i) < ZERO_RATE_TOL:
        const_a = principal / periods
        formula = "a = C_0 / n  (cas i = 0)"
        latex = r"$a = \frac{C_0}{n}$"
    else:
        const_a = principal * (i / (1.0 - (1.0 + i) ** (-periods)))
        formula = "a = C_0 · i / [1 - (1 + i)^(-n)]   |   m_(p+1) = m_p · (1 + i)"
        latex = r"$a = C_0 \frac{i}{1 - (1 + i)^{-n}} \quad ; \quad m_{p+1} = m_p(1 + i) \quad ; \quad R_p = C_0 \frac{(1 + i)^p - 1}{(1 + i)^n - 1}$"

    rows: List[AmortizationRow] = []
    c_prev = principal
    cumulative_m = 0.0

    for p in range(1, periods + 1):
        interest = c_prev * i
        if p < periods:
            amort = const_a - interest
            annuity = const_a
            c_next = c_prev - amort
        else:
            # Ajustement de fin de tableau : C_(n-1) = m_n et Σ m_p = C_0
            amort = c_prev
            annuity = interest + amort
            c_next = 0.0

        cumulative_m += amort
        rows.append(
            AmortizationRow(
                period=p,
                opening_balance=c_prev,
                interest=interest,
                amortization=amort,
                annuity=annuity,
                closing_balance=c_next,
                cumulative_amortized=cumulative_m,
                applied_rate=i,
            )
        )
        c_prev = c_next

    total_i = sum(r.interest for r in rows)
    total_m = sum(r.amortization for r in rows)
    total_a = sum(r.annuity for r in rows)

    info = FormulaInfo(
        title="Mode 2 — Emprunt indivis : Annuités constantes (anc)",
        formula=formula,
        latex=latex,
        parameters={
            "Capital C₀": f"{principal:.3f}",
            "Durée n": str(periods),
            "Taux périodique i": f"{i * 100:.4f} %",
            "Annuité constante a": f"{const_a:.3f}",
            "Premier amortissement m₁": f"{rows[0].amortization:.3f}",
            "Total des intérêts Σ Iₚ": f"{total_i:.3f}",
        },
        notes=[
            "Loi de succession : mₚ₊₁ = mₚ · (1 + i).",
            "Dette amortie : Rₚ = C₀ · [(1 + i)ᵖ - 1] / [(1 + i)ⁿ - 1].",
        ],
    )
    return LoanSchedule(
        mode=LoanMode.CONSTANT_ANNUITY,
        principal=principal,
        periods=periods,
        periodic_rate=i,
        annual_rate=annual_rate,
        periodicity=periodicity,
        rate_convention=rate_convention,
        rows=rows,
        total_interest=total_i,
        total_amortization=total_m,
        total_annuities=total_a,
        constant_annuity=const_a,
        formula_info=info,
        label=label,
    )


def _build_constant_amortization_schedule(
    principal: float,
    periods: int,
    i: float,
    annual_rate: float,
    periodicity: Periodicity,
    rate_convention: RateConvention,
    label: str,
) -> LoanSchedule:
    """Mode 3 : Remboursement par Amortissements Constants (amo)."""
    const_m = principal / periods
    rows: List[AmortizationRow] = []
    c_prev = principal
    cumulative_m = 0.0

    for p in range(1, periods + 1):
        interest = c_prev * i
        if p < periods:
            amort = const_m
            c_next = c_prev - amort
        else:
            amort = c_prev
            c_next = 0.0
        annuity = interest + amort
        cumulative_m += amort
        rows.append(
            AmortizationRow(
                period=p,
                opening_balance=c_prev,
                interest=interest,
                amortization=amort,
                annuity=annuity,
                closing_balance=c_next,
                cumulative_amortized=cumulative_m,
                applied_rate=i,
            )
        )
        c_prev = c_next

    total_i = sum(r.interest for r in rows)
    total_m = sum(r.amortization for r in rows)
    total_a = sum(r.annuity for r in rows)

    info = FormulaInfo(
        title="Mode 3 — Emprunt indivis : Amortissements constants (amo)",
        formula="m_p = m = C_0 / n   |   a_(p+1) = a_p - (C_0 / n) · i",
        latex=r"$m_p = m = \frac{C_0}{n} \qquad ; \qquad a_{p+1} = a_p - \frac{C_0}{n} i$",
        parameters={
            "Capital C₀": f"{principal:.3f}",
            "Durée n": str(periods),
            "Taux périodique i": f"{i * 100:.4f} %",
            "Amortissement constant m": f"{const_m:.3f}",
            "Première annuité a₁": f"{rows[0].annuity:.3f}",
            "Dernière annuité aₙ": f"{rows[-1].annuity:.3f}",
            "Total des intérêts Σ Iₚ": f"{total_i:.3f}",
        },
    )
    return LoanSchedule(
        mode=LoanMode.CONSTANT_AMORTIZATION,
        principal=principal,
        periods=periods,
        periodic_rate=i,
        annual_rate=annual_rate,
        periodicity=periodicity,
        rate_convention=rate_convention,
        rows=rows,
        total_interest=total_i,
        total_amortization=total_m,
        total_annuities=total_a,
        formula_info=info,
        label=label,
    )


def _build_geometric_annuity_schedule(
    principal: float,
    periods: int,
    i: float,
    annual_rate: float,
    growth_rate: float,
    periodicity: Periodicity,
    rate_convention: RateConvention,
    label: str,
) -> LoanSchedule:
    """Mode 4 : Annuités en Progression Géométrique a_(p+1) = a_p * (1 + t)."""
    if not math.isfinite(growth_rate) or growth_rate <= -1.0:
        raise ValueError("Le taux de progression t doit être strictement supérieur à -100 %.")

    t = float(growth_rate)
    if abs(t) < ZERO_RATE_TOL:
        # Cas particulier t = 0 -> identique aux annuités constantes
        base = _build_constant_annuity_schedule(
            principal, periods, i, annual_rate, periodicity, rate_convention, label
        )
        base.mode = LoanMode.GEOMETRIC_ANNUITY
        base.growth_rate = 0.0
        if base.formula_info is not None:
            base.formula_info.title = "Mode 4 — Annuités géométriques (cas t = 0 → anc)"
        return base

    if abs(t - i) < ZERO_RATE_TOL:
        a1 = principal * (1.0 + i) / periods
        formula = "Cas t = i : a_1 = C_0 · (1 + i) / n   |   a_(p+1) = a_p · (1 + t)"
        latex = r"$a_1 = \frac{C_0(1 + i)}{n} \qquad ; \qquad a_{p+1} = a_p(1 + t)$"
    else:
        ratio = (1.0 + t) / (1.0 + i)
        denom = ((1.0 + i) ** (-1.0)) * (((ratio ** periods) - 1.0) / (ratio - 1.0))
        a1 = principal / denom
        formula = "a_1 = C_0 / [(1 + i)^(-1) · (((1 + t)/(1 + i))^n - 1) / ((1 + t)/(1 + i) - 1)]"
        latex = r"$a_1 = C_0(1 + i)\frac{q - 1}{q^n - 1} \quad \mathrm{avec}\; q = \frac{1 + t}{1 + i} \quad ; \quad a_{p+1} = a_p(1 + t)$"

    rows: List[AmortizationRow] = []
    warnings: List[str] = []
    c_prev = principal
    cumulative_m = 0.0
    has_negative_amort = False

    for p in range(1, periods + 1):
        interest = c_prev * i
        if p < periods:
            annuity = a1 * ((1.0 + t) ** (p - 1))
            amort = annuity - interest
            c_next = c_prev - amort
        else:
            amort = c_prev
            annuity = interest + amort
            c_next = 0.0

        if amort < -1e-9:
            has_negative_amort = True

        cumulative_m += amort
        rows.append(
            AmortizationRow(
                period=p,
                opening_balance=c_prev,
                interest=interest,
                amortization=amort,
                annuity=annuity,
                closing_balance=c_next,
                cumulative_amortized=cumulative_m,
                applied_rate=i,
            )
        )
        c_prev = c_next

    if has_negative_amort:
        warnings.append(
            "Avertissement : amortissement négatif temporaire détecté (m_p < 0 car a_p < I_p). "
            "Le capital restant dû augmente temporairement avant d'être entièrement amorti à l'échéance."
        )

    total_i = sum(r.interest for r in rows)
    total_m = sum(r.amortization for r in rows)
    total_a = sum(r.annuity for r in rows)

    info = FormulaInfo(
        title="Mode 4 — Emprunt indivis : Annuités en progression géométrique",
        formula=formula,
        latex=latex,
        parameters={
            "Capital C₀": f"{principal:.3f}",
            "Durée n": str(periods),
            "Taux d'intérêt périodique i": f"{i * 100:.4f} %",
            "Taux de croissance des annuités t": f"{t * 100:.4f} %",
            "Première annuité a₁": f"{a1:.3f}",
            "Dernière annuité aₙ": f"{rows[-1].annuity:.3f}",
            "Total des intérêts Σ Iₚ": f"{total_i:.3f}",
        },
        notes=[
            "Relation des amortissements : mₚ₊₁ - (1 + i) · mₚ = t · aₚ.",
        ],
    )
    return LoanSchedule(
        mode=LoanMode.GEOMETRIC_ANNUITY,
        principal=principal,
        periods=periods,
        periodic_rate=i,
        annual_rate=annual_rate,
        periodicity=periodicity,
        rate_convention=rate_convention,
        rows=rows,
        total_interest=total_i,
        total_amortization=total_m,
        total_annuities=total_a,
        growth_rate=t,
        formula_info=info,
        warnings=warnings,
        label=label,
    )


def _build_geometric_amortization_schedule(
    principal: float,
    periods: int,
    i: float,
    annual_rate: float,
    growth_rate: float,
    periodicity: Periodicity,
    rate_convention: RateConvention,
    label: str,
) -> LoanSchedule:
    """Mode 5 : Amortissements en Progression Géométrique m_(p+1) = m_p * (1 + k)."""
    if not math.isfinite(growth_rate) or growth_rate <= -1.0:
        raise ValueError("Le taux de progression k doit être strictement supérieur à -100 %.")

    k = float(growth_rate)
    if abs(k) < ZERO_RATE_TOL:
        base = _build_constant_amortization_schedule(
            principal, periods, i, annual_rate, periodicity, rate_convention, label
        )
        base.mode = LoanMode.GEOMETRIC_AMORTIZATION
        base.growth_rate = 0.0
        if base.formula_info is not None:
            base.formula_info.title = "Mode 5 — Amortissements géométriques (cas k = 0 → amo)"
        return base

    m1 = principal * (k / ((1.0 + k) ** periods - 1.0))
    rows: List[AmortizationRow] = []
    c_prev = principal
    cumulative_m = 0.0

    for p in range(1, periods + 1):
        interest = c_prev * i
        if p < periods:
            amort = m1 * ((1.0 + k) ** (p - 1))
            c_next = c_prev - amort
        else:
            amort = c_prev
            c_next = 0.0
        annuity = interest + amort
        cumulative_m += amort
        rows.append(
            AmortizationRow(
                period=p,
                opening_balance=c_prev,
                interest=interest,
                amortization=amort,
                annuity=annuity,
                closing_balance=c_next,
                cumulative_amortized=cumulative_m,
                applied_rate=i,
            )
        )
        c_prev = c_next

    total_i = sum(r.interest for r in rows)
    total_m = sum(r.amortization for r in rows)
    total_a = sum(r.annuity for r in rows)

    info = FormulaInfo(
        title="Mode 5 — Emprunt indivis : Amortissements en progression géométrique",
        formula="m_1 = C_0 · k / [(1 + k)^n - 1]   |   m_p = m_1 · (1 + k)^(p-1)",
        latex=r"$m_1 = C_0 \frac{k}{(1 + k)^n - 1} \qquad ; \qquad m_p = m_1 (1 + k)^{p-1}$",
        parameters={
            "Capital C₀": f"{principal:.3f}",
            "Durée n": str(periods),
            "Taux d'intérêt périodique i": f"{i * 100:.4f} %",
            "Taux de croissance des amortissements k": f"{k * 100:.4f} %",
            "Premier amortissement m₁": f"{m1:.3f}",
            "Total des intérêts Σ Iₚ": f"{total_i:.3f}",
        },
    )
    return LoanSchedule(
        mode=LoanMode.GEOMETRIC_AMORTIZATION,
        principal=principal,
        periods=periods,
        periodic_rate=i,
        annual_rate=annual_rate,
        periodicity=periodicity,
        rate_convention=rate_convention,
        rows=rows,
        total_interest=total_i,
        total_amortization=total_m,
        total_annuities=total_a,
        growth_rate=k,
        formula_info=info,
        label=label,
    )


def _build_step_rate_schedule(
    *,
    principal: float,
    tiers: Optional[Sequence[RateTier]],
    periodicity: Periodicity,
    rate_convention: RateConvention,
    step_rate_row_by_step: bool,
    label: str,
) -> LoanSchedule:
    """Mode 6 : Emprunt à Taux Variables par Paliers (annuité constante a)."""
    if not tiers:
        raise ValueError("Veuillez définir au moins un palier de taux (durée, taux) pour le Mode 6.")

    tier_list = list(tiers)
    total_periods = 0
    for idx, tier in enumerate(tier_list, start=1):
        if not isinstance(tier.periods, int) or isinstance(tier.periods, bool) or tier.periods < 1:
            raise ValueError(f"Palier {idx} : le nombre de périodes doit être un entier >= 1.")
        if not math.isfinite(tier.rate) or tier.rate < 0.0:
            raise ValueError(f"Palier {idx} : le taux d'intérêt doit être positif ou nul.")
        total_periods += tier.periods

    # Facteur d'actualisation multi-paliers : Σ [ (Π_{r<j} (1+i_r)^(-n_r)) * (1 - (1+i_j)^(-n_j)) / i_j ]
    discount_prefix = 1.0
    pv_factor = 0.0
    for tier in tier_list:
        if abs(tier.rate) < ZERO_RATE_TOL:
            tier_factor = float(tier.periods)
        else:
            tier_factor = (1.0 - (1.0 + tier.rate) ** (-tier.periods)) / tier.rate
        pv_factor += discount_prefix * tier_factor
        discount_prefix *= (1.0 + tier.rate) ** (-tier.periods)

    const_a = principal / pv_factor

    # Taux effectif unique i_eff
    if all(abs(tier.rate) < ZERO_RATE_TOL for tier in tier_list):
        i_eff = 0.0
    else:
        i_eff = solve_rate(
            annuity=const_a,
            periods=float(total_periods),
            v0=principal,
            timing=AnnuityTiming.END_OF_PERIOD,
        ).periodic_rate

    if step_rate_row_by_step:
        period_rates: List[float] = []
        for tier in tier_list:
            period_rates.extend([tier.rate] * tier.periods)
        schedule_note = "Tableau dressé avec les taux de chaque palier appliqués ligne par ligne."
    else:
        period_rates = [i_eff] * total_periods
        schedule_note = "Tableau dressé au taux effectif unique i_eff (convention du corrigé TD05 Ex 3)."

    rows: List[AmortizationRow] = []
    c_prev = principal
    cumulative_m = 0.0

    for p in range(1, total_periods + 1):
        r_p = period_rates[p - 1]
        interest = c_prev * r_p
        if p < total_periods:
            amort = const_a - interest
            annuity = const_a
            c_next = c_prev - amort
        else:
            amort = c_prev
            annuity = interest + amort
            c_next = 0.0

        cumulative_m += amort
        rows.append(
            AmortizationRow(
                period=p,
                opening_balance=c_prev,
                interest=interest,
                amortization=amort,
                annuity=annuity,
                closing_balance=c_next,
                cumulative_amortized=cumulative_m,
                applied_rate=r_p,
            )
        )
        c_prev = c_next

    total_i = sum(r.interest for r in rows)
    total_m = sum(r.amortization for r in rows)
    total_a = sum(r.annuity for r in rows)
    annual_eff = periodic_to_annual_rate(i_eff, periodicity, rate_convention)

    tiers_desc = ", ".join(f"({t.periods} pér., {t.rate * 100:.3f} %)" for t in tier_list)
    info = FormulaInfo(
        title="Mode 6 — Emprunt indivis : Taux variables par paliers",
        formula="C_0 = a · Σ [ (Π_{r=1..j-1} (1 + i_r)^(-n_r)) · (1 - (1 + i_j)^(-n_j)) / i_j ]",
        latex=r"$C_0 = a \sum_{j=1}^{M} \left[\left(\prod_{r=1}^{j-1} (1 + i_r)^{-n_r}\right) \frac{1 - (1 + i_j)^{-n_j}}{i_j}\right]$",
        parameters={
            "Capital C₀": f"{principal:.3f}",
            "Durée totale n": str(total_periods),
            "Paliers (nⱼ, iⱼ)": tiers_desc,
            "Annuité constante a": f"{const_a:.3f}",
            "Taux effectif i (eff.)": f"{i_eff * 100:.4f} %",
            "Total des intérêts Σ Iₚ": f"{total_i:.3f}",
        },
        notes=[schedule_note],
    )
    return LoanSchedule(
        mode=LoanMode.STEP_RATE,
        principal=principal,
        periods=total_periods,
        periodic_rate=i_eff,
        annual_rate=annual_eff,
        periodicity=periodicity,
        rate_convention=rate_convention,
        rows=rows,
        total_interest=total_i,
        total_amortization=total_m,
        total_annuities=total_a,
        effective_rate=i_eff,
        constant_annuity=const_a,
        tiers=tier_list,
        step_rate_row_by_step=step_rate_row_by_step,
        formula_info=info,
        label=label,
    )


# ---------------------------------------------------------------------------
# Inspection de période & filtrage de lignes
# ---------------------------------------------------------------------------


def inspect_period(schedule: LoanSchedule, period: int) -> PeriodInspection:
    """Retourne R_p (dette amortie) et C_0 - R_p (dette non amortie) après la p-ième annuité."""
    if not isinstance(period, int) or isinstance(period, bool) or period < 1 or period > schedule.periods:
        raise ValueError(f"La période p doit être un entier compris entre 1 et {schedule.periods}.")
    row = schedule.rows[period - 1]
    amortized = row.cumulative_amortized
    remaining = row.closing_balance
    return PeriodInspection(
        period=period,
        amortized_debt=amortized,
        remaining_debt=remaining,
        amortized_ratio=amortized / schedule.principal,
        row=row,
    )


def filter_schedule_rows(schedule: LoanSchedule, periods: Sequence[int]) -> List[AmortizationRow]:
    """Filtre les lignes d'un tableau d'amortissement pour les périodes demandées."""
    period_set = set(periods)
    return [row for row in schedule.rows if row.period in period_set]


# ---------------------------------------------------------------------------
# Outils d'aide à la décision (Onglet 3)
# ---------------------------------------------------------------------------


def compare_loan_offers(offers: Sequence[Tuple[str, LoanSchedule]]) -> LoanComparisonResult:
    """Compare jusqu'à plusieurs offres d'emprunt (ex. 2 à 3 organismes) sur un même C_0."""
    if len(offers) < 2:
        raise ValueError("Veuillez fournir au moins 2 offres d'emprunt à comparer.")

    base_principal = offers[0][1].principal
    for name, sched in offers[1:]:
        if abs(sched.principal - base_principal) > 1e-4:
            raise ValueError(
                f"Toutes les offres doivent porter sur le même capital C_0 "
                f"(« {name} » a {sched.principal:.3f} au lieu de {base_principal:.3f})."
            )

    items: List[LoanComparisonItem] = []
    for name, sched in offers:
        items.append(
            LoanComparisonItem(
                name=name,
                schedule=sched,
                total_cost=sched.total_annuities,
                total_interest=sched.total_interest,
                first_annuity=sched.rows[0].annuity,
                last_annuity=sched.rows[-1].annuity,
            )
        )

    min_cost = min(item.total_cost for item in items)
    max_cost = max(item.total_cost for item in items)
    best_name = ""
    for item in items:
        if abs(item.total_cost - min_cost) <= 1e-6:
            item.is_best = True
            if not best_name:
                best_name = item.name

    max_savings = max_cost - min_cost
    info = FormulaInfo(
        title="Comparaison d'offres d'emprunt indivis",
        formula="Coût total = Σ a_p = C_0 + Σ I_p   |   Meilleure offre = min(Σ a_p)",
        latex=r"$\mathrm{Co\hat{u}t\ total} = \sum_{p=1}^{n} a_p = C_0 + \sum_{p=1}^{n} I_p$",
        parameters={
            "Capital emprunté C₀": f"{base_principal:.3f}",
            "Nombre d'offres comparées": str(len(items)),
            "Meilleure offre": best_name,
            "Économie maximale vs offre la plus coûteuse": f"{max_savings:.3f}",
        },
    )
    return LoanComparisonResult(
        principal=base_principal,
        items=items,
        best_offer_name=best_name,
        max_savings=max_savings,
        formula_info=info,
    )


def simulate_refinancing(
    *,
    original_schedule: LoanSchedule,
    repayment_period: int,
    new_periodic_rate: Optional[float] = None,
    new_annual_rate: Optional[float] = None,
    new_mode: LoanMode = LoanMode.CONSTANT_AMORTIZATION,
    new_periodicity: Optional[Periodicity] = None,
    new_rate_convention: Optional[RateConvention] = None,
) -> RefinancingResult:
    """Simule un remboursement par anticipation à la date p et un refinancement sur n - p périodes."""
    n = original_schedule.periods
    if (
        not isinstance(repayment_period, int)
        or isinstance(repayment_period, bool)
        or repayment_period < 1
        or repayment_period >= n
    ):
        raise ValueError(
            f"La date de remboursement anticipé p doit être un entier strictement compris entre 1 et {n - 1}."
        )

    if new_mode not in (LoanMode.CONSTANT_AMORTIZATION, LoanMode.CONSTANT_ANNUITY, LoanMode.IN_FINE):
        raise ValueError("Le refinancement supporte les modes amo, anc ou in_fine.")

    row_p = original_schedule.rows[repayment_period - 1]
    a_p = row_p.annuity
    c_p = row_p.closing_balance
    s_p = a_p + c_p

    remaining_original = sum(row.annuity for row in original_schedule.rows[repayment_period:])
    remaining_periods = n - repayment_period

    new_sched = build_loan_schedule(
        principal=c_p,
        mode=new_mode,
        periods=remaining_periods,
        periodic_rate=new_periodic_rate,
        annual_rate=new_annual_rate,
        periodicity=new_periodicity or original_schedule.periodicity,
        rate_convention=new_rate_convention or original_schedule.rate_convention,
        label=f"Refinancement ({new_mode.value})",
    )

    new_total = new_sched.total_annuities
    net_savings = remaining_original - new_total
    is_opportune = net_savings > 1e-6

    if is_opportune:
        verdict = (
            f"Refinancement OPPORTUN : économie nette de {net_savings:.3f} "
            f"(nouveau total {new_total:.3f} contre {remaining_original:.3f} restants)."
        )
    elif abs(net_savings) <= 1e-6:
        verdict = "Refinancement NEUTRE : coût total identique à l'emprunt initial."
    else:
        verdict = (
            f"Refinancement NON OPPORTUN : surcoût de {-net_savings:.3f} "
            f"(nouveau total {new_total:.3f} contre {remaining_original:.3f} restants)."
        )

    info = FormulaInfo(
        title="Remboursement par anticipation & Refinancement",
        formula="S_p = a_p + C_p   |   Économie = Σ_{k=p+1..n} a_k - Σ_{k=1..n-p} a'_k",
        latex=r"$S_p = a_p + C_p \qquad ; \qquad \mathrm{\acute{E}conomie} = \sum_{k=p+1}^{n} a_k - \sum_{k=1}^{n-p} a'_k$",
        parameters={
            "Date d'anticipation p": str(repayment_period),
            "Annuité échue aₚ": f"{a_p:.3f}",
            "Capital restant dû Cₚ": f"{c_p:.3f}",
            "Montant total à verser Sₚ": f"{s_p:.3f}",
            "Décaissements restants (initial)": f"{remaining_original:.3f}",
            "Total du nouvel emprunt": f"{new_total:.3f}",
            "Économie nette": f"{net_savings:.3f}",
        },
        notes=[verdict],
    )
    return RefinancingResult(
        original_schedule=original_schedule,
        repayment_period=repayment_period,
        annuity_at_p=a_p,
        remaining_principal_at_p=c_p,
        total_due_at_p=s_p,
        remaining_original_outflows=remaining_original,
        new_schedule=new_sched,
        new_total_outflows=new_total,
        net_savings=net_savings,
        is_opportune=is_opportune,
        verdict=verdict,
        formula_info=info,
    )


def compare_buy_vs_rent(
    *,
    purchase_price: float,
    resale_value: float,
    monthly_rent: float,
    periods: int,
    periodic_rate: Optional[float] = None,
    annual_rate: Optional[float] = None,
    periodicity: Periodicity = Periodicity.MONTHLY,
    rate_convention: RateConvention = RateConvention.EQUIVALENT,
    down_payment: float = 0.0,
    timing: AnnuityTiming = AnnuityTiming.BEGINNING_OF_PERIOD,
) -> BuyVsRentResult:
    """Compare l'Achat (emprunt + valeur de revente) à la Location (TD04 Ex 8)."""
    if not math.isfinite(purchase_price) or purchase_price <= 0.0:
        raise ValueError("Le prix d'achat P doit être strictement positif.")
    if not math.isfinite(resale_value) or resale_value < 0.0:
        raise ValueError("La valeur de revente V_r doit être positive ou nulle.")
    if not math.isfinite(monthly_rent) or monthly_rent <= 0.0:
        raise ValueError("Le loyer périodique L doit être strictement positif.")
    if not math.isfinite(down_payment) or down_payment < 0.0 or down_payment > purchase_price:
        raise ValueError("L'apport initial doit être compris entre 0 et le prix d'achat.")
    if not isinstance(periods, int) or isinstance(periods, bool) or periods < 1:
        raise ValueError("La durée n doit être un entier >= 1.")

    p_rate, _ = _resolve_rates(
        periodic_rate=periodic_rate,
        annual_rate=annual_rate,
        periodicity=periodicity,
        rate_convention=rate_convention,
    )

    financed = purchase_price - down_payment
    factor = v0_factor(p_rate, float(periods), timing)
    loan_payment = financed / factor if financed > 0.0 else 0.0

    pv_resale = resale_value * ((1.0 + p_rate) ** (-periods))
    net_pv_buy = purchase_price - pv_resale
    net_pv_rent = monthly_rent * factor

    net_real_monthly = net_pv_buy / factor
    breakeven_resale = (purchase_price - net_pv_rent) * ((1.0 + p_rate) ** periods)
    monthly_advantage_buy = monthly_rent - net_real_monthly

    if monthly_advantage_buy > 1e-6:
        recommended = "Achat"
        verdict = (
            f"L'ACHAT est plus avantageux : mensualité réelle nette de {net_real_monthly:.3f} "
            f"contre un loyer de {monthly_rent:.3f} (gain de {monthly_advantage_buy:.3f}/période)."
        )
    elif monthly_advantage_buy < -1e-6:
        recommended = "Location"
        verdict = (
            f"La LOCATION est plus avantageuse : loyer de {monthly_rent:.3f} "
            f"contre une mensualité réelle nette d'achat de {net_real_monthly:.3f} "
            f"(écart de {-monthly_advantage_buy:.3f}/période)."
        )
    else:
        recommended = "Équivalent"
        verdict = "L'achat et la location sont financièrement équivalents."

    notes = [verdict]
    if breakeven_resale <= 0.0:
        notes.append(
            "La valeur de revente d'équilibre est négative ou nulle : l'achat reste avantageux "
            "même avec une valeur de revente nulle."
        )

    timing_factor_str = "(1 + i) · [1 - (1 + i)^(-n)] / i" if timing is AnnuityTiming.BEGINNING_OF_PERIOD else "[1 - (1 + i)^(-n)] / i"
    inv_timing_latex = (
        r"\frac{i}{(1 + i)\left[1 - (1 + i)^{-n}\right]}"
        if timing is AnnuityTiming.BEGINNING_OF_PERIOD
        else r"\frac{i}{1 - (1 + i)^{-n}}"
    )
    info = FormulaInfo(
        title=f"Comparateur Achat vs Location ({timing.label_fr})",
        formula=f"V_0(achat) = P - V_r(1 + i)^(-n)  |  a_nette = V_0(achat) / ({timing_factor_str})  |  V_r* = (P - V_0(loc))(1 + i)^n",
        latex=(
            rf"$V_0^{{\mathrm{{achat}}}} = P - V_r(1 + i)^{{-n}} \quad ; \quad "
            rf"a_{{\mathrm{{nette}}}} = V_0^{{\mathrm{{achat}}}} \cdot {inv_timing_latex} \quad ; \quad "
            rf"V_r^* = \left(P - V_0^{{\mathrm{{loc}}}}\right)(1 + i)^n$"
        ),
        parameters={
            "Prix d'achat P": f"{purchase_price:.3f}",
            "Valeur de revente Vᵣ": f"{resale_value:.3f}",
            "Loyer L": f"{monthly_rent:.3f}",
            "Durée n": str(periods),
            "Taux périodique i": f"{p_rate * 100:.4f} %",
            "Mensualité d'emprunt brute": f"{loan_payment:.3f}",
            "Mensualité réelle nette (Achat)": f"{net_real_monthly:.3f}",
            "Valeur de revente d'équilibre Vᵣ*": f"{breakeven_resale:.3f}",
        },
        notes=notes,
    )
    return BuyVsRentResult(
        purchase_price=purchase_price,
        down_payment=down_payment,
        financed_amount=financed,
        resale_value=resale_value,
        monthly_rent=monthly_rent,
        periods=periods,
        periodic_rate=p_rate,
        timing=timing,
        loan_monthly_payment=loan_payment,
        net_present_cost_buy=net_pv_buy,
        net_present_cost_rent=net_pv_rent,
        net_real_monthly_payment=net_real_monthly,
        breakeven_resale_value=breakeven_resale,
        monthly_advantage_buy=monthly_advantage_buy,
        recommended_option=recommended,
        verdict=verdict,
        formula_info=info,
    )
