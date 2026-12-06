"""Validation, parsing tolérant (virgule/point/espaces) et formatage monétaire."""

from __future__ import annotations

import math
from typing import List, Optional, Sequence, Union

from core.models import Currency

NumberInput = Union[str, int, float]


def parse_float(
    raw: NumberInput,
    field_name: str = "Valeur",
    *,
    min_value: Optional[float] = None,
    max_value: Optional[float] = None,
    strict_min: bool = False,
    strict_max: bool = False,
) -> float:
    """Convertit une saisie utilisateur (virgule, point, espaces) en float validé."""
    if isinstance(raw, bool):
        raise ValueError(f"{field_name} doit être un nombre valide.")

    if isinstance(raw, (int, float)):
        value = float(raw)
    elif isinstance(raw, str):
        cleaned = (
            raw.strip()
            .replace("\u00a0", "")
            .replace("\u202f", "")
            .replace(" ", "")
            .replace("%", "")
        )
        if not cleaned:
            raise ValueError(f"{field_name} est obligatoire.")
        # Gère la virgule décimale française
        if "," in cleaned and "." in cleaned:
            # Si la virgule apparaît après le point (ex. 1.234,56), le point est séparateur de milliers
            if cleaned.rfind(",") > cleaned.rfind("."):
                cleaned = cleaned.replace(".", "").replace(",", ".")
            else:
                cleaned = cleaned.replace(",", "")
        else:
            cleaned = cleaned.replace(",", ".")

        try:
            value = float(cleaned)
        except ValueError as exc:
            raise ValueError(
                f"{field_name} (« {raw} ») n'est pas un nombre valide."
            ) from exc
    else:
        raise ValueError(f"{field_name} doit être un nombre valide.")

    if not math.isfinite(value):
        raise ValueError(f"{field_name} doit être un nombre fini.")

    if min_value is not None:
        if strict_min and value <= min_value:
            raise ValueError(f"{field_name} doit être strictement supérieur à {min_value}.")
        if not strict_min and value < min_value:
            raise ValueError(f"{field_name} doit être supérieur ou égal à {min_value}.")

    if max_value is not None:
        if strict_max and value >= max_value:
            raise ValueError(f"{field_name} doit être strictement inférieur à {max_value}.")
        if not strict_max and value > max_value:
            raise ValueError(f"{field_name} doit être inférieur ou égal à {max_value}.")

    return value


def parse_int(
    raw: NumberInput,
    field_name: str = "Entier",
    *,
    min_value: Optional[int] = None,
    max_value: Optional[int] = None,
) -> int:
    """Convertit une saisie en entier validé."""
    value = parse_float(raw, field_name)
    if not value.is_integer():
        raise ValueError(f"{field_name} doit être un nombre entier.")
    int_val = int(round(value))
    if min_value is not None and int_val < min_value:
        raise ValueError(f"{field_name} doit être supérieur ou égal à {min_value}.")
    if max_value is not None and int_val > max_value:
        raise ValueError(f"{field_name} doit être inférieur ou égal à {max_value}.")
    return int_val


def parse_rate_percent(
    raw: NumberInput,
    field_name: str = "Taux (%)",
    *,
    allow_negative: bool = False,
    min_percent: Optional[float] = None,
    max_percent: float = 1000.0,
) -> float:
    """Convertit un taux saisi en pourcentage (ex. '8,5' -> 0.085)."""
    lower = min_percent if min_percent is not None else (-99.9999 if allow_negative else 0.0)
    pct = parse_float(raw, field_name, min_value=lower, max_value=max_percent)
    return pct / 100.0


def parse_period_filter(raw: str, max_period: int) -> List[int]:
    """Parse un filtre de lignes (ex. '1, 18, 19, 24' ou '1-3, 18-19, 24').

    Retourne une liste triée d'indices de périodes uniques dans [1, max_period].
    Une chaîne vide retourne toutes les périodes 1..max_period.
    """
    if max_period < 1:
        raise ValueError("Le nombre de périodes doit être au moins 1.")

    text = raw.strip()
    if not text:
        return list(range(1, max_period + 1))

    selected: set[int] = set()
    tokens = [tok.strip() for tok in text.replace(";", ",").split(",") if tok.strip()]
    if not tokens:
        return list(range(1, max_period + 1))

    for token in tokens:
        if "-" in token:
            parts = [p.strip() for p in token.split("-")]
            if len(parts) != 2 or not parts[0] or not parts[1]:
                raise ValueError(f"Plage de périodes invalide : « {token} ».")
            start = parse_int(parts[0], "Début de plage", min_value=1, max_value=max_period)
            end = parse_int(parts[1], "Fin de plage", min_value=1, max_value=max_period)
            if start > end:
                raise ValueError(f"Plage inversée : « {token} » (début > fin).")
            selected.update(range(start, end + 1))
        else:
            period = parse_int(token, "Numéro de période", min_value=1, max_value=max_period)
            selected.add(period)

    return sorted(selected)


def format_currency(
    amount: float,
    currency: Union[Currency, str] = Currency.DT,
    decimals: Optional[int] = None,
    *,
    thousands_sep: str = " ",
    include_symbol: bool = True,
) -> str:
    """Formate un montant selon la devise (DT: 3 décimales, EUR/USD: 2 décimales par défaut)."""
    curr = currency if isinstance(currency, Currency) else Currency(currency)
    dec = curr.default_decimals if decimals is None else decimals

    # Évite l'affichage '-0.000'
    if abs(amount) < 0.5 * (10.0 ** (-dec)):
        amount = 0.0

    formatted = f"{amount:,.{dec}f}"
    if thousands_sep != ",":
        formatted = formatted.replace(",", thousands_sep)
    if include_symbol:
        return f"{formatted} {curr.value}"
    return formatted


def format_rate(rate_decimal: float, decimals: int = 4) -> str:
    """Formate un taux décimal en pourcentage lisible (ex. 0.08502 -> '8.5020 %')."""
    return f"{rate_decimal * 100.0:.{decimals}f} %"


def validate_non_empty(items: Sequence[object], field_name: str) -> None:
    """Vérifie qu'une séquence n'est pas vide."""
    if not items:
        raise ValueError(f"{field_name} ne peut pas être vide.")
