"""The literal form of a published number: how its digits are written on the wire.

Two devices may hold the same quantity and publish it differently, one rounding to a
fixed number of places and one writing what the value needs. A profile declares which,
per property, so that the published text is a property of the declaration rather than
of whatever float the consumer happened to compute.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

LiteralKind = Literal["integer", "fixed", "shortest"]

_DECIMAL_PLACES = re.compile(r"^([0-9]+)dp$")


@dataclass(frozen=True, slots=True)
class LiteralForm:
    """How a property's numbers are written.

    ``integer``: rounded to a whole number. ``fixed``: rounded to ``places``
    digits after the point, trailing zeros kept. ``shortest``: not rounded, and
    written with only the digits the value needs, so an integral value has no
    point at all.

    ``shortest`` is the form to declare where no rounding rule for a property is
    known, since rounding a value the publisher may not round would invent precision
    the declaration cannot justify."""

    kind: LiteralKind
    places: int = 0
    """Digits after the point; only a ``fixed`` form has any."""

    def __post_init__(self) -> None:
        if self.places < 0 or (self.kind != "fixed" and self.places):
            raise ValueError(f"a {self.kind} literal form takes no {self.places} places")


def format_literal(value: float, form: LiteralForm) -> str:
    """Write `value` in `form`: rounded half away from zero, and never as negative zero.

    A reading that rounds to zero from below is written as zero: `-0.0` and an exponent
    are both forms a consumer should never have to parse.
    """
    exact = Decimal(repr(value))
    if form.kind == "shortest":
        rounded = exact.quantize(Decimal(1)) if exact == exact.to_integral_value() else exact
    else:
        quantum = Decimal(1).scaleb(-form.places)
        rounded = exact.quantize(quantum, rounding=ROUND_HALF_UP)
    if rounded.is_zero():
        rounded = abs(rounded)
    return f"{rounded:f}"


def parse_literal_form(raw: object) -> LiteralForm | None:
    """A profile's ``literal`` entry: ``"integer"``, ``"shortest"``, or ``"<n>dp"``
    for n fixed decimal places. ``None`` for anything else, which the caller reports."""
    if raw == "integer":
        return LiteralForm("integer")
    if raw == "shortest":
        return LiteralForm("shortest")
    match = _DECIMAL_PLACES.match(raw) if isinstance(raw, str) else None
    return LiteralForm("fixed", int(match.group(1))) if match else None
