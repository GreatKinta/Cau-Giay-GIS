import React, { useEffect, useRef, useState } from 'react'
import maplibregl from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'
import { Compass, Layers, LocateFixed, Minus, Plus } from 'lucide-react'
import type {
  AnalysisOverlayMode,
  BaseMapId,
  FacilityType,
  PointQueryResult,
  Weights,
} from '../types/gis'
import { BASEMAP_OPTIONS, getCaiColor } from '../utils/mapStyles'

export interface MapFlyCommand {
  lat: number
  lon: number
  zoom?: number
  pitch?: number
  seq: number
}

interface MapCanvasProps {
  center: { lat: number; lon: number }
  baseMapId: BaseMapId
  onChangeBaseMap: (id: BaseMapId) => void
  districtData: GeoJSON.FeatureCollection | null
  wardsData: GeoJSON.FeatureCollection | null
  poisData: GeoJSON.FeatureCollection | null
  gridData: GeoJSON.FeatureCollection | null
  buffersData: GeoJSON.FeatureCollection | null
  isochronesData: GeoJSON.FeatureCollection | null
  voronoiData: GeoJSON.FeatureCollection | null
  underservedData: GeoJSON.FeatureCollection | null
  overlayMode: AnalysisOverlayMode
  compareFacility: FacilityType
  overlayOpacity: number
  caiMaxFilter: number
  enableCai3D: boolean
  weights: Weights
  visiblePois: Record<FacilityType, boolean>
  showUnderserved: boolean
  selectedWard: string
  pointResult: PointQueryResult | null
  visibleRoutes: Record<FacilityType, boolean>
  onMapClick: (lat: number, lon: number) => void
  flyCommand: MapFlyCommand | null
  drawerOpen: boolean
}

const EMPTY_FC: GeoJSON.FeatureCollection = { type: 'FeatureCollection', features: [] }

function findFirstSymbolLayerId(map: maplibregl.Map): string | undefined {
  const layers = map.getStyle()?.layers ?? []
  for (const layer of layers) {
    if (layer.type === 'symbol') {
      return layer.id
    }
  }
  return undefined
}

function buildScoreExpression(overlayMode: AnalysisOverlayMode, weights: Weights): any {
  if (overlayMode === 'school') return ['get', 'score_school']
  if (overlayMode === 'hospital') return ['get', 'score_hospital']
  if (overlayMode === 'bus') return ['get', 'score_bus']
  return [
    '+',
    ['*', weights.school, ['get', 'score_school']],
    ['*', weights.hospital, ['get', 'score_hospital']],
    ['*', weights.bus, ['get', 'score_bus']],
  ]
}

export const MapCanvas: React.FC<MapCanvasProps> = React.memo((props) => {
  const containerRef = useRef<HTMLDivElement>(null)
  const mapRef = useRef<maplibregl.Map | null>(null)
  const pinMarkerRef = useRef<maplibregl.Marker | null>(null)
  const hoverPopupRef = useRef<maplibregl.Popup | null>(null)
  const propsRef = useRef(props)
  propsRef.current = props

  const [is3DPitch, setIs3DPitch] = useState(false)
  const [styleMenuOpen, setStyleMenuOpen] = useState(false)
  const [styleReadySeq, setStyleReadySeq] = useState(0)

  // Helper: attach all GIS sources and layers cleanly onto the active MapLibre style
  const attachGisLayers = (map: maplibregl.Map) => {
    const p = propsRef.current
    const beforeSymbolId = findFirstSymbolLayerId(map)

    const addOrUpdateSource = (id: string, data: GeoJSON.FeatureCollection | null) => {
      const payload = data ?? EMPTY_FC
      const existing = map.getSource(id) as maplibregl.GeoJSONSource | undefined
      if (existing) {
        existing.setData(payload)
      } else {
        map.addSource(id, { type: 'geojson', data: payload })
      }
    }

    addOrUpdateSource('gis-district', p.districtData)
    addOrUpdateSource('gis-wards', p.wardsData)
    addOrUpdateSource('gis-grid', p.gridData)
    addOrUpdateSource('gis-buffers', p.buffersData)
    addOrUpdateSource('gis-isochrones', p.isochronesData)
    addOrUpdateSource('gis-voronoi', p.voronoiData)
    addOrUpdateSource('gis-underserved', p.underservedData)
    addOrUpdateSource('gis-pois', p.poisData)
    addOrUpdateSource('gis-routes', p.pointResult?.routes_geojson ?? EMPTY_FC)

    // 1. Accessibility 100m Grid (2D fill below street labels so street names stay crystal clear)
    if (!map.getLayer('layer-cai-grid')) {
      map.addLayer(
        {
          id: 'layer-cai-grid',
          type: 'fill',
          source: 'gis-grid',
          paint: {
            'fill-color': '#22c55e',
            'fill-opacity': p.overlayOpacity,
          },
        },
        beforeSymbolId
      )
    }

    // 2. Optional 3D CAI Extrusion Grid
    if (!map.getLayer('layer-cai-grid-3d')) {
      map.addLayer(
        {
          id: 'layer-cai-grid-3d',
          type: 'fill-extrusion',
          source: 'gis-grid',
          layout: { visibility: 'none' },
          paint: {
            'fill-extrusion-color': '#22c55e',
            'fill-extrusion-height': 100,
            'fill-extrusion-base': 0,
            'fill-extrusion-opacity': 0.78,
          },
        },
        beforeSymbolId
      )
    }

    // 3. Voronoi / Thiessen polygons
    if (!map.getLayer('layer-voronoi-fill')) {
      map.addLayer(
        {
          id: 'layer-voronoi-fill',
          type: 'fill',
          source: 'gis-voronoi',
          layout: { visibility: 'none' },
          paint: {
            'fill-color': [
              'interpolate',
              ['linear'],
              ['get', 'area_km2'],
              0.02,
              '#fef9c3',
              0.25,
              '#fdba74',
              0.6,
              '#f97316',
              1.2,
              '#b91c1c',
            ],
            'fill-opacity': p.overlayOpacity,
          },
        },
        beforeSymbolId
      )
      map.addLayer(
        {
          id: 'layer-voronoi-line',
          type: 'line',
          source: 'gis-voronoi',
          layout: { visibility: 'none' },
          paint: {
            'line-color': '#334155',
            'line-width': 1.1,
            'line-opacity': 0.7,
          },
        },
        beforeSymbolId
      )
    }

    // 4. Buffer vs Network Isochrone comparison layers
    if (!map.getLayer('layer-buffer-fill')) {
      map.addLayer(
        {
          id: 'layer-buffer-fill',
          type: 'fill',
          source: 'gis-buffers',
          layout: { visibility: 'none' },
          paint: {
            'fill-color': '#f87171',
            'fill-opacity': 0.38,
          },
        },
        beforeSymbolId
      )
      map.addLayer(
        {
          id: 'layer-buffer-line',
          type: 'line',
          source: 'gis-buffers',
          layout: { visibility: 'none' },
          paint: {
            'line-color': '#dc2626',
            'line-width': 1.6,
            'line-dasharray': [3, 2],
          },
        },
        beforeSymbolId
      )
      map.addLayer(
        {
          id: 'layer-isochrone-fill',
          type: 'fill',
          source: 'gis-isochrones',
          layout: { visibility: 'none' },
          paint: {
            'fill-color': '#10b981',
            'fill-opacity': 0.52,
          },
        },
        beforeSymbolId
      )
      map.addLayer(
        {
          id: 'layer-isochrone-line',
          type: 'line',
          source: 'gis-isochrones',
          layout: { visibility: 'none' },
          paint: {
            'line-color': '#047857',
            'line-width': 1.8,
          },
        },
        beforeSymbolId
      )
    }

    // 5. Ward boundaries & active ward highlight
    if (!map.getLayer('layer-wards-line')) {
      map.addLayer(
        {
          id: 'layer-wards-line',
          type: 'line',
          source: 'gis-wards',
          paint: {
            'line-color': '#1e293b',
            'line-width': 1.6,
            'line-opacity': 0.8,
          },
        },
        beforeSymbolId
      )
      map.addLayer(
        {
          id: 'layer-wards-selected',
          type: 'line',
          source: 'gis-wards',
          filter: ['==', ['get', 'ward_name'], '__NONE__'],
          paint: {
            'line-color': '#1d4ed8',
            'line-width': 3.8,
          },
        },
        beforeSymbolId
      )
      map.addLayer({
        id: 'layer-district-outline',
        type: 'line',
        source: 'gis-district',
        paint: {
          'line-color': '#0f172a',
          'line-width': 2.5,
        },
      })
    }

    // 6. Underserved priority zones (dashed crimson outline)
    if (!map.getLayer('layer-underserved-fill')) {
      map.addLayer({
        id: 'layer-underserved-fill',
        type: 'fill',
        source: 'gis-underserved',
        paint: {
          'fill-color': '#991b1b',
          'fill-opacity': 0.22,
        },
      })
      map.addLayer({
        id: 'layer-underserved-line',
        type: 'line',
        source: 'gis-underserved',
        paint: {
          'line-color': '#991b1b',
          'line-width': 2.5,
          'line-dasharray': [4, 3],
        },
      })
      map.addLayer({
        id: 'layer-underserved-label',
        type: 'symbol',
        source: 'gis-underserved',
        layout: {
          'text-field': ['concat', '🚨 ', ['get', 'zone_id'], ' (', ['to-string', ['get', 'mean_cai']], ')'],
          'text-size': 11,
          'text-font': ['Noto Sans Bold'],
          'text-allow-overlap': true,
        },
        paint: {
          'text-color': '#7f1d1d',
          'text-halo-color': '#ffffff',
          'text-halo-width': 2,
        },
      })
    }

    // 7. Live 3-Route Polylines (Google Maps Directions casing style!)
    if (!map.getLayer('layer-routes-casing')) {
      map.addLayer({
        id: 'layer-routes-casing',
        type: 'line',
        source: 'gis-routes',
        layout: {
          'line-join': 'round',
          'line-cap': 'round',
        },
        paint: {
          'line-color': '#ffffff',
          'line-width': 8.5,
          'line-opacity': 0.95,
        },
      })
      map.addLayer({
        id: 'layer-routes-line',
        type: 'line',
        source: 'gis-routes',
        layout: {
          'line-join': 'round',
          'line-cap': 'round',
        },
        paint: {
          'line-color': ['get', 'color'],
          'line-width': 4.8,
          'line-opacity': 0.96,
        },
      })
    }

    // 8. POI Markers (Schools, Hospitals, Bus Stops) + Crisp labels when zoomed in
    if (!map.getLayer('layer-pois-circle')) {
      map.addLayer({
        id: 'layer-pois-circle',
        type: 'circle',
        source: 'gis-pois',
        paint: {
          'circle-radius': [
            'interpolate',
            ['linear'],
            ['zoom'],
            12,
            ['match', ['get', 'type_code'], 'hospital', 5.5, 'school', 4.2, 3.0],
            16,
            ['match', ['get', 'type_code'], 'hospital', 8.5, 'school', 7.0, 5.5],
          ],
          'circle-color': [
            'match',
            ['get', 'type_code'],
            'school',
            '#2563eb',
            'hospital',
            '#dc2626',
            'bus',
            '#059669',
            '#64748b',
          ],
          'circle-stroke-color': '#ffffff',
          'circle-stroke-width': 1.8,
          'circle-opacity': ['case', ['get', 'in_cau_giay'], 0.95, 0.35],
        },
      })

      map.addLayer({
        id: 'layer-pois-label',
        type: 'symbol',
        source: 'gis-pois',
        minzoom: 15.5,
        layout: {
          'text-field': ['get', 'name'],
          'text-size': 11,
          'text-font': ['Noto Sans Regular'],
          'text-offset': [0, 1.15],
          'text-anchor': 'top',
          'text-max-width': 10,
        },
        paint: {
          'text-color': [
            'match',
            ['get', 'type_code'],
            'school',
            '#1d4ed8',
            'hospital',
            '#b91c1c',
            'bus',
            '#047857',
            '#334155',
          ],
          'text-halo-color': '#ffffff',
          'text-halo-width': 1.8,
        },
      })
    }

    // 9. Ward Name Labels
    if (!map.getLayer('layer-ward-labels')) {
      map.addLayer({
        id: 'layer-ward-labels',
        type: 'symbol',
        source: 'gis-wards',
        layout: {
          'text-field': ['get', 'ward_name'],
          'text-size': ['interpolate', ['linear'], ['zoom'], 12, 11, 15, 14],
          'text-font': ['Noto Sans Bold'],
          'text-transform': 'uppercase',
          'text-letter-spacing': 0.06,
        },
        paint: {
          'text-color': '#0f172a',
          'text-halo-color': 'rgba(255,255,255,0.92)',
          'text-halo-width': 2.2,
          'text-opacity': 0.85,
        },
      })
    }

    setStyleReadySeq((s) => s + 1)
  }

  // Initialize MapLibre GL JS instance once
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return

    const initialStyle = BASEMAP_OPTIONS.find((b) => b.id === props.baseMapId)?.style ?? BASEMAP_OPTIONS[0].style

    const map = new maplibregl.Map({
      container: containerRef.current,
      style: initialStyle,
      center: [props.center.lon, props.center.lat],
      zoom: 13.4,
      minZoom: 11.5,
      maxZoom: 18.5,
      maxBounds: [
        [105.68, 20.92],
        [105.92, 21.14],
      ],
      pitch: 0,
      bearing: 0,
      maxPitch: 62,
      antialias: false,
      fadeDuration: 100,
      maxTileCacheSize: 60,
      renderWorldCopies: false,
    })

    map.addControl(new maplibregl.ScaleControl({ maxWidth: 130, unit: 'metric' }), 'bottom-right')
    mapRef.current = map

    const popup = new maplibregl.Popup({ closeButton: false, closeOnClick: false, offset: 12 })
    hoverPopupRef.current = popup

    map.on('style.load', () => {
      attachGisLayers(map)
    })

    // Cursor & Hover Tooltip on POIs
    map.on('mouseenter', 'layer-pois-circle', (e) => {
      map.getCanvas().style.cursor = 'pointer'
      const feat = e.features?.[0]
      if (!feat || feat.geometry.type !== 'Point') return
      const coords = feat.geometry.coordinates as [number, number]
      const pr = feat.properties as Record<string, any>
      const badgeColor = pr.type_code === 'school' ? '#2563eb' : pr.type_code === 'hospital' ? '#dc2626' : '#059669'
      const typeLabel =
        pr.type_code === 'school' ? 'Trường học' : pr.type_code === 'hospital' ? 'Bệnh viện / Y tế' : 'Trạm xe buýt'
      popup
        .setLngLat(coords)
        .setHTML(
          `<div style="font-size:12px;line-height:1.4">
            <span style="display:inline-block;padding:1px 7px;border-radius:999px;background:${badgeColor};color:#fff;font-size:10px;font-weight:700;margin-bottom:4px">${typeLabel}</span>
            <div style="font-weight:700;color:#0f172a">${pr.name}</div>
            <div style="color:#64748b;font-size:11px">Khu vực: ${pr.ward_name}</div>
          </div>`
        )
        .addTo(map)
    })

    map.on('mouseleave', 'layer-pois-circle', () => {
      map.getCanvas().style.cursor = ''
      popup.remove()
    })

    // Click anywhere on map -> live spatial query & 3 shortest routes
    map.on('click', (e) => {
      propsRef.current.onMapClick(e.lngLat.lat, e.lngLat.lng)
    })

    return () => {
      popup.remove()
      pinMarkerRef.current?.remove()
      map.remove()
      mapRef.current = null
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // Handle BaseMap switching cleanly
  const prevBaseMapRef = useRef<BaseMapId>(props.baseMapId)
  useEffect(() => {
    const map = mapRef.current
    if (!map || prevBaseMapRef.current === props.baseMapId) return
    prevBaseMapRef.current = props.baseMapId

    const opt = BASEMAP_OPTIONS.find((b) => b.id === props.baseMapId)
    if (!opt) return
    map.setStyle(opt.style, { diff: false })
    if (opt.defaultPitch > 0) {
      setIs3DPitch(true)
      map.easeTo({ pitch: opt.defaultPitch, bearing: -14, duration: 700 })
    } else if (!props.enableCai3D) {
      setIs3DPitch(false)
      map.easeTo({ pitch: 0, bearing: 0, duration: 600 })
    }
  }, [props.baseMapId, props.enableCai3D])

  // Keep GeoJSON source data synced once loaded asynchronously from FastAPI
  useEffect(() => {
    const map = mapRef.current
    if (!map || !map.getSource('gis-grid')) return
    const sync = (id: string, data: GeoJSON.FeatureCollection | null) => {
      const src = map.getSource(id) as maplibregl.GeoJSONSource | undefined
      if (src && data) src.setData(data)
    }
    sync('gis-district', props.districtData)
    sync('gis-wards', props.wardsData)
    sync('gis-pois', props.poisData)
    sync('gis-grid', props.gridData)
    sync('gis-buffers', props.buffersData)
    sync('gis-isochrones', props.isochronesData)
    sync('gis-voronoi', props.voronoiData)
    sync('gis-underserved', props.underservedData)
  }, [
    styleReadySeq,
    props.districtData,
    props.wardsData,
    props.poisData,
    props.gridData,
    props.buffersData,
    props.isochronesData,
    props.voronoiData,
    props.underservedData,
  ])

  // Dynamically update GPU expressions, layer visibility, ward filter, POI filters & opacity
  useEffect(() => {
    const map = mapRef.current
    if (!map || !map.getLayer('layer-cai-grid')) return

    const isScoreGridMode = ['cai', 'school', 'hospital', 'bus'].includes(props.overlayMode)
    const scoreExpr = buildScoreExpression(props.overlayMode, props.weights)
    const colorExpr: any = [
      'interpolate',
      ['linear'],
      scoreExpr,
      20,
      '#b91c1c',
      45,
      '#f97316',
      65,
      '#eab308',
      80,
      '#84cc16',
      95,
      '#15803d',
    ]

    // Grid filter (by ward + max CAI threshold)
    const gridFilters: any[] = ['all', ['<=', scoreExpr, props.caiMaxFilter]]
    if (props.selectedWard !== 'ALL') {
      gridFilters.push(['==', ['get', 'ward_name'], props.selectedWard])
    }

    map.setLayoutProperty('layer-cai-grid', 'visibility', isScoreGridMode && !props.enableCai3D ? 'visible' : 'none')
    map.setPaintProperty('layer-cai-grid', 'fill-color', colorExpr)
    map.setPaintProperty('layer-cai-grid', 'fill-opacity', props.overlayOpacity)
    map.setFilter('layer-cai-grid', gridFilters as maplibregl.FilterSpecification)

    // 3D CAI Extrusion layer
    map.setLayoutProperty('layer-cai-grid-3d', 'visibility', isScoreGridMode && props.enableCai3D ? 'visible' : 'none')
    map.setPaintProperty('layer-cai-grid-3d', 'fill-extrusion-color', colorExpr)
    map.setPaintProperty('layer-cai-grid-3d', 'fill-extrusion-height', ['*', scoreExpr, 3.6])
    map.setFilter('layer-cai-grid-3d', gridFilters as maplibregl.FilterSpecification)

    // Voronoi layer
    const showVor = props.overlayMode === 'voronoi'
    map.setLayoutProperty('layer-voronoi-fill', 'visibility', showVor ? 'visible' : 'none')
    map.setLayoutProperty('layer-voronoi-line', 'visibility', showVor ? 'visible' : 'none')
    map.setPaintProperty('layer-voronoi-fill', 'fill-opacity', props.overlayOpacity)
    map.setFilter('layer-voronoi-fill', ['==', ['get', 'type_code'], props.compareFacility])
    map.setFilter('layer-voronoi-line', ['==', ['get', 'type_code'], props.compareFacility])

    // Buffer vs Network Isochrone layer
    const showComp = props.overlayMode === 'buffer_vs_network'
    const stdThresh = props.compareFacility === 'bus' ? 500 : props.compareFacility === 'school' ? 1000 : 2000
    const compFilter: any = ['all', ['==', ['get', 'type_code'], props.compareFacility], ['==', ['get', 'threshold_m'], stdThresh]]
    for (const lid of ['layer-buffer-fill', 'layer-buffer-line', 'layer-isochrone-fill', 'layer-isochrone-line']) {
      map.setLayoutProperty(lid, 'visibility', showComp ? 'visible' : 'none')
      map.setFilter(lid, compFilter)
    }

    // Selected ward outline
    map.setFilter(
      'layer-wards-selected',
      props.selectedWard === 'ALL' ? ['==', ['get', 'ward_name'], '__NONE__'] : ['==', ['get', 'ward_name'], props.selectedWard]
    )

    // Underserved zones
    const uzVis = props.showUnderserved ? 'visible' : 'none'
    for (const lid of ['layer-underserved-fill', 'layer-underserved-line', 'layer-underserved-label']) {
      map.setLayoutProperty(lid, 'visibility', uzVis)
    }

    // POIs filter
    const enabledTypes = (['school', 'hospital', 'bus'] as FacilityType[]).filter((k) => props.visiblePois[k])
    const poiFilter: any[] = ['all', ['in', ['get', 'type_code'], ['literal', enabledTypes]]]
    if (props.selectedWard !== 'ALL') {
      poiFilter.push(['==', ['get', 'ward_name'], props.selectedWard])
    } else {
      // By default show POIs inside Cau Giay cleanly so map isn't cluttered outside district
      poiFilter.push(['==', ['get', 'in_cau_giay'], true])
    }
    map.setFilter('layer-pois-circle', poiFilter as maplibregl.FilterSpecification)
    map.setFilter('layer-pois-label', poiFilter as maplibregl.FilterSpecification)
  }, [
    styleReadySeq,
    props.overlayMode,
    props.compareFacility,
    props.overlayOpacity,
    props.caiMaxFilter,
    props.enableCai3D,
    props.weights,
    props.visiblePois,
    props.showUnderserved,
    props.selectedWard,
  ])

  // Tilt camera automatically when toggling 3D CAI Extrusion
  useEffect(() => {
    const map = mapRef.current
    if (!map) return
    if (props.enableCai3D) {
      setIs3DPitch(true)
      map.easeTo({ pitch: 52, bearing: -15, duration: 650 })
    }
  }, [props.enableCai3D])

  // Sync live query marker & 3 shortest-path routes
  useEffect(() => {
    const map = mapRef.current
    if (!map) return

    // Drop Pin Marker (static crisp pin — no infinite CSS animation over WebGL canvas)
    if (props.pointResult) {
      if (!pinMarkerRef.current) {
        const el = document.createElement('div')
        el.className = 'flex items-center justify-center'
        el.innerHTML = `
          <span style="width:18px;height:18px;border-radius:9999px;background:#dc2626;border:3px solid #ffffff;box-shadow:0 3px 10px rgba(0,0,0,0.42);"></span>
        `
        pinMarkerRef.current = new maplibregl.Marker({ element: el })
          .setLngLat([props.pointResult.lon, props.pointResult.lat])
          .addTo(map)
      } else {
        pinMarkerRef.current.setLngLat([props.pointResult.lon, props.pointResult.lat])
      }
    }

    // Update routes GeoJSON & active route filter
    if (map.getSource('gis-routes')) {
      const src = map.getSource('gis-routes') as maplibregl.GeoJSONSource
      src.setData(props.pointResult?.routes_geojson ?? EMPTY_FC)

      const activeRouteTypes = (['school', 'hospital', 'bus'] as FacilityType[]).filter((k) => props.visibleRoutes[k])
      const rf: any = ['in', ['get', 'type_code'], ['literal', activeRouteTypes]]
      if (map.getLayer('layer-routes-casing')) map.setFilter('layer-routes-casing', rf)
      if (map.getLayer('layer-routes-line')) map.setFilter('layer-routes-line', rf)
    }
  }, [styleReadySeq, props.pointResult, props.visibleRoutes])

  // Execute smooth FlyTo camera commands
  useEffect(() => {
    const map = mapRef.current
    if (!map || !props.flyCommand) return
    map.flyTo({
      center: [props.flyCommand.lon, props.flyCommand.lat],
      zoom: props.flyCommand.zoom ?? 15.2,
      pitch: props.flyCommand.pitch ?? map.getPitch(),
      duration: 900,
      essential: true,
    })
  }, [props.flyCommand])

  const toggle3D = () => {
    const map = mapRef.current
    if (!map) return
    const next = !is3DPitch
    setIs3DPitch(next)
    map.easeTo({
      pitch: next ? 54 : 0,
      bearing: next ? -15 : 0,
      duration: 650,
    })
  }

  const resetView = () => {
    const map = mapRef.current
    if (!map) return
    map.flyTo({
      center: [props.center.lon, props.center.lat],
      zoom: 13.4,
      pitch: is3DPitch ? 50 : 0,
      bearing: 0,
      duration: 750,
    })
  }

  const activeBasemap = BASEMAP_OPTIONS.find((b) => b.id === props.baseMapId) ?? BASEMAP_OPTIONS[0]

  return (
    <div className="relative w-full h-full">
      {/* Full-screen MapLibre WebGL Container */}
      <div ref={containerRef} className="w-full h-full" />

      {/* Google Maps-style Bottom-Left Basemap Layer Switcher & Dynamic Legend */}
      <div
        className={`fixed bottom-4 z-20 flex items-end gap-2.5 transition-all duration-200 ${
          props.drawerOpen ? 'left-[374px]' : 'left-4'
        }`}
      >
        {/* Basemap Thumbnail Switcher */}
        <div className="relative">
          {styleMenuOpen && (
            <div className="absolute bottom-[74px] left-0 bg-white rounded-2xl shadow-map-lg border border-slate-200 p-2.5 flex gap-2 z-30">
              {BASEMAP_OPTIONS.map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => {
                    props.onChangeBaseMap(opt.id)
                    setStyleMenuOpen(false)
                  }}
                  title={opt.description}
                  className={`flex flex-col items-center w-[74px] p-1.5 rounded-xl border transition-all ${
                    props.baseMapId === opt.id
                      ? 'border-blue-600 bg-blue-50/70 ring-1 ring-blue-500'
                      : 'border-slate-200 hover:bg-slate-50'
                  }`}
                >
                  <div
                    className="w-14 h-11 rounded-lg border border-black/10 shadow-inner"
                    style={{ background: opt.previewGradient }}
                  />
                  <span className="text-[11px] font-semibold text-slate-800 mt-1.5 leading-tight text-center">
                    {opt.shortLabel}
                  </span>
                </button>
              ))}
            </div>
          )}

          <button
            type="button"
            onClick={() => setStyleMenuOpen((v) => !v)}
            className="group relative w-[68px] h-[68px] rounded-2xl overflow-hidden border-2 border-white shadow-map-lg hover:scale-105 transition-transform"
            title="Chuyển kiểu nền bản đồ (Chi tiết / 3D / Vệ tinh)"
          >
            <div className="w-full h-full" style={{ background: activeBasemap.previewGradient }} />
            <div className="absolute inset-x-0 bottom-0 bg-slate-950/90 text-white text-[10px] font-bold py-1 flex items-center justify-center gap-1">
              <Layers className="w-3 h-3" />
              {activeBasemap.shortLabel}
            </div>
          </button>
        </div>

        {/* Compact Floating Colorbar Legend */}
        {['cai', 'school', 'hospital', 'bus'].includes(props.overlayMode) && (
          <div className="hidden sm:flex flex-col bg-white rounded-xl shadow-map border border-slate-200 px-3 py-2">
            <div className="text-[11px] font-bold text-slate-800 mb-1">
              {props.overlayMode === 'cai'
                ? 'Chỉ số Tiếp cận Tổng hợp (CAI)'
                : props.overlayMode === 'school'
                ? 'Điểm Tiếp cận Trường học'
                : props.overlayMode === 'hospital'
                ? 'Điểm Tiếp cận Bệnh viện/Y tế'
                : 'Điểm Tiếp cận Trạm xe buýt'}
            </div>
            <div
              className="w-44 h-2.5 rounded-full"
              style={{
                background: 'linear-gradient(90deg, #b91c1c 0%, #f97316 30%, #eab308 55%, #84cc16 78%, #15803d 100%)',
              }}
            />
            <div className="flex justify-between text-[10px] font-semibold text-slate-500 mt-0.5">
              <span>20 (Vùng lõm)</span>
              <span>60</span>
              <span>100 (Rất tốt)</span>
            </div>
          </div>
        )}

        {props.overlayMode === 'buffer_vs_network' && (
          <div className="hidden sm:flex items-center gap-3 bg-white rounded-xl shadow-map border border-slate-200 px-3 py-2 text-[11px] font-semibold text-slate-700">
            <span className="inline-flex items-center gap-1.5">
              <span className="w-3 h-3 rounded bg-emerald-500 border border-emerald-700" /> Mạng đường thực tế (Isochrone)
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="w-3 h-3 rounded bg-red-400/70 border border-red-600" /> Buffer đánh giá quá cao
            </span>
          </div>
        )}
      </div>

      {/* Google Maps / VietMap Style Right Navigation Stack */}
      <div className="fixed right-3 bottom-[92px] z-20 flex flex-col gap-2">
        {/* 3D Tilt Toggle */}
        <button
          type="button"
          onClick={toggle3D}
          title={is3DPitch ? 'Chuyển về góc nhìn phẳng 2D' : 'Nghiêng góc nhìn 3D'}
          className={`w-10 h-10 rounded-xl font-extrabold text-xs shadow-map border transition-all flex items-center justify-center ${
            is3DPitch
              ? 'bg-blue-600 text-white border-blue-700'
              : 'bg-white/95 text-slate-800 border-slate-200 hover:bg-slate-50'
          }`}
        >
          {is3DPitch ? '2D' : '3D'}
        </button>

        {/* Center on Cau Giay */}
        <button
          type="button"
          onClick={resetView}
          title="Về trung tâm Quận Cầu Giấy"
          className="w-10 h-10 rounded-xl bg-white/95 text-slate-700 hover:text-blue-600 hover:bg-slate-50 shadow-map border border-slate-200 flex items-center justify-center transition-colors"
        >
          <LocateFixed className="w-4 h-4" />
        </button>

        {/* Reset North Compass */}
        <button
          type="button"
          onClick={() => mapRef.current?.easeTo({ bearing: 0, duration: 400 })}
          title="Đưa bản đồ về hướng Bắc"
          className="w-10 h-10 rounded-xl bg-white/95 text-slate-700 hover:text-blue-600 hover:bg-slate-50 shadow-map border border-slate-200 flex items-center justify-center transition-colors"
        >
          <Compass className="w-4 h-4" />
        </button>

        {/* Zoom +/- Pill */}
        <div className="flex flex-col bg-white/95 rounded-xl shadow-map border border-slate-200 overflow-hidden divide-y divide-slate-200">
          <button
            type="button"
            onClick={() => mapRef.current?.zoomIn({ duration: 250 })}
            title="Phóng to"
            className="w-10 h-9 text-slate-700 hover:bg-slate-100 flex items-center justify-center"
          >
            <Plus className="w-4 h-4" />
          </button>
          <button
            type="button"
            onClick={() => mapRef.current?.zoomOut({ duration: 250 })}
            title="Thu nhỏ"
            className="w-10 h-9 text-slate-700 hover:bg-slate-100 flex items-center justify-center"
          >
            <Minus className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Live CAI badge indicator for currently inspected point (top-right subtle status if drawer closed) */}
      {!props.drawerOpen && props.pointResult?.in_district && props.pointResult.scores && (
        <div className="fixed bottom-4 left-24 z-10 hidden md:flex items-center gap-2 bg-white/95 px-3 py-1.5 rounded-full shadow-map border border-slate-200 text-xs">
          <span
            className="w-2.5 h-2.5 rounded-full"
            style={{ backgroundColor: getCaiColor(props.pointResult.scores.cai_balanced) }}
          />
          <span className="font-semibold text-slate-800">{props.pointResult.ward_name}</span>
          <span className="text-slate-500">CAI: {props.pointResult.scores.cai_balanced}</span>
        </div>
      )}
    </div>
  )
})
