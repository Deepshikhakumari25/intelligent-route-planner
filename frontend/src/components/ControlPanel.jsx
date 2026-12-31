export default function ControlPanel({
  nodes, graphInfo, source, destination, setSource, setDestination,
  objective, setObjective, vehicle, setVehicle, k, setK, mode, setMode,
  turnPenalties, setTurnPenalties,
  onRoute, onAlternatives, onRecalculate, onCongestion, onRecoverAll,
  selectedEdge, onCloseEdge, onOpenEdge, onClearEdge,
  loading,
}) {
  const nodeOptions = nodes.map((n) => (
    <option key={n.node_id} value={n.node_id}>
      {n.node_id}{n.name ? ` — ${n.name}` : ''}
    </option>
  ))

  return (
    <div className="panel">
      <h2>Route Planner</h2>

      <label>Source</label>
      <select value={source} onChange={(e) => setSource(e.target.value)}>
        <option value="">Select…</option>
        {nodeOptions}
      </select>

      <label>Destination</label>
      <select value={destination} onChange={(e) => setDestination(e.target.value)}>
        <option value="">Select…</option>
        {nodeOptions}
      </select>

      <label>Objective</label>
      <select value={objective} onChange={(e) => setObjective(e.target.value)}>
        <option value="fastest">Fastest</option>
        <option value="shortest">Shortest</option>
        <option value="cheapest">Cheapest (tolls)</option>
        <option value="eco">Eco-friendly (proxy)</option>
        <option value="weighted">Weighted multi-criteria</option>
      </select>

      <label>Vehicle</label>
      <select value={vehicle} onChange={(e) => setVehicle(e.target.value)}>
        <option value="car">Car</option>
        <option value="truck">Truck</option>
        <option value="ev">Electric vehicle</option>
      </select>

      <label className="check">
        <input type="checkbox" checked={turnPenalties}
               onChange={(e) => setTurnPenalties(e.target.checked)} />
        Turn penalties
      </label>

      <div className="btn-row">
        <button onClick={onRoute} disabled={loading || !source || !destination}>
          {loading ? 'Routing…' : 'Calculate route'}
        </button>
        <button onClick={onAlternatives} disabled={loading || !source || !destination}
                className="secondary">
          Alternatives
        </button>
        <button onClick={onRecalculate} disabled={loading || !source || !destination}
                className="secondary">
          Recalculate
        </button>
      </div>

      <hr />
      <h3>Alternatives</h3>
      <label>Mode</label>
      <select value={mode} onChange={(e) => setMode(e.target.value)}>
        <option value="k_shortest">K-shortest paths</option>
        <option value="pareto">Pareto-optimal</option>
      </select>
      <label>Count (k)</label>
      <input type="number" min="1" max="20" value={k}
             onChange={(e) => setK(parseInt(e.target.value) || 3)} />

      <hr />
      <h3>Traffic simulation <span className="sim-tag">simulated</span></h3>
      <div className="btn-row">
        <button onClick={onCongestion} disabled={loading} className="secondary">
          Simulate congestion
        </button>
        <button onClick={onRecoverAll} disabled={loading} className="secondary">
          Recover all
        </button>
      </div>

      <hr />
      <h3>Road closure</h3>
      {selectedEdge ? (
        <div>
          <p className="edge-info">Selected: <code>{selectedEdge}</code></p>
          <div className="btn-row">
            <button onClick={() => onCloseEdge(selectedEdge)} className="danger">
              Close road
            </button>
            <button onClick={() => onOpenEdge(selectedEdge)} className="secondary">
              Reopen
            </button>
            <button onClick={onClearEdge} className="secondary">Clear</button>
          </div>
        </div>
      ) : (
        <p className="hint">Click a road on the map to select it.</p>
      )}

      {graphInfo && (
        <>
          <hr />
          <h3>Network</h3>
          <ul className="stats-list">
            <li>Nodes: {graphInfo.node_count}</li>
            <li>Edges: {graphInfo.edge_count}</li>
            <li>State version: {graphInfo.state_version}</li>
            <li>Closed roads: {graphInfo.closed_edges}</li>
            <li>Traffic overrides: {graphInfo.traffic_overrides}</li>
          </ul>
        </>
      )}
    </div>
  )
}
