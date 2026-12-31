function fmtTime(s) {
  if (s == null) return '—'
  const m = Math.floor(s / 60)
  const sec = Math.round(s % 60)
  return m > 0 ? `${m}m ${sec}s` : `${sec}s`
}

function fmtDist(m) {
  return m == null ? '—' : `${(m / 1000).toFixed(2)} km`
}

export default function RouteStats({ route, alternatives }) {
  if (!route && !(alternatives?.routes?.length)) {
    return <div className="stats-empty">No route calculated yet.</div>
  }
  const m = route?.metrics
  return (
    <div className="stats">
      {route && (
        <div className="stats-card primary">
          <h3>Selected route</h3>
          <table>
            <tbody>
              <tr><td>Algorithm</td><td>{route.algorithm}</td></tr>
              <tr><td>Objective</td><td>{route.objective}</td></tr>
              <tr><td>Distance</td><td>{fmtDist(m.distance_m)}</td></tr>
              <tr><td>Travel time</td><td>{fmtTime(m.travel_time_s)}</td></tr>
              <tr><td>Toll cost</td><td>{m.toll_cost?.toFixed(2) ?? '—'}</td></tr>
              <tr><td>Eco proxy</td><td>{m.eco_proxy?.toFixed(0) ?? '—'}</td></tr>
              <tr><td>Edges</td><td>{m.edge_count}</td></tr>
              <tr><td>State v.</td><td>{route.state_version}</td></tr>
            </tbody>
          </table>
        </div>
      )}
      {alternatives?.routes?.length > 0 && (
        <div className="stats-card">
          <h3>
            Alternatives ({alternatives.routes.length})
            {alternatives.exact === false && (
              <span className="warn"> approximate</span>
            )}
          </h3>
          <table>
            <thead>
              <tr><th>#</th><th>Distance</th><th>Time</th><th>Toll</th><th>Eco</th></tr>
            </thead>
            <tbody>
              {alternatives.routes.map((r, i) => (
                <tr key={i}>
                  <td>{i + 1}</td>
                  <td>{fmtDist(r.metrics.distance_m)}</td>
                  <td>{fmtTime(r.metrics.travel_time_s)}</td>
                  <td>{r.metrics.toll_cost?.toFixed(2)}</td>
                  <td>{r.metrics.eco_proxy?.toFixed(0)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
