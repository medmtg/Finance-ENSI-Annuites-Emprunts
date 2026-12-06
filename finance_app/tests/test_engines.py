"""Suite de tests unitaires pytest : benchmarks TD04/TD05/CH04 et cas limites."""

from __future__ import annotations

import math
import os
import sys

import pytest

# Garantit l'import de `core` quel que soit le répertoire courant d'exécution de pytest
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from core.annuity_engine import (  # noqa: E402
    annual_to_periodic_rate,
    capitalize,
    compute_annuity,
    compute_future_value,
    compute_periods,
    compute_present_value,
    discount,
    evaluate_variable_annuities,
    periodic_to_annual_rate,
    solve_rate,
)
from core.loan_engine import (  # noqa: E402
    build_loan_schedule,
    compare_buy_vs_rent,
    compare_loan_offers,
    constant_annuity_amortized_debt,
    constant_annuity_remaining_debt,
    filter_schedule_rows,
    inspect_period,
    simulate_refinancing,
)
from core.models import (  # noqa: E402
    AnnuityTiming,
    Currency,
    LoanMode,
    Periodicity,
    RateConvention,
    RateTier,
)
from core.validators import (  # noqa: E402
    format_currency,
    parse_float,
    parse_int,
    parse_period_filter,
    parse_rate_percent,
)


# ===========================================================================
# 1. Benchmarks obligatoires de la Section 5 (TD04, CH04, TD05)
# ===========================================================================


class TestSection5Benchmarks:
    """Validation exacte sur les 12 cas corrigés des TD et du cours."""

    def test_td04_ex1_future_value(self) -> None:
        res = compute_future_value(annuity=500.0, periodic_rate=0.12, periods=5)
        assert res.vn == pytest.approx(3176.424, abs=1e-3)

    def test_td04_ex2_proportional_quarterly(self) -> None:
        i4 = annual_to_periodic_rate(0.08, Periodicity.QUARTERLY, RateConvention.PROPORTIONAL)
        assert i4 == pytest.approx(0.02, abs=1e-12)
        res = compute_annuity(vn=5000.0, periodic_rate=i4, periods=12)
        assert res.annuity == pytest.approx(372.798, abs=1e-3)

    def test_td04_ex2_equivalent_quarterly(self) -> None:
        # Calcul exact en double précision : i4 = 1.08^(1/4) - 1 = 1.94265469... %
        # => a = 5000 * i4 / (1.08^3 - 1) = 374.001719... ≈ 374.002 DT
        i4 = annual_to_periodic_rate(0.08, Periodicity.QUARTERLY, RateConvention.EQUIVALENT)
        res = compute_annuity(vn=5000.0, periodic_rate=i4, periods=12)
        assert res.annuity == pytest.approx(374.002, abs=1e-3)

    def test_td04_ex3_present_value(self) -> None:
        res = compute_present_value(annuity=750.0, periodic_rate=0.10, periods=5)
        assert res.v0 == pytest.approx(2843.090, abs=1e-3)

    def test_td04_ex6_non_integer_periods(self) -> None:
        i_sem = annual_to_periodic_rate(0.010025, Periodicity.SEMIANNUAL, RateConvention.EQUIVALENT)
        assert i_sem == pytest.approx(0.005, abs=1e-10)

        res = compute_periods(v0=90000.0, annuity=5000.0, periodic_rate=i_sem)
        assert res.periods == pytest.approx(18.9093, abs=1e-4)
        assert res.non_integer_breakdown is not None
        assert res.non_integer_breakdown.n_floor == 18
        assert res.non_integer_breakdown.additional_payment_x == pytest.approx(4524.665, abs=1e-3)
        assert res.non_integer_breakdown.subsequent_payment_y == pytest.approx(4547.288, abs=1e-3)

    def test_td04_ex7_shifted_capitalization(self) -> None:
        res = compute_future_value(annuity=1000.0, periodic_rate=0.10, periods=16, shift_periods=4)
        assert res.vn == pytest.approx(35949.730, abs=1e-3)
        assert res.v_shifted == pytest.approx(52633.999, abs=1e-3)
        assert res.value == pytest.approx(52633.999, abs=1e-3)

    def test_ch04_geometric_amortization(self) -> None:
        sched = build_loan_schedule(
            principal=2442040.0,
            periods=5,
            mode=LoanMode.GEOMETRIC_AMORTIZATION,
            periodic_rate=0.05,
            growth_rate=0.10,
        )
        assert sched.rows[0].amortization == pytest.approx(400000.0, abs=1e-3)
        assert sched.rows[1].interest == pytest.approx(102102.0, abs=1e-3)
        assert sched.rows[3].interest == pytest.approx(55902.0, abs=1e-3)
        assert sched.total_amortization == pytest.approx(2442040.0, abs=1e-3)
        assert sched.rows[-1].closing_balance == pytest.approx(0.0, abs=1e-9)

    def test_td05_ex1_geometric_annuities(self) -> None:
        sched = build_loan_schedule(
            principal=70442.910,
            periods=24,
            mode=LoanMode.GEOMETRIC_ANNUITY,
            periodic_rate=0.03,
            growth_rate=0.05,
        )
        assert sched.rows[0].annuity == pytest.approx(2402.000, abs=1e-2)
        assert sched.rows[18].amortization == pytest.approx(4720.152, abs=1e-2)
        assert sched.total_interest == pytest.approx(36450.892, abs=1e-2)
        assert sched.total_amortization == pytest.approx(70442.910, abs=1e-3)

        # Vérifie le filtrage d'extrait de TD (1, 18, 19, 24)
        excerpt = filter_schedule_rows(sched, [1, 18, 19, 24])
        assert [r.period for r in excerpt] == [1, 18, 19, 24]

    def test_td05_ex3_step_rate_effective_and_row_by_row(self) -> None:
        tiers = [RateTier(4, 0.08), RateTier(4, 0.09), RateTier(4, 0.10)]
        sched_eff = build_loan_schedule(
            principal=110410.0,
            mode=LoanMode.STEP_RATE,
            tiers=tiers,
            step_rate_row_by_step=False,
        )
        assert sched_eff.constant_annuity == pytest.approx(15034.021, abs=1e-3)
        assert sched_eff.effective_rate is not None
        assert sched_eff.effective_rate == pytest.approx(0.08502, abs=1e-4)
        assert sched_eff.total_interest == pytest.approx(69998.252, abs=1e-2)
        assert sched_eff.total_amortization == pytest.approx(110410.0, abs=1e-3)

        # Variante ligne par ligne : même annuité constante, même total d'intérêts, solde final nul
        sched_step = build_loan_schedule(
            principal=110410.0,
            mode=LoanMode.STEP_RATE,
            tiers=tiers,
            step_rate_row_by_step=True,
        )
        assert sched_step.constant_annuity == pytest.approx(15034.021, abs=1e-3)
        assert sched_step.total_interest == pytest.approx(69998.252, abs=1e-2)
        assert sched_step.total_amortization == pytest.approx(110410.0, abs=1e-3)
        assert sched_step.rows[0].applied_rate == pytest.approx(0.08, abs=1e-12)
        assert sched_step.rows[4].applied_rate == pytest.approx(0.09, abs=1e-12)
        assert sched_step.rows[8].applied_rate == pytest.approx(0.10, abs=1e-12)
        assert sched_step.rows[-1].closing_balance == pytest.approx(0.0, abs=1e-9)

    def test_td05_ex4_org1_and_org2_comparison(self) -> None:
        org1 = build_loan_schedule(
            principal=60000.0,
            periods=8,
            mode=LoanMode.CONSTANT_ANNUITY,
            annual_rate=0.08,
            periodicity=Periodicity.ANNUAL,
            rate_convention=RateConvention.EQUIVALENT,
            label="Organisme 1",
        )
        assert org1.constant_annuity == pytest.approx(10440.886, abs=1e-3)
        assert org1.total_interest == pytest.approx(23527.085, abs=1e-2)

        org2 = build_loan_schedule(
            principal=60000.0,
            periods=4,
            mode=LoanMode.CONSTANT_ANNUITY,
            annual_rate=0.08,
            periodicity=Periodicity.BIENNIAL,
            rate_convention=RateConvention.EQUIVALENT,
            label="Organisme 2",
        )
        assert org2.periodic_rate == pytest.approx(0.1664, abs=1e-12)
        assert org2.constant_annuity == pytest.approx(21717.042, abs=1e-3)
        assert org2.total_interest == pytest.approx(26868.168, abs=1e-2)

        comp = compare_loan_offers([("Organisme 1", org1), ("Organisme 2", org2)])
        assert comp.best_offer_name == "Organisme 1"
        assert comp.max_savings == pytest.approx(26868.168 - 23527.085, abs=1e-2)

    def test_td05_ex5_early_repayment_and_refinancing(self) -> None:
        initial = build_loan_schedule(
            principal=100000.0,
            periods=12,
            mode=LoanMode.CONSTANT_ANNUITY,
            periodic_rate=0.132,
        )
        assert initial.constant_annuity == pytest.approx(17051.220, abs=1e-3)

        refi = simulate_refinancing(
            original_schedule=initial,
            repayment_period=4,
            new_periodic_rate=0.11,
            new_mode=LoanMode.CONSTANT_AMORTIZATION,
        )
        assert refi.remaining_principal_at_p == pytest.approx(81267.681, abs=1e-2)
        assert refi.total_due_at_p == pytest.approx(98318.901, abs=1e-2)
        assert refi.new_total_outflows == pytest.approx(121495.183, abs=1e-2)
        assert refi.is_opportune is True
        assert refi.net_savings > 0.0


# ===========================================================================
# 2. Preset TD04 Ex 8 (Achat vs Location)
# ===========================================================================


class TestBuyVsRent:
    """Validation du comparateur Achat vs Location (TD04 Ex 8)."""

    def test_td04_ex8_preset_beginning_of_period(self) -> None:
        res = compare_buy_vs_rent(
            purchase_price=9500.0,
            resale_value=3000.0,
            monthly_rent=300.0,
            periods=36,
            annual_rate=0.12,
            periodicity=Periodicity.MONTHLY,
            rate_convention=RateConvention.EQUIVALENT,
            down_payment=0.0,
            timing=AnnuityTiming.BEGINNING_OF_PERIOD,
        )
        # Vérifie que le taux mensuel équivalent exact est utilisé sans arrondi
        expected_im = (1.12 ** (1.0 / 12.0)) - 1.0
        assert res.periodic_rate == pytest.approx(expected_im, abs=1e-12)
        assert res.recommended_option == "Achat"
        assert res.net_real_monthly_payment < 300.0
        assert res.net_real_monthly_payment == pytest.approx(240.181, abs=1e-2)
        assert res.breakeven_resale_value == pytest.approx(423.037, abs=1e-2)

        # À la valeur de revente d'équilibre, la mensualité réelle nette égale exactement le loyer
        check = compare_buy_vs_rent(
            purchase_price=9500.0,
            resale_value=res.breakeven_resale_value,
            monthly_rent=300.0,
            periods=36,
            annual_rate=0.12,
            periodicity=Periodicity.MONTHLY,
            rate_convention=RateConvention.EQUIVALENT,
            timing=AnnuityTiming.BEGINNING_OF_PERIOD,
        )
        assert check.net_real_monthly_payment == pytest.approx(300.0, abs=1e-6)
        assert check.recommended_option == "Équivalent"

    def test_buy_vs_rent_end_of_period_toggle(self) -> None:
        res_end = compare_buy_vs_rent(
            purchase_price=9500.0,
            resale_value=3000.0,
            monthly_rent=300.0,
            periods=36,
            annual_rate=0.12,
            periodicity=Periodicity.MONTHLY,
            rate_convention=RateConvention.EQUIVALENT,
            timing=AnnuityTiming.END_OF_PERIOD,
        )
        assert res_end.timing is AnnuityTiming.END_OF_PERIOD
        # Vérification cohérence équilibre en fin de période
        check = compare_buy_vs_rent(
            purchase_price=9500.0,
            resale_value=res_end.breakeven_resale_value,
            monthly_rent=300.0,
            periods=36,
            annual_rate=0.12,
            periodicity=Periodicity.MONTHLY,
            rate_convention=RateConvention.EQUIVALENT,
            timing=AnnuityTiming.END_OF_PERIOD,
        )
        assert check.net_real_monthly_payment == pytest.approx(300.0, abs=1e-6)


# ===========================================================================
# 3. Cas limites & gardes mathématiques (Annuités & Taux)
# ===========================================================================


class TestAnnuityEdgeCases:
    """Cas limites : i = 0, annuité insuffisante, début de période, solveur de taux, annuités variables."""

    def test_rate_conversions_all_periodicities_and_roundtrip(self) -> None:
        assert annual_to_periodic_rate(0.08, Periodicity.BIENNIAL, RateConvention.EQUIVALENT) == pytest.approx(
            0.1664, abs=1e-12
        )
        assert annual_to_periodic_rate(0.08, Periodicity.BIENNIAL, RateConvention.PROPORTIONAL) == pytest.approx(
            0.16, abs=1e-12
        )
        for periodicity in Periodicity:
            for conv in RateConvention:
                p_rate = annual_to_periodic_rate(0.09, periodicity, conv)
                back = periodic_to_annual_rate(p_rate, periodicity, conv)
                assert back == pytest.approx(0.09, abs=1e-12)

    def test_compound_interest_roundtrip(self) -> None:
        vn = capitalize(10000.0, 0.075, 6)
        assert discount(vn, 0.075, 6) == pytest.approx(10000.0, abs=1e-9)

    def test_variable_annuities_consistency(self) -> None:
        flows = [(0, 1000.0), (1, 1500.0), (2, 2000.0), (4, 500.0)]
        res = evaluate_variable_annuities(flows, periodic_rate=0.06)
        assert res.horizon == 4
        assert res.total_payments == pytest.approx(5000.0, abs=1e-9)
        assert res.vn == pytest.approx(res.v0 * (1.06 ** 4), abs=1e-9)
        assert res.capitalization_interest == pytest.approx(res.vn - 5000.0, abs=1e-9)
        assert res.discount_difference == pytest.approx(5000.0 - res.v0, abs=1e-9)

    def test_zero_rate_all_annuity_functions(self) -> None:
        for timing in AnnuityTiming:
            fv = compute_future_value(500.0, 0.0, 10, timing=timing)
            assert fv.vn == pytest.approx(5000.0, abs=1e-9)
            pv = compute_present_value(500.0, 0.0, 10, timing=timing)
            assert pv.v0 == pytest.approx(5000.0, abs=1e-9)
            ann = compute_annuity(v0=5000.0, periodic_rate=0.0, periods=10, timing=timing)
            assert ann.annuity == pytest.approx(500.0, abs=1e-9)
            per = compute_periods(v0=5000.0, annuity=500.0, periodic_rate=0.0, timing=timing)
            assert per.periods == pytest.approx(10.0, abs=1e-9)
            rate = solve_rate(v0=5000.0, annuity=500.0, periods=10, timing=timing)
            assert rate.periodic_rate == pytest.approx(0.0, abs=1e-9)

    def test_insufficient_annuity_raises_french_value_error(self) -> None:
        with pytest.raises(ValueError, match="insuffisante pour couvrir les intérêts"):
            compute_periods(v0=100000.0, annuity=5000.0, periodic_rate=0.05)

        with pytest.raises(ValueError, match="insuffisante pour couvrir les intérêts"):
            compute_periods(
                v0=100000.0,
                annuity=4000.0,
                periodic_rate=0.05,
                timing=AnnuityTiming.BEGINNING_OF_PERIOD,
            )

    def test_beginning_of_period_and_deferred(self) -> None:
        fv_end = compute_future_value(1000.0, 0.08, 6, timing=AnnuityTiming.END_OF_PERIOD)
        fv_beg = compute_future_value(1000.0, 0.08, 6, timing=AnnuityTiming.BEGINNING_OF_PERIOD)
        assert fv_beg.vn == pytest.approx(fv_end.vn * 1.08, abs=1e-9)

        pv_def = compute_present_value(1000.0, 0.08, 6, deferred_periods=3)
        assert pv_def.v0_deferred == pytest.approx(pv_def.v0 * (1.08 ** -3), abs=1e-9)

        # Solveur inverse a en début de période
        ann_beg = compute_annuity(
            vn=fv_beg.vn, periodic_rate=0.08, periods=6, timing=AnnuityTiming.BEGINNING_OF_PERIOD
        )
        assert ann_beg.annuity == pytest.approx(1000.0, abs=1e-9)

    def test_non_integer_n_extensions_beginning_and_vn(self) -> None:
        # Début de période depuis V0 : la somme actualisée de n0 versements + X (en n0-1) ou Y (en n0) égale V0
        res_v0_beg = compute_periods(
            v0=20000.0,
            annuity=3000.0,
            periodic_rate=0.05,
            timing=AnnuityTiming.BEGINNING_OF_PERIOD,
        )
        bd = res_v0_beg.non_integer_breakdown
        assert bd is not None
        pv_n0 = compute_present_value(
            3000.0, 0.05, bd.n_floor, timing=AnnuityTiming.BEGINNING_OF_PERIOD
        ).v0
        assert pv_n0 + bd.additional_payment_x * (1.05 ** -(bd.n_floor - 1)) == pytest.approx(
            20000.0, abs=1e-6
        )
        assert pv_n0 + bd.subsequent_payment_y * (1.05 ** -bd.n_floor) == pytest.approx(
            20000.0, abs=1e-6
        )

        # Depuis Vn (début de période)
        res_vn_beg = compute_periods(
            vn=25000.0,
            annuity=3000.0,
            periodic_rate=0.05,
            timing=AnnuityTiming.BEGINNING_OF_PERIOD,
        )
        bd_vn = res_vn_beg.non_integer_breakdown
        assert bd_vn is not None
        vn_n0 = compute_future_value(
            3000.0, 0.05, bd_vn.n_floor, timing=AnnuityTiming.BEGINNING_OF_PERIOD
        ).vn
        assert vn_n0 + bd_vn.additional_payment_x * 1.05 == pytest.approx(25000.0, abs=1e-6)
        assert vn_n0 + bd_vn.subsequent_payment_y == pytest.approx(25000.0, abs=1e-6)

        # Depuis Vn (fin de période)
        res_vn_end = compute_periods(
            vn=25000.0,
            annuity=3000.0,
            periodic_rate=0.05,
            timing=AnnuityTiming.END_OF_PERIOD,
        )
        bd_end = res_vn_end.non_integer_breakdown
        assert bd_end is not None
        vn_n0_end = compute_future_value(
            3000.0, 0.05, bd_end.n_floor, timing=AnnuityTiming.END_OF_PERIOD
        ).vn
        assert vn_n0_end + bd_end.additional_payment_x == pytest.approx(25000.0, abs=1e-6)

    def test_solve_rate_accuracy_and_guards(self) -> None:
        # Round-trip sur V_n et V_0, fin et début de période
        for timing in AnnuityTiming:
            fv = compute_future_value(1250.0, 0.0725, 9, timing=timing).vn
            solved_vn = solve_rate(vn=fv, annuity=1250.0, periods=9, timing=timing)
            assert solved_vn.periodic_rate == pytest.approx(0.0725, abs=1e-9)

            pv = compute_present_value(1250.0, 0.0725, 9, timing=timing).v0
            solved_v0 = solve_rate(v0=pv, annuity=1250.0, periods=9, timing=timing)
            assert solved_v0.periodic_rate == pytest.approx(0.0725, abs=1e-9)

        # Gardes d'impossibilité
        with pytest.raises(ValueError):
            solve_rate(vn=4000.0, annuity=1000.0, periods=5)  # V_n < n * a
        with pytest.raises(ValueError):
            solve_rate(v0=6000.0, annuity=1000.0, periods=5)  # V_0 > n * a
        with pytest.raises(ValueError):
            solve_rate(
                v0=900.0, annuity=1000.0, periods=5, timing=AnnuityTiming.BEGINNING_OF_PERIOD
            )  # V_0 <= a en début de période
        with pytest.raises(ValueError):
            solve_rate(v0=1000.0, annuity=1000.0, periods=1, timing=AnnuityTiming.BEGINNING_OF_PERIOD)


# ===========================================================================
# 4. Cas limites & invariants des Emprunts Indivis (6 modes)
# ===========================================================================


class TestLoanEdgeCases:
    """Invariants d'amortissement, cas i = 0, t = i, t = 0, k = 0, amortissement négatif."""

    def test_in_fine_and_amo_modes(self) -> None:
        sched_if = build_loan_schedule(
            principal=50000.0, periods=5, mode=LoanMode.IN_FINE, periodic_rate=0.06
        )
        assert all(r.amortization == 0.0 for r in sched_if.rows[:-1])
        assert sched_if.rows[-1].amortization == pytest.approx(50000.0, abs=1e-9)
        assert sched_if.total_interest == pytest.approx(50000.0 * 0.06 * 5, abs=1e-6)

        sched_amo = build_loan_schedule(
            principal=50000.0, periods=5, mode=LoanMode.CONSTANT_AMORTIZATION, periodic_rate=0.06
        )
        # Loi de succession des annuités : a_{p+1} = a_p - (C_0 / n) * i
        step = (50000.0 / 5) * 0.06
        for idx in range(len(sched_amo.rows) - 1):
            diff = sched_amo.rows[idx].annuity - sched_amo.rows[idx + 1].annuity
            assert diff == pytest.approx(step, abs=1e-9)

    def test_constant_annuity_analytical_rp_and_inspector(self) -> None:
        sched = build_loan_schedule(
            principal=80000.0, periods=10, mode=LoanMode.CONSTANT_ANNUITY, periodic_rate=0.07
        )
        for p in range(1, 11):
            insp = inspect_period(sched, p)
            rp_formula = constant_annuity_amortized_debt(80000.0, 0.07, 10, p)
            cp_formula = constant_annuity_remaining_debt(80000.0, 0.07, 10, p)
            assert insp.amortized_debt == pytest.approx(rp_formula, abs=1e-6)
            assert insp.remaining_debt == pytest.approx(cp_formula, abs=1e-6)
            assert insp.amortized_debt + insp.remaining_debt == pytest.approx(80000.0, abs=1e-6)

    def test_mode4_special_cases_t_eq_0_t_eq_i_and_negative_amort(self) -> None:
        # t = 0 -> identique à anc
        anc = build_loan_schedule(
            principal=40000.0, periods=6, mode=LoanMode.CONSTANT_ANNUITY, periodic_rate=0.08
        )
        g0 = build_loan_schedule(
            principal=40000.0,
            periods=6,
            mode=LoanMode.GEOMETRIC_ANNUITY,
            periodic_rate=0.08,
            growth_rate=0.0,
        )
        assert g0.total_interest == pytest.approx(anc.total_interest, abs=1e-6)

        # t = i -> a_1 = C_0 * (1 + i) / n
        gi = build_loan_schedule(
            principal=40000.0,
            periods=8,
            mode=LoanMode.GEOMETRIC_ANNUITY,
            periodic_rate=0.06,
            growth_rate=0.06,
        )
        assert gi.rows[0].annuity == pytest.approx(40000.0 * 1.06 / 8.0, abs=1e-6)
        assert gi.total_amortization == pytest.approx(40000.0, abs=1e-6)

        # Amortissement négatif temporaire (a_1 < I_1) : avertissement non bloquant, solde final = 0
        g_neg = build_loan_schedule(
            principal=100000.0,
            periods=10,
            mode=LoanMode.GEOMETRIC_ANNUITY,
            periodic_rate=0.10,
            growth_rate=0.25,
        )
        assert g_neg.rows[0].amortization < 0.0
        assert len(g_neg.warnings) >= 1
        assert "amortissement négatif" in g_neg.warnings[0].lower()
        assert g_neg.total_amortization == pytest.approx(100000.0, abs=1e-6)
        assert g_neg.rows[-1].closing_balance == pytest.approx(0.0, abs=1e-9)

    def test_mode5_k_eq_0_matches_amo(self) -> None:
        amo = build_loan_schedule(
            principal=30000.0, periods=6, mode=LoanMode.CONSTANT_AMORTIZATION, periodic_rate=0.05
        )
        g5 = build_loan_schedule(
            principal=30000.0,
            periods=6,
            mode=LoanMode.GEOMETRIC_AMORTIZATION,
            periodic_rate=0.05,
            growth_rate=0.0,
        )
        assert g5.total_interest == pytest.approx(amo.total_interest, abs=1e-6)

    def test_zero_rate_across_all_6_loan_modes(self) -> None:
        schedules = [
            build_loan_schedule(principal=12000.0, periods=6, mode=LoanMode.IN_FINE, periodic_rate=0.0),
            build_loan_schedule(
                principal=12000.0, periods=6, mode=LoanMode.CONSTANT_ANNUITY, periodic_rate=0.0
            ),
            build_loan_schedule(
                principal=12000.0, periods=6, mode=LoanMode.CONSTANT_AMORTIZATION, periodic_rate=0.0
            ),
            build_loan_schedule(
                principal=12000.0,
                periods=6,
                mode=LoanMode.GEOMETRIC_ANNUITY,
                periodic_rate=0.0,
                growth_rate=0.05,
            ),
            build_loan_schedule(
                principal=12000.0,
                periods=6,
                mode=LoanMode.GEOMETRIC_AMORTIZATION,
                periodic_rate=0.0,
                growth_rate=0.05,
            ),
            build_loan_schedule(
                principal=12000.0,
                mode=LoanMode.STEP_RATE,
                tiers=[RateTier(3, 0.0), RateTier(3, 0.0)],
            ),
        ]
        for sched in schedules:
            assert sched.total_interest == pytest.approx(0.0, abs=1e-9)
            assert sched.total_amortization == pytest.approx(12000.0, abs=1e-9)
            assert sched.rows[-1].opening_balance == pytest.approx(
                sched.rows[-1].amortization, abs=1e-9
            )
            assert sched.rows[-1].closing_balance == pytest.approx(0.0, abs=1e-9)

    def test_mode6_mixed_zero_and_positive_tier(self) -> None:
        sched = build_loan_schedule(
            principal=20000.0,
            mode=LoanMode.STEP_RATE,
            tiers=[RateTier(2, 0.0), RateTier(3, 0.08)],
            step_rate_row_by_step=True,
        )
        assert sched.total_amortization == pytest.approx(20000.0, abs=1e-6)
        assert sched.rows[0].interest == pytest.approx(0.0, abs=1e-9)
        assert sched.rows[1].interest == pytest.approx(0.0, abs=1e-9)
        assert sched.rows[-1].closing_balance == pytest.approx(0.0, abs=1e-9)

    def test_universal_relation_across_constant_rate_modes(self) -> None:
        """Vérifie a_{p+1} - a_p = m_{p+1} - m_p * (1 + i) sur les modes à taux constant."""
        modes_kwargs = [
            {"mode": LoanMode.IN_FINE},
            {"mode": LoanMode.CONSTANT_ANNUITY},
            {"mode": LoanMode.CONSTANT_AMORTIZATION},
            {"mode": LoanMode.GEOMETRIC_ANNUITY, "growth_rate": 0.04},
            {"mode": LoanMode.GEOMETRIC_AMORTIZATION, "growth_rate": 0.07},
        ]
        i = 0.065
        for kw in modes_kwargs:
            sched = build_loan_schedule(principal=50000.0, periods=8, periodic_rate=i, **kw)
            assert math.isclose(sched.rows[-1].opening_balance, sched.rows[-1].amortization, abs_tol=1e-9)
            assert math.isclose(sched.total_amortization, 50000.0, abs_tol=1e-6)
            for idx in range(len(sched.rows) - 1):
                r_curr = sched.rows[idx]
                r_next = sched.rows[idx + 1]
                lhs = r_next.annuity - r_curr.annuity
                rhs = r_next.amortization - r_curr.amortization * (1.0 + i)
                assert lhs == pytest.approx(rhs, abs=1e-6)


# ===========================================================================
# 5. Validateurs & Formatage
# ===========================================================================


class TestValidatorsAndFormatting:
    """Parsing tolérant (virgule/point/espaces), filtres de lignes et devises."""

    def test_parse_float_and_rate_variants(self) -> None:
        assert parse_float("12 345,678") == pytest.approx(12345.678)
        assert parse_float("1.234,50") == pytest.approx(1234.5)
        assert parse_float("1,234.50") == pytest.approx(1234.5)
        assert parse_rate_percent("8,5 %") == pytest.approx(0.085)
        assert parse_int("24", min_value=1) == 24

        with pytest.raises(ValueError):
            parse_float("", "Capital")
        with pytest.raises(ValueError):
            parse_int("12.5", "Durée")

    def test_parse_period_filter(self) -> None:
        assert parse_period_filter("1, 18, 19, 24", 24) == [1, 18, 19, 24]
        assert parse_period_filter("1-3, 10", 12) == [1, 2, 3, 10]
        assert parse_period_filter("", 5) == [1, 2, 3, 4, 5]
        with pytest.raises(ValueError):
            parse_period_filter("0, 5", 10)
        with pytest.raises(ValueError):
            parse_period_filter("5-2", 10)

    def test_format_currency_defaults(self) -> None:
        assert format_currency(3176.424, Currency.DT) == "3 176.424 DT"
        assert format_currency(3176.424, Currency.EUR) == "3 176.42 EUR"
        assert format_currency(3176.424, Currency.USD) == "3 176.42 USD"
        assert format_currency(-0.0001, Currency.DT) == "0.000 DT"
