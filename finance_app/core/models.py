"""Modèles de données typés pour le moteur de mathématiques financières."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Tuple


class Currency(str, Enum):
    """Devises supportées par l'application."""

    DT = "DT"
    EUR = "EUR"
    USD = "USD"

    @property
    def default_decimals(self) -> int:
        """Nombre de décimales par défaut selon la devise (3 pour DT, 2 pour EUR/USD)."""
        return 3 if self is Currency.DT else 2


class RateConvention(str, Enum):
    """Convention de conversion d'un taux d'intérêt annuel."""

    EQUIVALENT = "equivalent"
    PROPORTIONAL = "proportional"

    @property
    def label_fr(self) -> str:
        if self is RateConvention.EQUIVALENT:
            return "Taux équivalent"
        return "Taux proportionnel"


class Periodicity(str, Enum):
    """Périodicités des flux et des remboursements."""

    ANNUAL = "annuelle"
    SEMIANNUAL = "semestrielle"
    QUARTERLY = "trimestrielle"
    MONTHLY = "mensuelle"
    BIENNIAL = "biennale"

    @property
    def periods_per_year(self) -> float:
        """Nombre de périodes par an (k). Pour biennale, vaut 0.5."""
        mapping = {
            Periodicity.ANNUAL: 1.0,
            Periodicity.SEMIANNUAL: 2.0,
            Periodicity.QUARTERLY: 4.0,
            Periodicity.MONTHLY: 12.0,
            Periodicity.BIENNIAL: 0.5,
        }
        return mapping[self]

    @property
    def years_per_period(self) -> float:
        """Nombre d'années par période (m = 1/k). Pour biennale, vaut 2.0."""
        return 1.0 / self.periods_per_year

    @property
    def is_multi_year(self) -> bool:
        """Indique si la période dépasse un an (ex. biennale)."""
        return self.years_per_period > 1.0

    @property
    def label_fr(self) -> str:
        labels = {
            Periodicity.ANNUAL: "Annuelle (1/an)",
            Periodicity.SEMIANNUAL: "Semestrielle (2/an)",
            Periodicity.QUARTERLY: "Trimestrielle (4/an)",
            Periodicity.MONTHLY: "Mensuelle (12/an)",
            Periodicity.BIENNIAL: "Biennale (tous les 2 ans)",
        }
        return labels[self]


class AnnuityTiming(str, Enum):
    """Position des versements dans chaque période."""

    END_OF_PERIOD = "fin"
    BEGINNING_OF_PERIOD = "debut"

    @property
    def label_fr(self) -> str:
        if self is AnnuityTiming.END_OF_PERIOD:
            return "Fin de période (terme échu)"
        return "Début de période (terme à échoir)"


class LoanMode(str, Enum):
    """Les 6 modes d'amortissement d'emprunt indivis du cours."""

    IN_FINE = "in_fine"
    CONSTANT_ANNUITY = "anc"
    CONSTANT_AMORTIZATION = "amo"
    GEOMETRIC_ANNUITY = "geom_annuity"
    GEOMETRIC_AMORTIZATION = "geom_amortization"
    STEP_RATE = "step_rate"

    @property
    def label_fr(self) -> str:
        labels = {
            LoanMode.IN_FINE: "1. Remboursement In Fine",
            LoanMode.CONSTANT_ANNUITY: "2. Annuités constantes (anc)",
            LoanMode.CONSTANT_AMORTIZATION: "3. Amortissements constants (amo)",
            LoanMode.GEOMETRIC_ANNUITY: "4. Annuités en progression géométrique",
            LoanMode.GEOMETRIC_AMORTIZATION: "5. Amortissements en progression géométrique",
            LoanMode.STEP_RATE: "6. Taux variables par paliers",
        }
        return labels[self]


@dataclass
class FormulaInfo:
    """Métadonnées pédagogiques affichées dans l'onglet Graphiques & Formules."""

    title: str
    formula: str
    parameters: Dict[str, str] = field(default_factory=dict)
    notes: List[str] = field(default_factory=list)
    latex: str = ""


@dataclass
class RateConversionResult:
    """Résultat d'une conversion de taux d'intérêt."""

    annual_rate: float
    periodic_rate: float
    periodicity: Periodicity
    convention: RateConvention
    formula_info: FormulaInfo


@dataclass
class NonIntegerPeriodsBreakdown:
    """Décomposition d'un nombre de périodes n non entier (n0, X, Y)."""

    n_exact: float
    n_floor: int
    remaining_present_value: float
    additional_payment_x: float
    subsequent_payment_y: float
    basis: str  # "V0" ou "Vn"
    timing: AnnuityTiming


@dataclass
class AnnuityResult:
    """Résultat d'un calcul sur une suite d'annuités constantes."""

    target: str  # "Vn", "V0", "a", "n", "i"
    value: float
    v0: float
    vn: float
    annuity: float
    periods: float
    periodic_rate: float
    timing: AnnuityTiming
    shift_periods: int = 0
    deferred_periods: int = 0
    v_shifted: Optional[float] = None
    v0_deferred: Optional[float] = None
    non_integer_breakdown: Optional[NonIntegerPeriodsBreakdown] = None
    formula_info: Optional[FormulaInfo] = None
    warnings: List[str] = field(default_factory=list)


@dataclass
class VariableAnnuityResult:
    """Résultat d'évaluation d'une suite d'annuités variables."""

    cashflows: List[Tuple[int, float]]
    periodic_rate: float
    horizon: int
    v0: float
    vn: float
    total_payments: float
    capitalization_interest: float
    discount_difference: float
    formula_info: Optional[FormulaInfo] = None


@dataclass
class RateTier:
    """Palier de taux pour un emprunt à taux variables (Mode 6)."""

    periods: int
    rate: float  # Taux périodique (en décimal, ex. 0.08 pour 8 %)


@dataclass
class AmortizationRow:
    """Ligne individuelle d'un tableau d'amortissement d'emprunt indivis."""

    period: int
    opening_balance: float  # C_(p-1) (CRD début)
    interest: float  # I_p
    amortization: float  # m_p
    annuity: float  # a_p
    closing_balance: float  # C_p = C_(p-1) - m_p
    cumulative_amortized: float  # R_p = sum_{k=1..p} m_k
    applied_rate: float  # Taux appliqué sur la période p


@dataclass
class PeriodInspection:
    """Synthèse de la dette à une période donnée p."""

    period: int
    amortized_debt: float  # R_p
    remaining_debt: float  # C_0 - R_p = C_p
    amortized_ratio: float  # R_p / C_0
    row: AmortizationRow


@dataclass
class LoanSchedule:
    """Tableau d'amortissement complet et métadonnées d'un emprunt indivis."""

    mode: LoanMode
    principal: float  # C_0
    periods: int  # n
    periodic_rate: float  # i (ou i_eff pour le mode 6)
    annual_rate: Optional[float]
    periodicity: Periodicity
    rate_convention: RateConvention
    rows: List[AmortizationRow]
    total_interest: float
    total_amortization: float
    total_annuities: float
    effective_rate: Optional[float] = None
    constant_annuity: Optional[float] = None
    growth_rate: Optional[float] = None  # t (mode 4) ou k (mode 5)
    tiers: Optional[List[RateTier]] = None
    step_rate_row_by_step: bool = False
    formula_info: Optional[FormulaInfo] = None
    warnings: List[str] = field(default_factory=list)
    label: str = ""


@dataclass
class LoanComparisonItem:
    """Entrée d'une comparaison multi-offres d'emprunt."""

    name: str
    schedule: LoanSchedule
    total_cost: float
    total_interest: float
    first_annuity: float
    last_annuity: float
    is_best: bool = False


@dataclass
class LoanComparisonResult:
    """Résultat de la comparaison de plusieurs offres sur un même C_0."""

    principal: float
    items: List[LoanComparisonItem]
    best_offer_name: str
    max_savings: float
    formula_info: Optional[FormulaInfo] = None


@dataclass
class RefinancingResult:
    """Résultat d'une simulation de remboursement anticipé et refinancement."""

    original_schedule: LoanSchedule
    repayment_period: int  # p
    annuity_at_p: float  # a_p
    remaining_principal_at_p: float  # C_p
    total_due_at_p: float  # S_p = a_p + C_p
    remaining_original_outflows: float  # sum_{k=p+1..n} a_k
    new_schedule: LoanSchedule
    new_total_outflows: float  # sum_{k=1..n-p} a'_k
    net_savings: float
    is_opportune: bool
    verdict: str
    formula_info: Optional[FormulaInfo] = None


@dataclass
class BuyVsRentResult:
    """Résultat de la comparaison Achat (emprunt + revente) vs Location."""

    purchase_price: float  # P
    down_payment: float  # E
    financed_amount: float  # C_0 = P - E
    resale_value: float  # V_r
    monthly_rent: float  # L
    periods: int  # n
    periodic_rate: float  # i_m
    timing: AnnuityTiming
    loan_monthly_payment: float
    net_present_cost_buy: float
    net_present_cost_rent: float
    net_real_monthly_payment: float
    breakeven_resale_value: float
    monthly_advantage_buy: float
    recommended_option: str  # "Achat", "Location" ou "Équivalent"
    verdict: str
    formula_info: Optional[FormulaInfo] = None
