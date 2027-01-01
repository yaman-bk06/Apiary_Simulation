"""Explicit scenario assumptions. Staging moves the start earlier, not the deadline."""
from dataclasses import replace
from transport_engine import TransportConfig

SCENARIOS = {
    "Current plan": "3 trucks, 6 workers. All batches released at the normal start.",
    "Extra workers": "3 trucks, 8 workers. Trucks may still limit throughput.",
    "Extra vehicle": "4 trucks, 6 workers. Two workers are required for each truck.",
    "Staged transport": "The initial batches depart earlier; the calendar deadline is unchanged.",
    "Weather delay": "Rain slows driving/return and handling (assumed multipliers).",
    "Extra vehicle + workers": "4 trucks, 8 workers. Both resource constraints are relaxed.",
}


def scenario_config(name,base=None,lead_min=180,early_batches=5,weather_factor=1.35,handling_factor=1.10):
    c=base or TransportConfig()
    # Reinitialize scenario-specific settings; preserve common economic and duration inputs.
    c=replace(c,trucks=3,workers=6,lead_min=0,early_batches=0,
              travel_factor=1.0,handling_factor=1.0,weather="clear")
    if name=="Current plan":return c
    if name=="Extra workers":return replace(c,workers=8)
    if name=="Extra vehicle":return replace(c,trucks=4)
    if name=="Staged transport":return replace(c,lead_min=lead_min,early_batches=early_batches)
    if name=="Weather delay":return replace(c,travel_factor=weather_factor,handling_factor=handling_factor,weather="rain")
    if name=="Extra vehicle + workers":return replace(c,trucks=4,workers=8)
    raise ValueError("Unknown scenario: "+name)
