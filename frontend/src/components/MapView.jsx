import { useEffect, useRef } from 'react'
import L from 'leaflet'

const CLASS_COLORS = {
  motorway: '#8e24aa',
  primary: '#1565c0',
  secondary: '#2e7d32',
  tertiary: '#f9a825',
  residential: '#757575',
}

/**
 * Leaflet map: renders the road network, the selected route, and
 * alternative routes. GeoJSON coords are [lon, lat]; Leaflet wants [lat, lon].
 */
export default function MapView({ graph, route, alternatives, onEdgeClick }) {
  const mapRef = useRef(null)
  const mapObj = useRef(null)
  const layersRef = useRef({ network: null, route: null, alts: null, markers: null })

  // init map once
  useEffect(() => {
    if (mapObj.current) return
    const map = L.map(mapRef.current).setView([34.05, -118.24], 13)
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
      maxZoom: 19,
    }).addTo(map)
    mapObj.current = map
    window.__irpMap = map // exposed for E2E/screenshot tooling
    return () => {
      map.remove()
      mapObj.current = null
    }
  }, [])

  // draw network
  useEffect(() => {
    const map = mapObj.current
    if (!map || !graph) return
    if (layersRef.current.network) map.removeLayer(layersRef.current.network)
    const group = L.layerGroup()
    for (const e of graph.edges) {
      const latlngs = e.geometry.map(([lon, lat]) => [lat, lon])
      const color = e.closed ? '#b71c1c' : CLASS_COLORS[e.road_class] || '#757575'
      const weight = e.road_class === 'motorway' ? 4 : e.road_class === 'primary' ? 3 : 2
      const line = L.polyline(latlngs, {
        color, weight, opacity: e.closed ? 0.9 : 0.55,
        dashArray: e.one_way ? '6 4' : null,
      })
      line.bindTooltip(
        `${e.edge_id} · ${e.road_class} · ${Math.round(e.distance_m)}m · ` +
        `${e.speed_kmh}km/h${e.toll_cost ? ' · toll ' + e.toll_cost : ''}` +
        `${e.closed ? ' · CLOSED' : ''}` +
        ` · traffic x${e.traffic_factor}`,
      )
      line.on('click', () => onEdgeClick?.(e.edge_id))
      group.addLayer(line)
    }
    // nodes
    for (const n of graph.nodes) {
      L.circleMarker([n.lat, n.lon], {
        radius: 4, color: '#263238', weight: 1, fillColor: '#eceff1', fillOpacity: 0.9,
      }).bindTooltip(`${n.node_id}${n.name ? ' · ' + n.name : ''}`).addTo(group)
    }
    group.addTo(map)
    layersRef.current.network = group
    // fit to network once
    const all = graph.edges.flatMap((e) => e.geometry.map(([lon, lat]) => [lat, lon]))
    if (all.length) map.fitBounds(L.latLngBounds(all), { padding: [30, 30] })
  }, [graph])

  // draw route + alternatives
  useEffect(() => {
    const map = mapObj.current
    if (!map) return
    for (const key of ['route', 'alts', 'markers']) {
      if (layersRef.current[key]) map.removeLayer(layersRef.current[key])
      layersRef.current[key] = null
    }
    const bounds = []
    if (route?.geometry?.length) {
      const latlngs = route.geometry.map(([lon, lat]) => [lat, lon])
      const line = L.polyline(latlngs, { color: '#d50000', weight: 6, opacity: 0.9 })
      line.bindTooltip(`Primary · ${route.algorithm} · ${route.objective}`)
      line.addTo(map)
      layersRef.current.route = line
      bounds.push(...latlngs)
      // endpoint markers
      const mk = L.layerGroup()
      const s = latlngs[0], t = latlngs[latlngs.length - 1]
      L.circleMarker(s, { radius: 8, color: '#1b5e20', fillColor: '#66bb6a', fillOpacity: 1 })
        .bindTooltip(`Source ${route.node_ids?.[0]}`).addTo(mk)
      L.circleMarker(t, { radius: 8, color: '#b71c1c', fillColor: '#ef5350', fillOpacity: 1 })
        .bindTooltip(`Dest ${route.node_ids?.[route.node_ids.length - 1]}`).addTo(mk)
      mk.addTo(map)
      layersRef.current.markers = mk
    }
    if (alternatives?.routes?.length) {
      const group = L.layerGroup()
      alternatives.routes.forEach((r, i) => {
        if (route && r.edge_ids?.join() === route.edge_ids?.join()) return
        const latlngs = r.geometry.map(([lon, lat]) => [lat, lon])
        L.polyline(latlngs, {
          color: '#fb8c00', weight: 4, opacity: 0.65, dashArray: '8 6',
        }).bindTooltip(`Alt ${i + 1}`).addTo(group)
        bounds.push(...latlngs)
      })
      group.addTo(map)
      layersRef.current.alts = group
    }
    if (bounds.length) {
      map.flyToBounds(L.latLngBounds(bounds), { padding: [40, 40], duration: 0.6 })
    }
  }, [route, alternatives])

  return <div ref={mapRef} className="map" />
}
