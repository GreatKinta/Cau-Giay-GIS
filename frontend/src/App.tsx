import React, { useCallback, useEffect, useMemo, useState } from 'react'
import { Loader2 } from 'lucide-react'
import { gisApi } from './api/gisClient'
import { AnalyticsModal } from './components/AnalyticsModal'
import { InspectorDrawer } from './components/InspectorDrawer'
import { MapCanvas, type MapFlyCommand } from './components/MapCanvas'
import { SearchHeader } from './components/SearchHeader'
import type {
  AnalysisOverlayMode,
  BaseMapId,
  FacilityType,
  PointQueryResult,
  ScenarioKey,
  SearchableItem,
  SummaryPayload,
  Weights,
} from './types/gis'

export default function App() {
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  // Spatial datasets loaded once from FastAPI GIS backend
  const [summary, setSummary] = useState<SummaryPayload | null>(null)
  const [districtData, setDistrictData] = useState<GeoJSON.FeatureCollection | null>(null)
  const [wardsData, setWardsData] = useState<GeoJSON.FeatureCollection | null>(null)
  const [poisData, setPoisData] = useState<GeoJSON.FeatureCollection | null>(null)
  const [gridData, setGridData] = useState<GeoJSON.FeatureCollection | null>(null)
  const [buffersData, setBuffersData] = useState<GeoJSON.FeatureCollection | null>(null)
  const [isochronesData, setIsochronesData] = useState<GeoJSON.FeatureCollection | null>(null)
  const [voronoiData, setVoronoiData] = useState<GeoJSON.FeatureCollection | null>(null)
  const [underservedData, setUnderservedData] = useState<GeoJSON.FeatureCollection | null>(null)

  // Interactive WebGIS UI state (default: Detailed Google Maps-like vector style + 40% CAI grid)
  const [baseMapId, setBaseMapId] = useState<BaseMapId>('bright')
  const [drawerOpen, setDrawerOpen] = useState(true)
  const [analyticsOpen, setAnalyticsOpen] = useState(false)

  const [scenario, setScenario] = useState<ScenarioKey>('balanced')
  const [weights, setWeights] = useState<Weights>({ school: 0.35, hospital: 0.35, bus: 0.3 })
  const [overlayMode, setOverlayMode] = useState<AnalysisOverlayMode>('cai')
  const [compareFacility, setCompareFacility] = useState<FacilityType>('bus')
  const [overlayOpacity, setOverlayOpacity] = useState(0.42)
  const [caiMaxFilter, setCaiMaxFilter] = useState(100)
  const [enableCai3D, setEnableCai3D] = useState(false)

  const [visiblePois, setVisiblePois] = useState<Record<FacilityType, boolean>>({
    school: true,
    hospital: true,
    bus: true,
  })
  const [showUnderserved, setShowUnderserved] = useState(true)
  const [selectedWard, setSelectedWard] = useState<string>('ALL')

  const [pointResult, setPointResult] = useState<PointQueryResult | null>(null)
  const [pointLoading, setPointLoading] = useState(false)
  const [visibleRoutes, setVisibleRoutes] = useState<Record<FacilityType, boolean>>({
    school: true,
    hospital: true,
    bus: true,
  })
  const [flyCommand, setFlyCommand] = useState<MapFlyCommand | null>(null)

  const runPointQuery = useCallback(async (lat: number, lon: number, customLabel?: string) => {
    setPointLoading(true)
    setDrawerOpen(true)
    try {
      const res = await gisApi.queryPoint(lat, lon)
      setPointResult({ ...res, label: customLabel })
    } catch (err) {
      console.error('Point query failed:', err)
    } finally {
      setPointLoading(false)
    }
  }, [])

  // Bootstrap essential GIS layers first; lazy-load heavy Voronoi/Buffer/Isochrone only when selected
  useEffect(() => {
    let cancelled = false
    async function loadCore() {
      try {
        const [sum, dist, wards, pois, grid, uz] = await Promise.all([
          gisApi.getSummary(),
          gisApi.getDistrict(),
          gisApi.getWards(),
          gisApi.getPois(),
          gisApi.getGrid(),
          gisApi.getAnalysisLayer('underserved'),
        ])
        if (cancelled) return
        setSummary(sum)
        setDistrictData(dist)
        setWardsData(wards)
        setPoisData(pois)
        setGridData(grid)
        setUnderservedData(uz)
        setLoading(false)

        if (sum.landmarks.length > 0) {
          const epu = sum.landmarks[0]
          runPointQuery(epu.lat, epu.lon, epu.name)
        }
      } catch (err: any) {
        if (!cancelled) {
          setError(err?.message ?? 'Không thể kết nối tới FastAPI GIS Backend.')
          setLoading(false)
        }
      }
    }
    loadCore()
    return () => {
      cancelled = true
    }
  }, [runPointQuery])

  // Lazy-load heavy analysis layers only when user activates those modes
  useEffect(() => {
    if (overlayMode === 'voronoi' && !voronoiData) {
      gisApi.getAnalysisLayer('voronoi').then(setVoronoiData).catch(console.error)
    } else if (overlayMode === 'buffer_vs_network' && (!buffersData || !isochronesData)) {
      Promise.all([gisApi.getAnalysisLayer('buffers'), gisApi.getAnalysisLayer('isochrones')])
        .then(([b, i]) => {
          setBuffersData(b)
          setIsochronesData(i)
        })
        .catch(console.error)
    }
  }, [overlayMode, voronoiData, buffersData, isochronesData])

  // Build unified instant search index (Landmarks + 8 Wards + 242 in-district POIs)
  const searchableItems = useMemo<SearchableItem[]>(() => {
    const items: SearchableItem[] = []
    if (summary) {
      for (const lm of summary.landmarks) {
        items.push({
          id: `lm-${lm.name}`,
          name: lm.name,
          subtitle: 'Địa điểm tiêu biểu — Quận Cầu Giấy',
          category: 'landmark',
          lat: lm.lat,
          lon: lm.lon,
        })
      }
    }
    if (wardsData) {
      for (const f of wardsData.features) {
        const props = f.properties as Record<string, any>
        // Compute simple bbox centroid of polygon
        const geom = f.geometry
        let sumLon = 0
        let sumLat = 0
        let cnt = 0
        const collect = (coords: any) => {
          if (typeof coords[0] === 'number') {
            sumLon += coords[0]
            sumLat += coords[1]
            cnt += 1
          } else {
            for (const c of coords) collect(c)
          }
        }
        if (geom && 'coordinates' in geom) collect(geom.coordinates)
        if (cnt > 0) {
          items.push({
            id: `ward-${props.ward_id}`,
            name: `Phường ${props.ward_name}`,
            subtitle: `Hạng #${props.rank_accessibility} • CAI: ${props.mean_cai_balanced}/100`,
            category: 'ward',
            lat: sumLat / cnt,
            lon: sumLon / cnt,
            ward_name: props.ward_name,
          })
        }
      }
    }
    if (poisData) {
      for (const f of poisData.features) {
        const p = f.properties as Record<string, any>
        if (!p.in_cau_giay) continue
        const typeLabel =
          p.type_code === 'school' ? 'Trường học' : p.type_code === 'hospital' ? 'Bệnh viện / Y tế' : 'Trạm xe buýt'
        items.push({
          id: p.poi_id,
          name: p.name,
          subtitle: `${typeLabel} • Phường ${p.ward_name}`,
          category: p.type_code as FacilityType,
          lat: Number(p.lat),
          lon: Number(p.lon),
          ward_name: p.ward_name,
        })
      }
    }
    return items
  }, [summary, wardsData, poisData])

  const triggerFlyTo = useCallback((lat: number, lon: number, zoom = 15.5) => {
    setFlyCommand({ lat, lon, zoom, seq: Date.now() })
  }, [])

  const handleSelectSearchItem = useCallback(
    (item: SearchableItem) => {
      if (item.category === 'ward' && item.ward_name) {
        setSelectedWard(item.ward_name)
        triggerFlyTo(item.lat, item.lon, 14.4)
      } else {
        triggerFlyTo(item.lat, item.lon, 15.8)
        runPointQuery(item.lat, item.lon, item.name)
      }
    },
    [triggerFlyTo, runPointQuery]
  )

  const handleSelectWard = useCallback(
    (wardName: string) => {
      setSelectedWard(wardName)
      if (wardName === 'ALL' && summary) {
        triggerFlyTo(summary.center.lat, summary.center.lon, 13.4)
        return
      }
      const match = searchableItems.find((x) => x.category === 'ward' && x.ward_name === wardName)
      if (match) {
        triggerFlyTo(match.lat, match.lon, 14.5)
      }
    },
    [searchableItems, summary, triggerFlyTo]
  )

  const handleMapClick = useCallback(
    (lat: number, lon: number) => {
      runPointQuery(lat, lon)
    },
    [runPointQuery]
  )

  const handleSelectScenario = (sc: ScenarioKey) => {
    setScenario(sc)
    if (sc !== 'custom' && summary) {
      setWeights(summary.scenarios[sc].weights)
    }
  }

  const handleCustomWeights = (w: Weights) => {
    setScenario('custom')
    setWeights(w)
  }

  if (loading) {
    return (
      <div className="w-screen h-screen flex flex-col items-center justify-center bg-slate-50 gap-3">
        <Loader2 className="w-10 h-10 text-blue-600 animate-spin" />
        <div className="text-sm font-bold text-slate-800">Đang khởi tạo bản đồ Vector 3D Quận Cầu Giấy...</div>
        <div className="text-xs text-slate-500">Nạp CSDL GeoPackage 3NF & mạng lưới đường bộ Dijkstra</div>
      </div>
    )
  }

  if (error || !summary) {
    return (
      <div className="w-screen h-screen flex flex-col items-center justify-center bg-slate-50 p-6 text-center">
        <div className="max-w-md bg-white rounded-2xl shadow-map-lg border border-rose-200 p-6 space-y-2">
          <div className="text-base font-bold text-rose-700">Lỗi kết nối Backend GIS</div>
          <p className="text-xs text-slate-600">{error}</p>
          <p className="text-xs text-slate-500 pt-2">
            Hãy đảm bảo máy chủ FastAPI đang chạy bằng lệnh: <code>.\run_webgis.ps1</code>
          </p>
        </div>
      </div>
    )
  }

  return (
    <div className="relative w-screen h-screen overflow-hidden select-none">
      {/* Full-screen WebGL Vector / 3D / Satellite Map */}
      <MapCanvas
        center={summary.center}
        baseMapId={baseMapId}
        onChangeBaseMap={setBaseMapId}
        districtData={districtData}
        wardsData={wardsData}
        poisData={poisData}
        gridData={gridData}
        buffersData={buffersData}
        isochronesData={isochronesData}
        voronoiData={voronoiData}
        underservedData={underservedData}
        overlayMode={overlayMode}
        compareFacility={compareFacility}
        overlayOpacity={overlayOpacity}
        caiMaxFilter={caiMaxFilter}
        enableCai3D={enableCai3D}
        weights={weights}
        visiblePois={visiblePois}
        showUnderserved={showUnderserved}
        selectedWard={selectedWard}
        pointResult={pointResult}
        visibleRoutes={visibleRoutes}
        onMapClick={handleMapClick}
        flyCommand={flyCommand}
        drawerOpen={drawerOpen}
      />

      {/* Top Floating Search Bar + Category Filter Pills */}
      <SearchHeader
        drawerOpen={drawerOpen}
        onToggleDrawer={() => setDrawerOpen((v) => !v)}
        searchableItems={searchableItems}
        onSelectSearchItem={handleSelectSearchItem}
        visiblePois={visiblePois}
        onTogglePoi={(cat) => setVisiblePois((prev) => ({ ...prev, [cat]: !prev[cat] }))}
        poiCounts={summary.district_metrics.poi_counts_in_district}
        overlayMode={overlayMode}
        onChangeOverlayMode={setOverlayMode}
        showUnderserved={showUnderserved}
        onToggleUnderserved={() => setShowUnderserved((v) => !v)}
        onOpenAnalytics={() => setAnalyticsOpen(true)}
        selectedWard={selectedWard}
        wardNames={summary.wards.map((w) => w.ward_name).sort()}
        onSelectWard={handleSelectWard}
      />

      {/* Left Google Maps-style Collapsible Inspector & GIS Controls Drawer */}
      <InspectorDrawer
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        summary={summary}
        pointResult={pointResult}
        pointLoading={pointLoading}
        scenario={scenario}
        weights={weights}
        onSelectScenario={handleSelectScenario}
        onChangeCustomWeights={handleCustomWeights}
        overlayMode={overlayMode}
        onChangeOverlayMode={setOverlayMode}
        compareFacility={compareFacility}
        onChangeCompareFacility={setCompareFacility}
        overlayOpacity={overlayOpacity}
        onChangeOverlayOpacity={setOverlayOpacity}
        caiMaxFilter={caiMaxFilter}
        onChangeCaiMaxFilter={setCaiMaxFilter}
        enableCai3D={enableCai3D}
        onToggleCai3D={() => setEnableCai3D((v) => !v)}
        visibleRoutes={visibleRoutes}
        onToggleRoute={(cat) => setVisibleRoutes((prev) => ({ ...prev, [cat]: !prev[cat] }))}
        onFlyTo={(lat, lon, zoom) => {
          triggerFlyTo(lat, lon, zoom)
          runPointQuery(lat, lon)
        }}
      />

      {/* Interactive Recharts Analytics Modal */}
      <AnalyticsModal
        open={analyticsOpen}
        onClose={() => setAnalyticsOpen(false)}
        summary={summary}
        weights={weights}
        onFlyToZone={(lat, lon, label) => {
          triggerFlyTo(lat, lon, 15.6)
          runPointQuery(lat, lon, label)
        }}
      />
    </div>
  )
}
