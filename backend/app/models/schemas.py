"""Pydantic request/response models for the API."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

ObjectiveName = Literal["fastest", "shortest", "cheapest", "eco",
                        "weighted", "pareto"]
VehicleName = Literal["car", "truck", "ev"]


class WeightsIn(BaseModel):
    time: float = Field(0.4, ge=0)
    distance: float = Field(0.1, ge=0)
    toll: float = Field(0.2, ge=0)
    eco: float = Field(0.3, ge=0)

    @field_validator("time", "distance", "toll", "eco")
    @classmethod
    def _finite(cls, v):
        import math
        if not math.isfinite(v):
            raise ValueError("weight must be finite")
        return v


class RouteRequest(BaseModel):
    source: str = Field(..., min_length=1, description="Source node id")
    destination: str = Field(..., min_length=1, description="Destination node id")
    objective: ObjectiveName = "fastest"
    weights: Optional[WeightsIn] = None
    vehicle: VehicleName = "car"
    turn_penalties: bool = True


class AlternativesRequest(BaseModel):
    source: str = Field(..., min_length=1)
    destination: str = Field(..., min_length=1)
    k: int = Field(3, ge=1, le=20)
    mode: Literal["k_shortest", "pareto"] = "k_shortest"
    objective: ObjectiveName = "fastest"
    weights: Optional[WeightsIn] = None
    vehicle: VehicleName = "car"
    turn_penalties: bool = True


class TrafficUpdateRequest(BaseModel):
    edge_id: str = Field(..., min_length=1)
    factor: float = Field(..., gt=0, description="Traffic multiplier")


class TrafficBatchRequest(BaseModel):
    updates: dict[str, float] = Field(..., min_length=1)


class CongestionRequest(BaseModel):
    edge_ids: Optional[list[str]] = None
    factor: float = Field(1.8, gt=0)
    fraction: float = Field(0.3, gt=0, le=1.0)
    seed: Optional[int] = None


class RecoverRequest(BaseModel):
    edge_id: Optional[str] = None


class EdgeIdRequest(BaseModel):
    edge_id: str = Field(..., min_length=1)


class RouteResponse(BaseModel):
    algorithm: str
    objective: str
    node_ids: list[str]
    edge_ids: list[str]
    metrics: dict
    # GeoJSON coordinates: [longitude, latitude]
    geometry: list[list[float]]
    state_version: int
    vehicle: str
    recalculated: Optional[bool] = None


class AlternativesResponse(BaseModel):
    mode: str
    state_version: int
    k: Optional[int] = None
    exact: Optional[bool] = None
    frontier_size: Optional[int] = None
    routes: list[RouteResponse]


class TrafficResponse(BaseModel):
    message: str
    state_version: int
    updated_edges: Optional[list[str]] = None
    factor: Optional[float] = None


class GraphInfoResponse(BaseModel):
    node_count: int
    edge_count: int
    directed: bool
    max_speed_kmh: float
    min_base_traffic: float
    state_version: int
    closed_edges: int
    traffic_overrides: int
    data_source: str
