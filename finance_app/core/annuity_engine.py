"""Moteur de calcul des intérêts composés, conversions de taux et suites d'annuités."""

from __future__ import annotations

import math
from typing import Callable, List, Optional, Sequence, Tuple

from core.models import (
    AnnuityResult,
    AnnuityTiming,
    FormulaInfo,
    NonIntegerPeriodsBreakdown,
    Periodicity,
    RateConvention,
    RateConversionResult,
    VariableAnnuityResult,
)

ZERO_RATE_TOL = 1e-12
RATE_SOLVER_LOWER = 1e-9
RATE_SOLVER_UPPER = 10.0


# ---------------------------------------------------------------------------
# Conversion des taux & intérêts composés
# ---------------------------------------------------------------------------


def annual_to_periodic_rate(
    annual_rate: float,
    periodicity: Periodicity,
    convention: RateConvention = RateConvention.EQUIVALENT,
) -> float:
    """Convertit un taux annuel (en décimal) en taux périodique."""
    if annual_rate <= -1.0:
        raise ValueError("Le taux annuel doit être strictement supérieur à -100 %.")
    if periodicity is Periodicity.ANNUAL:
        return float(annual_rate)

    if periodicity.is_multi_year:
        m = periodicity.years_per_period
        if convention is RateConvention.EQUIVALENT:
            return (1.0 + annual_rate) ** m - 1.0
        return annual_rate * m

    k = periodicity.periods_per_year
    if convention is RateConvention.EQUIVALENT:
        return (1.0 + annual_rate) ** (1.0 / k) - 1.0
    return annual_rate / k


def periodic_to_annual_rate(
    periodic_rate: float,
    periodicity: Periodicity,
    convention: RateConvention = RateConvention.EQUIVALENT,
) -> float:
    """Convertit un taux périodique (en décimal) en taux annuel."""
    if periodic_rate <= -1.0:
        raise ValueError("Le taux périodique doit être strictement supérieur à -100 %.")
    if periodicity is Periodicity.ANNUAL:
        return float(periodic_rate)

    if periodicity.is_multi_year:
        m = periodicity.years_per_period
        if convention is RateConvention.EQUIVALENT:
            return (1.0 + periodic_rate) ** (1.0 / m) - 1.0
        return periodic_rate / m

    k = periodicity.periods_per_year
    if convention is RateConvention.EQUIVALENT:
        return (1.0 + periodic_rate) ** k - 1.0
    return periodic_rate * k


def convert_rate_detailed(
    annual_rate: float,
    periodicity: Periodicity,
    convention: RateConvention = RateConvention.EQUIVALENT,
) -> RateConversionResult:
    """Convertit un taux annuel en taux périodique avec la formule pédagogique associée."""
    periodic = annual_to_periodic_rate(annual_rate, periodicity, convention)

    if periodicity is Periodicity.ANNUAL:
        formula = "i = t (périodicité annuelle)"
        latex = r"$i = t$"
    elif periodicity.is_multi_year:
        m = int(round(periodicity.years_per_period))
        if convention is RateConvention.EQUIVALENT:
            formula = f"t^({m}) = (1 + t)^{m} - 1"
            latex = rf"$t^{{({m})}} = (1 + t)^{{{m}}} - 1$"
        else:
            formula = f"i^({m}) = {m} × t"
            latex = rf"$i^{{({m})}} = {m} \cdot t$"
    else:
        k = int(round(periodicity.periods_per_year))
        if convention is RateConvention.EQUIVALENT:
            formula = f"t_{k} = (1 + t)^(1/{k}) - 1"
            latex = rf"$t_{{{k}}} = (1 + t)^{{\frac{{1}}{{{k}}}}} - 1$"
        else:
            formula = f"i_{k} = i / {k}"
            latex = rf"$i_{{{k}}} = \frac{{i}}{{{k}}}$"

    info = FormulaInfo(
        title=f"Conversion de taux ({convention.label_fr} — {periodicity.label_fr})",
        formula=formula,
        latex=latex,
        parameters={
            "Taux annuel t": f"{annual_rate * 100:.4f} %",
            "Périodicité": periodicity.label_fr,
            "Convention": convention.label_fr,
            "Taux périodique obtenu": f"{periodic * 100:.6f} %",
        },
    )
    return RateConversionResult(
        annual_rate=annual_rate,
        periodic_rate=periodic,
        periodicity=periodicity,
        convention=convention,
        formula_info=info,
    )


def capitalize(v0: float, rate: float, periods: float) -> float:
    """Capitalisation à intérêts composés : V_n = V_0 * (1 + i)^n."""
    if rate <= -1.0:
        raise ValueError("Le taux d'intérêt doit être strictement supérieur à -100 %.")
    return v0 * ((1.0 + rate) ** periods)


def discount(vn: float, rate: float, periods: float) -> float:
    """Actualisation à intérêts composés : V_0 = V_n * (1 + i)^(-n)."""
    if rate <= -1.0:
        raise ValueError("Le taux d'intérêt doit être strictement supérieur à -100 %.")
    return vn * ((1.0 + rate) ** (-periods))


# ---------------------------------------------------------------------------
# Suites d'annuités variables
# ---------------------------------------------------------------------------


def evaluate_variable_annuities(
    cashflows: Sequence[Tuple[int, float]],
    periodic_rate: float,
    horizon: Optional[int] = None,
) -> VariableAnnuityResult:
    """Évalue V_0 et V_n d'une suite d'annuités variables (k, A_k) aux dates 0..n."""
    if not cashflows:
        raise ValueError("La liste des flux d'annuités variables ne peut pas être vide.")
    if periodic_rate < 0.0:
        raise ValueError("Le taux d'intérêt périodique doit être positif ou nul.")

    normalized: List[Tuple[int, float]] = []
    for k, amount in cashflows:
        if k < 0:
            raise ValueError(f"L'indice de période k doit être >= 0 (reçu {k}).")
        normalized.append((int(k), float(amount)))

    normalized.sort(key=lambda item: item[0])
    max_k = normalized[-1][0]
    n = max_k if horizon is None else int(horizon)
    if n < max_k:
        raise ValueError(
            f"L'horizon n ({n}) doit être supérieur ou égal à la dernière date de flux ({max_k})."
        )

    v0 = sum(((1.0 + periodic_rate) ** (-k)) * amount for k, amount in normalized)
    vn = sum(((1.0 + periodic_rate) ** (n - k)) * amount for k, amount in normalized)
    total_payments = sum(amount for _, amount in normalized)
    capitalization_interest = vn - total_payments
    discount_difference = total_payments - v0

    info = FormulaInfo(
        title="Suites d'annuités variables (certaines temporaires)",
        formula="V_0 = Σ (1 + i)^(-k) · A_k   |   V_n = Σ (1 + i)^(n - k) · A_k",
        latex=r"$V_0 = \sum_{k=0}^{n} (1 + i)^{-k} A_k \qquad ; \qquad V_n = \sum_{k=0}^{n} (1 + i)^{n-k} A_k$",
        parameters={
            "Nombre de flux saisis": str(len(normalized)),
            "Horizon n": str(n),
            "Taux périodique i": f"{periodic_rate * 100:.4f} %",
            "Total des flux Σ Aₖ": f"{total_payments:.3f}",
            "Valeur actuelle V₀": f"{v0:.3f}",
            "Valeur acquise Vₙ": f"{vn:.3f}",
        },
        notes=[
            "Intérêts de capitalisation = Vₙ - Σ Aₖ.",
            "Différence d'actualisation = Σ Aₖ - V₀.",
        ],
    )
    return VariableAnnuityResult(
        cashflows=normalized,
        periodic_rate=periodic_rate,
        horizon=n,
        v0=v0,
        vn=vn,
        total_payments=total_payments,
        capitalization_interest=capitalization_interest,
        discount_difference=discount_difference,
        formula_info=info,
    )


# ---------------------------------------------------------------------------
# Outils internes : facteurs d'annuités constantes & solveur Brent (Python pur)
# ---------------------------------------------------------------------------


def vn_factor(rate: float, periods: float, timing: AnnuityTiming = AnnuityTiming.END_OF_PERIOD) -> float:
    """Facteur de capitalisation d'une suite d'annuités constantes unitaires."""
    if periods <= 0.0:
        return 0.0
    if abs(rate) < ZERO_RATE_TOL:
        return float(periods)
    base = ((1.0 + rate) ** periods - 1.0) / rate
    if timing is AnnuityTiming.BEGINNING_OF_PERIOD:
        return base * (1.0 + rate)
    return base


def v0_factor(rate: float, periods: float, timing: AnnuityTiming = AnnuityTiming.END_OF_PERIOD) -> float:
    """Facteur d'actualisation d'une suite d'annuités constantes unitaires."""
    if periods <= 0.0:
        return 0.0
    if abs(rate) < ZERO_RATE_TOL:
        return float(periods)
    base = (1.0 - (1.0 + rate) ** (-periods)) / rate
    if timing is AnnuityTiming.BEGINNING_OF_PERIOD:
        return base * (1.0 + rate)
    return base


def brent_root(
    func: Callable[[float], float],
    lower: float,
    upper: float,
    tol: float = 1e-13,
    max_iter: int = 200,
) -> float:
    """Résout func(x) = 0 sur [lower, upper] par la méthode de Brent (Python pur)."""
    a = float(lower)
    b = float(upper)
    fa = func(a)
    fb = func(b)

    if abs(fa) <= tol:
        return a
    if abs(fb) <= tol:
        return b
    if fa * fb > 0.0:
        raise ValueError(
            "La fonction ne change pas de signe sur l'intervalle de recherche du taux."
        )

    c = a
    fc = fa
    d = b - a
    e = d

    for _ in range(max_iter):
        if fb * fc > 0.0:
            c = a
            fc = fa
            d = b - a
            e = d

        if abs(fc) < abs(fb):
            a, b, c = b, c, b
            fa, fb, fc = fb, fc, fb

        tol1 = 2.0 * 2.220446049250313e-16 * abs(b) + 0.5 * tol
        xm = 0.5 * (c - b)

        if abs(xm) <= tol1 or abs(fb) <= tol:
            return b

        if abs(e) >= tol1 and abs(fa) > abs(fb):
            s = fb / fa
            if a == c:
                p = 2.0 * xm * s
                q = 1.0 - s
            else:
                q_ratio = fa / fc
                r_ratio = fb / fc
                p = s * (2.0 * xm * q_ratio * (q_ratio - r_ratio) - (b - a) * (r_ratio - 1.0))
                q = (q_ratio - 1.0) * (r_ratio - 1.0) * (s - 1.0)

            if p > 0.0:
                q = -q
            p = abs(p)

            cond1 = 2.0 * p < min(3.0 * xm * q - abs(tol1 * q), abs(e * q))
            if cond1 and q != 0.0:
                e = d
                d = p / q
            else:
                d = xm
                e = d
        else:
            d = xm
            e = d

        a = b
        fa = fb
        if abs(d) > tol1:
            b += d
        else:
            b += tol1 if xm > 0.0 else -tol1
        fb = func(b)

    return b


# ---------------------------------------------------------------------------
# Suites d'annuités constantes : V_n, V_0, a, n, i
# ---------------------------------------------------------------------------


def compute_future_value(
    annuity: float,
    periodic_rate: float,
    periods: float,
    *,
    timing: AnnuityTiming = AnnuityTiming.END_OF_PERIOD,
    shift_periods: int = 0,
) -> AnnuityResult:
    """Calcule V_n (et optionnellement V_{n+d}) d'une suite d'annuités constantes."""
    _validate_positive(annuity, "L'annuité a")
    _validate_positive(periods, "Le nombre de périodes n")
    _validate_non_negative(periodic_rate, "Le taux périodique i")
    _validate_non_negative_int(shift_periods, "Le décalage d")

    vn = annuity * vn_factor(periodic_rate, periods, timing)
    v0 = annuity * v0_factor(periodic_rate, periods, timing)
    v_shifted = vn * ((1.0 + periodic_rate) ** shift_periods) if shift_periods > 0 else None
    value = v_shifted if v_shifted is not None else vn

    if abs(periodic_rate) < ZERO_RATE_TOL:
        formula = "V_n = n · a  (cas i = 0)"
        latex = r"$V_n = n \cdot a$"
    elif timing is AnnuityTiming.END_OF_PERIOD:
        formula = "V_n = a · [(1 + i)^n - 1] / i"
        latex = r"$V_n = a \frac{(1 + i)^n - 1}{i}$"
    else:
        formula = "V_n = a · (1 + i) · [(1 + i)^n - 1] / i"
        latex = r"$V_n = a(1 + i)\frac{(1 + i)^n - 1}{i}$"
    if shift_periods > 0:
        formula += f"   ;   V_(n+{shift_periods}) = V_n · (1 + i)^{shift_periods}"
        latex = latex[:-1] + rf" \quad ; \quad V_{{n+{shift_periods}}} = V_n (1 + i)^{{{shift_periods}}}$"

    info = FormulaInfo(
        title=f"Valeur acquise d'annuités constantes — {timing.label_fr}",
        formula=formula,
        latex=latex,
        parameters={
            "Annuité a": f"{annuity:.3f}",
            "Nombre de périodes n": f"{periods:g}",
            "Taux périodique i": f"{periodic_rate * 100:.4f} %",
            "Valeur acquise Vₙ": f"{vn:.3f}",
            **(
                {f"Valeur décalée Vₙ₊{shift_periods}": f"{v_shifted:.3f}"}
                if v_shifted is not None
                else {}
            ),
        },
    )
    return AnnuityResult(
        target="Vn",
        value=value,
        v0=v0,
        vn=vn,
        annuity=annuity,
        periods=periods,
        periodic_rate=periodic_rate,
        timing=timing,
        shift_periods=shift_periods,
        v_shifted=v_shifted,
        formula_info=info,
    )


def compute_present_value(
    annuity: float,
    periodic_rate: float,
    periods: float,
    *,
    timing: AnnuityTiming = AnnuityTiming.END_OF_PERIOD,
    deferred_periods: int = 0,
) -> AnnuityResult:
    """Calcule V_0 (et optionnellement V_0^diff) d'une suite d'annuités constantes."""
    _validate_positive(annuity, "L'annuité a")
    _validate_positive(periods, "Le nombre de périodes n")
    _validate_non_negative(periodic_rate, "Le taux périodique i")
    _validate_non_negative_int(deferred_periods, "Le différé d")

    v0 = annuity * v0_factor(periodic_rate, periods, timing)
    vn = annuity * vn_factor(periodic_rate, periods, timing)
    v0_deferred = v0 * ((1.0 + periodic_rate) ** (-deferred_periods)) if deferred_periods > 0 else None
    value = v0_deferred if v0_deferred is not None else v0

    if abs(periodic_rate) < ZERO_RATE_TOL:
        formula = "V_0 = n · a  (cas i = 0)"
        latex = r"$V_0 = n \cdot a$"
    elif timing is AnnuityTiming.END_OF_PERIOD:
        formula = "V_0 = a · [1 - (1 + i)^(-n)] / i"
        latex = r"$V_0 = a \frac{1 - (1 + i)^{-n}}{i}$"
    else:
        formula = "V_0 = a · (1 + i) · [1 - (1 + i)^(-n)] / i"
        latex = r"$V_0 = a(1 + i)\frac{1 - (1 + i)^{-n}}{i}$"
    if deferred_periods > 0:
        formula += f"   ;   V_0^diff = V_0 · (1 + i)^(-{deferred_periods})"
        latex = latex[:-1] + rf" \quad ; \quad V_0^{{\mathrm{{diff}}}} = V_0 (1 + i)^{{-{deferred_periods}}}$"

    info = FormulaInfo(
        title=f"Valeur actuelle d'annuités constantes — {timing.label_fr}",
        formula=formula,
        latex=latex,
        parameters={
            "Annuité a": f"{annuity:.3f}",
            "Nombre de périodes n": f"{periods:g}",
            "Taux périodique i": f"{periodic_rate * 100:.4f} %",
            "Valeur actuelle V₀": f"{v0:.3f}",
            **(
                {f"Valeur différée V₀ᵈⁱᶠᶠ (d={deferred_periods})": f"{v0_deferred:.3f}"}
                if v0_deferred is not None
                else {}
            ),
        },
    )
    return AnnuityResult(
        target="V0",
        value=value,
        v0=v0,
        vn=vn,
        annuity=annuity,
        periods=periods,
        periodic_rate=periodic_rate,
        timing=timing,
        deferred_periods=deferred_periods,
        v0_deferred=v0_deferred,
        formula_info=info,
    )


def compute_annuity(
    *,
    periodic_rate: float,
    periods: float,
    v0: Optional[float] = None,
    vn: Optional[float] = None,
    timing: AnnuityTiming = AnnuityTiming.END_OF_PERIOD,
    shift_periods: int = 0,
    deferred_periods: int = 0,
) -> AnnuityResult:
    """Calcule le terme constant a à partir de V_0 ou de V_n."""
    _validate_exact_basis(v0, vn)
    _validate_positive(periods, "Le nombre de périodes n")
    _validate_non_negative(periodic_rate, "Le taux périodique i")
    _validate_non_negative_int(shift_periods, "Le décalage d")
    _validate_non_negative_int(deferred_periods, "Le différé d")

    if vn is not None:
        _validate_positive(vn, "La valeur acquise V_n")
        vn_base = vn * ((1.0 + periodic_rate) ** (-shift_periods)) if shift_periods > 0 else vn
        factor = vn_factor(periodic_rate, periods, timing)
        annuity = vn_base / factor
        v0_calc = annuity * v0_factor(periodic_rate, periods, timing)
        vn_calc = vn_base
        v_shifted = vn if shift_periods > 0 else None
        v0_deferred = None

        if abs(periodic_rate) < ZERO_RATE_TOL:
            formula = "a = V_n / n  (cas i = 0)"
            latex = r"$a = \frac{V_n}{n}$"
        elif timing is AnnuityTiming.END_OF_PERIOD:
            formula = "a = V_n · i / [(1 + i)^n - 1]"
            latex = r"$a = V_n \frac{i}{(1 + i)^n - 1}$"
        else:
            formula = "a = V_n · i / [(1 + i) · ((1 + i)^n - 1)]"
            latex = r"$a = \frac{V_n}{1 + i} \cdot \frac{i}{(1 + i)^n - 1}$"
    else:
        assert v0 is not None
        _validate_positive(v0, "La valeur actuelle V_0")
        v0_base = v0 * ((1.0 + periodic_rate) ** deferred_periods) if deferred_periods > 0 else v0
        factor = v0_factor(periodic_rate, periods, timing)
        annuity = v0_base / factor
        v0_calc = v0_base
        vn_calc = annuity * vn_factor(periodic_rate, periods, timing)
        v_shifted = None
        v0_deferred = v0 if deferred_periods > 0 else None

        if abs(periodic_rate) < ZERO_RATE_TOL:
            formula = "a = V_0 / n  (cas i = 0)"
            latex = r"$a = \frac{V_0}{n}$"
        elif timing is AnnuityTiming.END_OF_PERIOD:
            formula = "a = V_0 · i / [1 - (1 + i)^(-n)]"
            latex = r"$a = V_0 \frac{i}{1 - (1 + i)^{-n}}$"
        else:
            formula = "a = V_0 · i / [(1 + i) · (1 - (1 + i)^(-n))]"
            latex = r"$a = \frac{V_0}{1 + i} \cdot \frac{i}{1 - (1 + i)^{-n}}$"

    info = FormulaInfo(
        title=f"Calcul de l'annuité constante a — {timing.label_fr}",
        formula=formula,
        latex=latex,
        parameters={
            "Annuité calculée a": f"{annuity:.3f}",
            "Nombre de périodes n": f"{periods:g}",
            "Taux périodique i": f"{periodic_rate * 100:.4f} %",
            "Valeur actuelle V₀": f"{v0_calc:.3f}",
            "Valeur acquise Vₙ": f"{vn_calc:.3f}",
        },
    )
    return AnnuityResult(
        target="a",
        value=annuity,
        v0=v0_calc,
        vn=vn_calc,
        annuity=annuity,
        periods=periods,
        periodic_rate=periodic_rate,
        timing=timing,
        shift_periods=shift_periods,
        deferred_periods=deferred_periods,
        v_shifted=v_shifted,
        v0_deferred=v0_deferred,
        formula_info=info,
    )


def compute_periods(
    *,
    annuity: float,
    periodic_rate: float,
    v0: Optional[float] = None,
    vn: Optional[float] = None,
    timing: AnnuityTiming = AnnuityTiming.END_OF_PERIOD,
    shift_periods: int = 0,
    deferred_periods: int = 0,
) -> AnnuityResult:
    """Calcule le nombre de périodes n (avec décomposition n_0, X, Y si n est non entier)."""
    _validate_exact_basis(v0, vn)
    _validate_positive(annuity, "L'annuité a")
    _validate_non_negative(periodic_rate, "Le taux périodique i")
    _validate_non_negative_int(shift_periods, "Le décalage d")
    _validate_non_negative_int(deferred_periods, "Le différé d")

    a_eff = annuity * (1.0 + periodic_rate) if timing is AnnuityTiming.BEGINNING_OF_PERIOD else annuity
    warnings: List[str] = []

    if v0 is not None:
        _validate_positive(v0, "La valeur actuelle V_0")
        v0_base = v0 * ((1.0 + periodic_rate) ** deferred_periods) if deferred_periods > 0 else v0
        if abs(periodic_rate) < ZERO_RATE_TOL:
            n_val = v0_base / annuity
            formula = "n = V_0 / a  (cas i = 0)"
            latex = r"$n = \frac{V_0}{a}$"
        else:
            if a_eff <= v0_base * periodic_rate:
                raise ValueError("L'annuité est insuffisante pour couvrir les intérêts")
            n_val = -math.log(1.0 - (v0_base * periodic_rate) / a_eff) / math.log(1.0 + periodic_rate)
            if timing is AnnuityTiming.END_OF_PERIOD:
                formula = "n = -ln(1 - V_0 · i / a) / ln(1 + i)"
                latex = r"$n = -\frac{\ln\left(1 - \frac{V_0 \cdot i}{a}\right)}{\ln(1 + i)}$"
            else:
                formula = "n = -ln(1 - V_0 · i / [a(1 + i)]) / ln(1 + i)"
                latex = r"$n = -\frac{\ln\left(1 - \frac{V_0 \cdot i}{a(1 + i)}\right)}{\ln(1 + i)}$"

        v0_calc = v0_base
        vn_calc = annuity * vn_factor(periodic_rate, n_val, timing)
        v_shifted = None
        v0_deferred = v0 if deferred_periods > 0 else None
        basis = "V0"
    else:
        assert vn is not None
        _validate_positive(vn, "La valeur acquise V_n")
        vn_base = vn * ((1.0 + periodic_rate) ** (-shift_periods)) if shift_periods > 0 else vn
        if abs(periodic_rate) < ZERO_RATE_TOL:
            n_val = vn_base / annuity
            formula = "n = V_n / a  (cas i = 0)"
            latex = r"$n = \frac{V_n}{a}$"
        else:
            n_val = math.log(1.0 + (vn_base * periodic_rate) / a_eff) / math.log(1.0 + periodic_rate)
            if timing is AnnuityTiming.END_OF_PERIOD:
                formula = "n = ln(1 + V_n · i / a) / ln(1 + i)"
                latex = r"$n = \frac{\ln\left(1 + \frac{V_n \cdot i}{a}\right)}{\ln(1 + i)}$"
            else:
                formula = "n = ln(1 + V_n · i / [a(1 + i)]) / ln(1 + i)"
                latex = r"$n = \frac{\ln\left(1 + \frac{V_n \cdot i}{a(1 + i)}\right)}{\ln(1 + i)}$"

        vn_calc = vn_base
        v0_calc = annuity * v0_factor(periodic_rate, n_val, timing)
        v_shifted = vn if shift_periods > 0 else None
        v0_deferred = None
        basis = "Vn"

    breakdown = _compute_non_integer_breakdown(
        n_exact=n_val,
        annuity=annuity,
        periodic_rate=periodic_rate,
        v0_base=v0_calc,
        vn_base=vn_calc,
        basis=basis,
        timing=timing,
        warnings=warnings,
    )

    params = {
        "Nombre de périodes exact n": f"{n_val:.4f}",
        "Annuité a": f"{annuity:.3f}",
        "Taux périodique i": f"{periodic_rate * 100:.4f} %",
        "Valeur actuelle V₀": f"{v0_calc:.3f}",
        "Valeur acquise Vₙ": f"{vn_calc:.3f}",
    }
    notes: List[str] = []
    if breakdown is not None:
        params["Versements complets n₀"] = str(breakdown.n_floor)
        params["Complément X (au n₀-ième versement)"] = f"{breakdown.additional_payment_x:.3f}"
        params["Versement unique Y (1 période après)"] = f"{breakdown.subsequent_payment_y:.3f}"
        notes.append(
            f"n non entier ({n_val:.4f}) : soit {breakdown.n_floor} versements complets de {annuity:.3f} "
            f"+ complément X = {breakdown.additional_payment_x:.3f}, ou un versement Y = {breakdown.subsequent_payment_y:.3f} une période après."
        )

    info = FormulaInfo(
        title=f"Recherche du nombre de périodes n — {timing.label_fr}",
        formula=formula,
        latex=latex,
        parameters=params,
        notes=notes,
    )
    return AnnuityResult(
        target="n",
        value=n_val,
        v0=v0_calc,
        vn=vn_calc,
        annuity=annuity,
        periods=n_val,
        periodic_rate=periodic_rate,
        timing=timing,
        shift_periods=shift_periods,
        deferred_periods=deferred_periods,
        v_shifted=v_shifted,
        v0_deferred=v0_deferred,
        non_integer_breakdown=breakdown,
        formula_info=info,
        warnings=warnings,
    )


def _compute_non_integer_breakdown(
    *,
    n_exact: float,
    annuity: float,
    periodic_rate: float,
    v0_base: float,
    vn_base: float,
    basis: str,
    timing: AnnuityTiming,
    warnings: List[str],
) -> Optional[NonIntegerPeriodsBreakdown]:
    """Décompose un n non entier en (n_0, X, Y) pour V_0 ou V_n, fin ou début de période."""
    if abs(n_exact - round(n_exact)) <= 1e-6:
        return None

    n0 = int(math.floor(n_exact))
    if basis == "V0":
        pv_n0 = annuity * v0_factor(periodic_rate, n0, timing) if n0 > 0 else 0.0
        r0 = v0_base - pv_n0
        if timing is AnnuityTiming.END_OF_PERIOD:
            # Le n0-ième versement a lieu à la date n0 ; Y a lieu à la date n0 + 1
            x_val = r0 * ((1.0 + periodic_rate) ** n0)
            y_val = x_val * (1.0 + periodic_rate)
        else:
            # Les n0 versements ont lieu aux dates 0..(n0 - 1)
            if n0 >= 1:
                x_val = r0 * ((1.0 + periodic_rate) ** (n0 - 1))
                y_val = x_val * (1.0 + periodic_rate)
            else:
                x_val = r0
                y_val = r0 * (1.0 + periodic_rate)
    else:
        # basis == "Vn"
        vn_n0 = annuity * vn_factor(periodic_rate, n0, timing) if n0 > 0 else 0.0
        if timing is AnnuityTiming.END_OF_PERIOD:
            # À la date n0, les n0 versements valent vn_n0 -> complément X = V_n - V_{n0}
            x_val = vn_base - vn_n0
            r0 = x_val * ((1.0 + periodic_rate) ** (-n0))
            # Une période plus tard (date n0 + 1), vn_n0 devient vn_n0 * (1 + i)
            y_raw = vn_base - vn_n0 * (1.0 + periodic_rate)
            if y_raw < 0.0:
                warnings.append(
                    "Pour un versement décalé d'une période (Y), les intérêts cumulés sur le capital "
                    "atteint en n_0 suffisent déjà à dépasser la valeur cible V_n (Y ramené à 0)."
                )
                y_val = 0.0
            else:
                y_val = y_raw
        else:
            # En début de période, vn_n0 est déjà évalué en date n0 (1 période après le n0-ième versement en n0 - 1)
            y_val = vn_base - vn_n0
            x_val = y_val / (1.0 + periodic_rate)
            r0 = y_val * ((1.0 + periodic_rate) ** (-n0))

    return NonIntegerPeriodsBreakdown(
        n_exact=n_exact,
        n_floor=n0,
        remaining_present_value=r0,
        additional_payment_x=x_val,
        subsequent_payment_y=y_val,
        basis=basis,
        timing=timing,
    )


def solve_rate(
    *,
    annuity: float,
    periods: float,
    v0: Optional[float] = None,
    vn: Optional[float] = None,
    timing: AnnuityTiming = AnnuityTiming.END_OF_PERIOD,
    shift_periods: int = 0,
    deferred_periods: int = 0,
) -> AnnuityResult:
    """Résout numériquement le taux périodique i par la méthode de Brent sur ]1e-9, 10[."""
    _validate_exact_basis(v0, vn)
    _validate_positive(annuity, "L'annuité a")
    _validate_positive(periods, "Le nombre de périodes n")
    _validate_non_negative_int(shift_periods, "Le décalage d")
    _validate_non_negative_int(deferred_periods, "Le différé d")

    nominal_sum = annuity * periods

    if vn is not None:
        _validate_positive(vn, "La valeur acquise V_n")
        if (
            timing is AnnuityTiming.END_OF_PERIOD
            and abs(periods - 1.0) <= 1e-12
            and shift_periods == 0
        ):
            raise ValueError(
                "Le taux i est indéterminé pour 1 seul versement en fin de période sans décalage."
            )
        if abs(vn - nominal_sum) <= 1e-10 * max(1.0, vn):
            rate = 0.0
        elif vn < nominal_sum:
            raise ValueError(
                "Impossible de trouver un taux positif : V_n doit être strictement supérieur à n × a."
            )
        else:
            def f_vn(rate_candidate: float) -> float:
                val = annuity * vn_factor(rate_candidate, periods, timing)
                if shift_periods > 0:
                    val *= (1.0 + rate_candidate) ** shift_periods
                return val - vn

            if f_vn(RATE_SOLVER_LOWER) >= 0.0:
                rate = 0.0
            elif f_vn(RATE_SOLVER_UPPER) < 0.0:
                raise ValueError(
                    "Le taux recherché dépasse la borne maximale supportée (1000 % par période)."
                )
            else:
                rate = brent_root(f_vn, RATE_SOLVER_LOWER, RATE_SOLVER_UPPER)

        vn_base = annuity * vn_factor(rate, periods, timing)
        v0_calc = annuity * v0_factor(rate, periods, timing)
        v_shifted = vn if shift_periods > 0 else None
        v0_deferred = None
        formula = "Résolution numérique (Brent) de V_n = a · [(1 + i)^n - 1] / i"
        latex = r"$V_n = a \frac{(1 + i)^n - 1}{i}$"
        if timing is AnnuityTiming.BEGINNING_OF_PERIOD:
            formula = "Résolution numérique (Brent) de V_n = a(1 + i) · [(1 + i)^n - 1] / i"
            latex = r"$V_n = a(1 + i)\frac{(1 + i)^n - 1}{i}$"
    else:
        assert v0 is not None
        _validate_positive(v0, "La valeur actuelle V_0")
        if (
            timing is AnnuityTiming.BEGINNING_OF_PERIOD
            and abs(periods - 1.0) <= 1e-12
            and deferred_periods == 0
        ):
            raise ValueError(
                "Le taux i est indéterminé pour 1 seul versement en début de période sans différé."
            )
        if abs(v0 - nominal_sum) <= 1e-10 * max(1.0, v0):
            rate = 0.0
        elif v0 > nominal_sum:
            raise ValueError(
                "Impossible de trouver un taux positif : V_0 doit être strictement inférieur à n × a."
            )
        else:
            if (
                timing is AnnuityTiming.BEGINNING_OF_PERIOD
                and deferred_periods == 0
                and periods > 1.0
                and v0 <= annuity
            ):
                raise ValueError(
                    "Impossible de trouver un taux fini : en début de période, V_0 doit être strictement supérieur à a."
                )

            def f_v0(rate_candidate: float) -> float:
                val = annuity * v0_factor(rate_candidate, periods, timing)
                if deferred_periods > 0:
                    val *= (1.0 + rate_candidate) ** (-deferred_periods)
                return val - v0

            if f_v0(RATE_SOLVER_LOWER) <= 0.0:
                rate = 0.0
            elif f_v0(RATE_SOLVER_UPPER) > 0.0:
                raise ValueError(
                    "Le taux recherché dépasse la borne maximale supportée (1000 % par période)."
                )
            else:
                rate = brent_root(f_v0, RATE_SOLVER_LOWER, RATE_SOLVER_UPPER)

        v0_base = annuity * v0_factor(rate, periods, timing)
        vn_base = annuity * vn_factor(rate, periods, timing)
        v0_calc = v0_base
        v_shifted = None
        v0_deferred = v0 if deferred_periods > 0 else None
        formula = "Résolution numérique (Brent) de V_0 = a · [1 - (1 + i)^(-n)] / i"
        latex = r"$V_0 = a \frac{1 - (1 + i)^{-n}}{i}$"
        if timing is AnnuityTiming.BEGINNING_OF_PERIOD:
            formula = "Résolution numérique (Brent) de V_0 = a(1 + i) · [1 - (1 + i)^(-n)] / i"
            latex = r"$V_0 = a(1 + i)\frac{1 - (1 + i)^{-n}}{i}$"

    info = FormulaInfo(
        title=f"Recherche du taux périodique i — {timing.label_fr}",
        formula=formula,
        latex=latex,
        parameters={
            "Taux périodique résolu i": f"{rate * 100:.6f} %",
            "Annuité a": f"{annuity:.3f}",
            "Nombre de périodes n": f"{periods:g}",
            "Valeur actuelle V₀": f"{v0_calc:.3f}",
            "Valeur acquise Vₙ": f"{vn_base:.3f}",
        },
    )
    return AnnuityResult(
        target="i",
        value=rate,
        v0=v0_calc,
        vn=vn_base,
        annuity=annuity,
        periods=periods,
        periodic_rate=rate,
        timing=timing,
        shift_periods=shift_periods,
        deferred_periods=deferred_periods,
        v_shifted=v_shifted,
        v0_deferred=v0_deferred,
        formula_info=info,
    )


# ---------------------------------------------------------------------------
# Gardes internes
# ---------------------------------------------------------------------------


def _validate_positive(value: float, label: str) -> None:
    if not math.isfinite(value) or value <= 0.0:
        raise ValueError(f"{label} doit être strictement positif.")


def _validate_non_negative(value: float, label: str) -> None:
    if not math.isfinite(value) or value < 0.0:
        raise ValueError(f"{label} doit être positif ou nul.")


def _validate_non_negative_int(value: int, label: str) -> None:
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise ValueError(f"{label} doit être un entier positif ou nul.")


def _validate_exact_basis(v0: Optional[float], vn: Optional[float]) -> None:
    if (v0 is None and vn is None) or (v0 is not None and vn is not None):
        raise ValueError("Spécifiez exactement l'une des deux valeurs : V_0 ou V_n.")
