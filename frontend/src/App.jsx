import { useCallback, useEffect, useState } from 'react'
import MapView from './components/MapView.jsx'
import ControlPanel from './components/ControlPanel.jsx'
import RouteStats from './components/RouteStats.jsx'
import { api } from './services/api.js'

export default function App() {
  const [graph, setGraph] = useState(null)
  const [graphInfo, setGraphInfo] = useState(null)
  const [nodes, setNodes] = useState([])
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(false)

  const [source, setSource] = useState('')
  const [destination, setDestination] = useState('')
  const [objective, setObjective] = useState('fastest')
  const [vehicle, setVehicle] = useState('car')
  const [turnPenalties, setTurnPenalties] = useState(true)
  const [k, setK] = useState(3)
  const [mode, setMode] = useState('k_shortest')

  const [route, setRoute] = useState(null)
  const [alternatives, setAlternatives] = useState(null)
  const [selectedEdge, setSelectedEdge] = useState(null)

  const refreshGraph = useCallback(async () => {
    try {
      const [edges, info] = await Promise.all([api.graphEdges(), api.graphInfo()])
      setGraph(edges)
      setGraphInfo(info)
      setNodes(edges.nodes)
      if (!source && edges.nodes.length > 2) {
        setSource(edges.nodes[0].node_id)
        setDestination(edges.nodes[edges.nodes.length - 1].node_id)
      }
      setError(null)
    } catch (e) {
      setError('Backend unreachable: ' + e.message)
    }
  }, [source])

  useEffect(() => {
    refreshGraph()
  }, []) // eslint-disable-line

  const routePayload = () => ({
    source, destination, objective, vehicle, turn_penalties: turnPenalties,
  })

  const onRoute = async () => {
    setLoading(true); setError(null)
    try {
      const r = await api.route(routePayload())
      setRoute(r); setAlternatives(null)
    } catch (e) { setError(e.message) }
    finally { setLoading(false); refreshGraph() }
  }

  const onAlternatives = async () => {
    setLoading(true); setError(null)
    try {
      const r = await api.alternatives({
        ...routePayload(), k, mode,
        objective: mode === 'pareto' ? 'fastest' : objective,
      })
      setAlternatives(r)
      if (r.routes?.length) setRoute(r.routes[0])
    } catch (e) { setError(e.message) }
    finally { setLoading(false); refreshGraph() }
  }

  const onRecalculate = async () => {
    setLoading(true); setError(null)
    try {
      const r = await api.recalculate(routePayload())
      setRoute(r)
    } catch (e) { setError(e.message) }
    finally { setLoading(false); refreshGraph() }
  }

  const onCongestion = async () => {
    setLoading(true); setError(null)
    try {
      await api.congestion({ fraction: 0.35, factor: 2.0, seed: Date.now() % 100000 })
      setRoute(null)
    } catch (e) { setError(e.message) }
    finally { setLoading(false); refreshGraph() }
  }

  const onRecoverAll = async () => {
    setLoading(true); setError(null)
    try { await api.trafficRecover(); setRoute(null) }
    catch (e) { setError(e.message) }
    finally { setLoading(false); refreshGraph() }
  }

  const onCloseEdge = async (eid) => {
    try { await api.closeRoad(eid); refreshGraph() }
    catch (e) { setError(e.message) }
  }
  const onOpenEdge = async (eid) => {
    try { await api.openRoad(eid); refreshGraph() }
    catch (e) { setError(e.message) }
  }

  return (
    <div className="layout">
      <header className="topbar">
        <h1>Intelligent Route Planner</h1>
        <span className="subtitle">Graph algorithms · synthetic city · simulated traffic</span>
      </header>
      {error && <div className="error-banner">{error}</div>}
      <div className="body">
        <aside className="sidebar">
          <ControlPanel
            nodes={nodes} graphInfo={graphInfo}
            source={source} destination={destination}
            setSource={setSource} setDestination={setDestination}
            objective={objective} setObjective={setObjective}
            vehicle={vehicle} setVehicle={setVehicle}
            k={k} setK={setK} mode={mode} setMode={setMode}
            turnPenalties={turnPenalties} setTurnPenalties={setTurnPenalties}
            onRoute={onRoute} onAlternatives={onAlternatives}
            onRecalculate={onRecalculate}
            onCongestion={onCongestion} onRecoverAll={onRecoverAll}
            selectedEdge={selectedEdge}
            onCloseEdge={onCloseEdge} onOpenEdge={onOpenEdge}
            onClearEdge={() => setSelectedEdge(null)}
            loading={loading}
          />
          <RouteStats route={route} alternatives={alternatives} />
        </aside>
        <main className="map-area">
          {graph ? (
            <MapView graph={graph} route={route} alternatives={alternatives}
                     onEdgeClick={setSelectedEdge} />
          ) : (
            <div className="loading-map">{error ? 'Map unavailable' : 'Loading map…'}</div>
          )}
        </main>
      </div>
    </div>
  )
}
