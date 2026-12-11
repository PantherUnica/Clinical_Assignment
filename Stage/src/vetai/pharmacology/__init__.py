"""Doses that vets have reviewed, for one drug in one species (P2-T07.1, FR-010)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import psycopg

from vetai.contracts.claims import DoseStatement, DoseUnit, Route
from vetai.contracts.common import Species

__all__ = ["DoseLookup", "ServedDose", "lookup"]


@dataclass(frozen=True)
class ServedDose:
    dose: DoseStatement
    indication: str | None
    source_id: str
    page: int
    quote: str


@dataclass(frozen=True)
class DoseLookup:
    doses: tuple[ServedDose, ...]

    @property
    def status(self) -> Literal["found", "no_data"]:
        return "found" if self.doses else "no_data"


def lookup(conn: psycopg.Connection, drug: str, species: Species) -> DoseLookup:
    """Every reviewed dose of exactly this drug in exactly this species. Nothing close is offered instead."""
    species = Species(species)  # a missing or unknown species is an error, not "no data"
    rows = conn.execute(
        "SELECT drug, amount_min, amount_max, unit, route, frequency, duration, indication, source_id, page,"
        " quote FROM served_dose WHERE drug = %s AND species = %s ORDER BY dose_id",
        (drug.strip().lower(), species.value),
    ).fetchall()
    return DoseLookup(
        tuple(
            ServedDose(
                DoseStatement(
                    drug=name,
                    species=species,
                    amount_min=low,
                    amount_max=high,
                    unit=DoseUnit(unit),
                    route=Route(route),
                    frequency=frequency,
                    duration=duration,
                ),
                indication,
                source_id,
                page,
                quote,
            )
            for name, low, high, unit, route, frequency, duration, indication, source_id, page, quote in rows
        )
    )
