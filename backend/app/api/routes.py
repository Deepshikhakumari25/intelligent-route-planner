"""FastAPI application factory and endpoints."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from ..graph.loader import load_graph
from ..graph.state import GraphState
from ..routing.service import RoutingError, RoutingService
from ..traffic.service import TrafficService
from ..models import schemas

logger = logging.getLogger("irp")

BASE_DIR = Path(__file__).resolve().parents[2]  # backend/
DATA_DIR = BASE_DIR.parent / "data" / "synthetic_city"


def _configure_logging():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


def create_app(nodes_csv: str | Path | None = None,
               edges_csv: str | Path | None = None,
               graph=None, state: GraphState | None = None) -> FastAPI:
    _configure_logging()

    if graph is None:
        nodes_csv = nodes_csv or DATA_DIR / "nodes.csv"
        edges_csv = edges_csv or DATA_DIR / "edges.csv"
        graph = load_graph(nodes_csv, edges_csv)
    state = state or GraphState()
    routing = RoutingService(graph, state)
    traffic = TrafficService(graph, state)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        logger.info("IRP backend started: %d nodes, %d edges",
                    len(graph.nodes), len(graph.edges))
        yield

    app = FastAPI(title="Intelligent Route Planner API", version="1.0.0",
                  lifespan=lifespan)
    app.state.graph = graph
    app.state.state = state
    app.state.routing = routing
    app.state.traffic = traffic

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(RoutingError)
    async def routing_error_handler(request: Request, exc: RoutingError):
        return JSONResponse(status_code=exc.status_code,
                            content={"detail": exc.message})

    @app.exception_handler(KeyError)
    async def key_error_handler(request: Request, exc: KeyError):
        return JSONResponse(status_code=404,
                            content={"detail": str(exc.args[0])})

    @app.exception_handler(ValueError)
    async def value_error_handler(request: Request, exc: ValueError):
        return JSONResponse(status_code=422,
                            content={"detail": str(exc)})

    @app.exception_handler(Exception)
    async def unhandled_handler(request: Request, exc: Exception):
        logger.exception("Unhandled error on %s %s", request.method, request.url)
        return JSONResponse(status_code=500,
                            content={"detail": "Internal server error"})

    # ---------------- endpoints ----------------

    @app.get("/health")
    def health():
        return {"status": "ok", "state_version": state.version}

    @app.post("/route", response_model=schemas.RouteResponse)
    def route(req: schemas.RouteRequest):
        try:
            return routing.find_route(
                req.source, req.destination, objective=req.objective,
                weights=req.weights.model_dump() if req.weights else None,
                vehicle_type=req.vehicle, turn_penalties=req.turn_penalties)
        except RoutingError as e:
            raise HTTPException(e.status_code, e.message)

    @app.post("/alternatives", response_model=schemas.AlternativesResponse)
    def alternatives(req: schemas.AlternativesRequest):
        try:
            return routing.find_alternatives(
                req.source, req.destination, k=req.k, mode=req.mode,
                objective=req.objective,
                weights=req.weights.model_dump() if req.weights else None,
                vehicle_type=req.vehicle, turn_penalties=req.turn_penalties)
        except RoutingError as e:
            raise HTTPException(e.status_code, e.message)

    @app.post("/traffic/update", response_model=schemas.TrafficResponse)
    def traffic_update(req: schemas.TrafficUpdateRequest):
        try:
            snap = traffic.set_factor(req.edge_id, req.factor)
        except KeyError as e:
            raise HTTPException(404, str(e.args[0]))
        except ValueError as e:
            raise HTTPException(422, str(e))
        return {"message": f"Traffic factor for {req.edge_id} set to {req.factor}",
                "state_version": snap.version}

    @app.post("/traffic/batch", response_model=schemas.TrafficResponse)
    def traffic_batch(req: schemas.TrafficBatchRequest):
        try:
            snap = traffic.batch_update(req.updates)
        except KeyError as e:
            raise HTTPException(404, str(e.args[0]))
        except ValueError as e:
            raise HTTPException(422, str(e))
        return {"message": f"Updated {len(req.updates)} edges",
                "state_version": snap.version,
                "updated_edges": list(req.updates.keys())}

    @app.post("/traffic/congestion", response_model=schemas.TrafficResponse)
    def congestion(req: schemas.CongestionRequest):
        try:
            res = traffic.simulate_congestion(req.edge_ids, req.factor,
                                              req.fraction, req.seed)
        except KeyError as e:
            raise HTTPException(404, str(e.args[0]))
        return {"message": f"Congestion simulated on {len(res['updated_edges'])} edges",
                "state_version": res["state_version"],
                "updated_edges": res["updated_edges"],
                "factor": res["factor"]}

    @app.post("/traffic/recover", response_model=schemas.TrafficResponse)
    def recover(req: Optional[schemas.RecoverRequest] = Body(None)):
        edge_id = req.edge_id if req else None
        try:
            snap = traffic.recover(edge_id)
        except KeyError as e:
            raise HTTPException(404, str(e.args[0]))
        return {"message": "Traffic recovered" if edge_id is None
                else f"Traffic recovered for {edge_id}",
                "state_version": snap.version}

    @app.post("/roads/close", response_model=schemas.TrafficResponse)
    def close_road(req: schemas.EdgeIdRequest):
        if req.edge_id not in graph.edges:
            raise HTTPException(404, f"Unknown edge id: {req.edge_id!r}")
        snap = state.close_edge(req.edge_id)
        logger.info("Closed edge %s (v%d)", req.edge_id, snap.version)
        return {"message": f"Road {req.edge_id} closed",
                "state_version": snap.version}

    @app.post("/roads/open", response_model=schemas.TrafficResponse)
    def open_road(req: schemas.EdgeIdRequest):
        if req.edge_id not in graph.edges:
            raise HTTPException(404, f"Unknown edge id: {req.edge_id!r}")
        snap = state.open_edge(req.edge_id)
        logger.info("Opened edge %s (v%d)", req.edge_id, snap.version)
        return {"message": f"Road {req.edge_id} reopened",
                "state_version": snap.version}

    @app.post("/route/recalculate", response_model=schemas.RouteResponse)
    def recalculate(req: schemas.RouteRequest):
        try:
            payload = routing.recalculate(
                req.source, req.destination, objective=req.objective,
                weights=req.weights.model_dump() if req.weights else None,
                vehicle_type=req.vehicle, turn_penalties=req.turn_penalties)
        except RoutingError as e:
            raise HTTPException(e.status_code, e.message)
        return payload

    @app.get("/graph/info", response_model=schemas.GraphInfoResponse)
    def graph_info():
        snap = state.snapshot()
        stats = graph.stats()
        return {
            **stats,
            "state_version": snap.version,
            "closed_edges": len(snap.closed_edges),
            "traffic_overrides": len(snap.traffic_overrides),
            "data_source": "synthetic",
        }

    @app.get("/graph/edges")
    def graph_edges():
        """Full edge list for map rendering."""
        snap = state.snapshot()
        edges = []
        for e in graph.edges.values():
            geom = [[round(lon, 6), round(lat, 6)]
                    for lat, lon in graph.edge_full_geometry(e)]
            edges.append({
                "edge_id": e.edge_id, "src": e.src, "dst": e.dst,
                "road_class": e.road_class, "one_way": e.one_way,
                "distance_m": e.distance_m, "speed_kmh": e.speed_kmh,
                "toll_cost": e.toll_cost,
                "traffic_factor": round(snap.traffic_factor(e), 3),
                "closed": not snap.is_open(e.edge_id),
                "geometry": geom,
            })
        nodes = [{"node_id": n.node_id, "lat": n.lat, "lon": n.lon,
                  "name": n.name} for n in graph.nodes.values()]
        return {"nodes": nodes, "edges": edges,
                "state_version": snap.version}

    return app


app = create_app()
