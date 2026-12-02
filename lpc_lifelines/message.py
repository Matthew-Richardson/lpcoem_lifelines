"""Privacy-conscious GroupMe message construction."""

from __future__ import annotations

from .decision import Decision, Tier
from .lpea import LpeaSnapshot
from .nws import TemperatureWindow
from .timeutil import local_label


def build_message(
    decision: Decision,
    snapshot: LpeaSnapshot,
    tier: Tier,
    temperatures: TemperatureWindow | None,
) -> str:
    count = snapshot.lpc_meters_out
    if decision.event == "recovery":
        previous = int(decision.state.get("restored_from_count") or 0)
        return (
            "LPC LIFELINES | POWER UPDATE\n"
            f"LPEA outages fell from {previous} to {count} meters and remained below the "
            f"notification threshold. Source updated {local_label(snapshot.updated)}."
        )

    temp_text = "NWS temperature guidance unavailable; cold-tier thresholds used"
    if temperatures:
        temp_text = (
            f"NWS next 6 hr: {temperatures.minimum_f:.0f}-{temperatures.maximum_f:.0f}F "
            f"({tier.name} tier)"
        )
    areas = len(snapshot.lpc_outages)
    crews = sum(1 for outage in snapshot.lpc_outages if outage.crew_assigned)
    estimates = [outage.restoration_estimate for outage in snapshot.lpc_outages if outage.restoration_estimate]
    etr_text = (
        f"Earliest posted restoration estimate {local_label(min(estimates))}."
        if estimates
        else "No restoration estimate posted."
    )
    label = "OUTAGE" if decision.event == "initial" else "OUTAGE UPDATE"
    return (
        f"LPC LIFELINES | POWER {label}\n"
        f"LPEA reports {count} meters out across {areas} La Plata County outage "
        f"area{'s' if areas != 1 else ''}. {temp_text}. Crew assigned to {crews}. "
        f"{etr_text} Source updated {local_label(snapshot.updated)}."
    )
