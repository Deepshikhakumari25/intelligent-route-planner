"""Vehicle-type constraint enforcement.

Only restrictions present in the data are enforced; nothing is invented.
An edge with allowed_vehicles=None permits every vehicle. An edge with
max_weight_t set rejects vehicles whose configured weight exceeds it.
"""

from __future__ import annotations

from dataclasses import dataclass

KNOWN_VEHICLES = ("car", "truck", "ev")

# Configured physical attributes per vehicle type. Only used where edge
# metadata defines a restriction (e.g. max_weight_t).
VEHICLE_SPECS: dict[str, dict[str, float]] = {
    "car": {"weight_t": 1.8},
    "truck": {"weight_t": 18.0},
    "ev": {"weight_t": 2.2},
}


@dataclass(frozen=True)
class VehicleContext:
    vehicle_type: str = "car"
    weight_t: float | None = None  # override; defaults from VEHICLE_SPECS

    def resolved_weight(self) -> float:
        if self.weight_t is not None:
            return self.weight_t
        return VEHICLE_SPECS.get(self.vehicle_type, {}).get("weight_t", 0.0)


def validate_vehicle(vehicle_type: str) -> None:
    if vehicle_type not in KNOWN_VEHICLES:
        raise ValueError(
            f"Unknown vehicle type {vehicle_type!r}; expected one of {KNOWN_VEHICLES}"
        )


def edge_allows(edge, vehicle: VehicleContext) -> bool:
    """Return True if the vehicle may traverse the edge per its metadata."""
    if edge.allowed_vehicles is not None and vehicle.vehicle_type not in edge.allowed_vehicles:
        return False
    if edge.max_weight_t is not None and vehicle.resolved_weight() > edge.max_weight_t:
        return False
    return True
