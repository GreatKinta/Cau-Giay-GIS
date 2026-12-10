import React, { useState } from 'react'
import {
  Bus,
  CheckCircle2,
  ChevronLeft,
  Compass,
  GraduationCap,
  Hospital,
  Layers,
  Loader2,
  MapPin,
  Navigation,
  Sliders,
  AlertCircle,
  Eye,
  EyeOff,
  Box,
} from 'lucide-react'
import type {
  AnalysisOverlayMode,
  FacilityType,
  PointQueryResult,
  ScenarioKey,
  SummaryPayload,
  Weights,
} from '../types/gis'
import { getCaiColor, getCaiLabel } from '../utils/mapStyles'

interface InspectorDrawerProps {
  open: boolean
  onClose: () => void
  summary: SummaryPayload
  pointResult: PointQueryResult | null
  pointLoading: boolean
  scenario: ScenarioKey
  weights: Weights
  onSelectScenario: (sc: ScenarioKey) => void
  onChangeCustomWeights: (w: Weights) => void
  overlayMode: AnalysisOverlayMode
  onChangeOverlayMode: (mode: AnalysisOverlayMode) => void
  compareFacility: FacilityType
  onChangeCompareFacility: (cat: FacilityType) => void
  overlayOpacity: number
  onChangeOverlayOpacity: (v: number) => void
  caiMaxFilter: number
  onChangeCaiMaxFilter: (v: number) => void
  enableCai3D: boolean
  onToggleCai3D: () => void
  visibleRoutes: Record<FacilityType, boolean>
  onToggleRoute: (cat: FacilityType) => void
  onFlyTo: (lat: number, lon: number, zoom?: number) => void
}

export const InspectorDrawer: React.FC<InspectorDrawerProps> = ({
  open,
  onClose,
  summary,
  pointResult,
  pointLoading,
  scenario,
  weights,
  onSelectScenario,
  onChangeCustomWeights,
  overlayMode,
  onChangeOverlayMode,
  compareFacility,
  onChangeCompareFacility,
  overlayOpacity,
  onChangeOverlayOpacity,
  caiMaxFilter,
  onChangeCaiMaxFilter,
  enableCai3D,
  onToggleCai3D,
  visibleRoutes,
  onToggleRoute,
  onFlyTo,
}) => {
  const [activeTab, setActiveTab] = useState<'inspect' | 'layers'>('inspect')

  if (!open) return null

  const livePointCai =
    pointResult?.in_district && pointResult.scores
      ? Number(
          (
            weights.school * pointResult.scores.school +
            weights.hospital * pointResult.scores.hospital +
            weights.bus * pointResult.scores.bus
          ).toFixed(1)
        )
      : null

  const updateSlider = (key: FacilityType, rawVal: number) => {
    const next = { ...weights, [key]: rawVal }
    const sum = next.school + next.hospital + next.bus
    if (sum <= 0) {
      onChangeCustomWeights({ school: 0.35, hospital: 0.35, bus: 0.3 })
      return
    }
    onChangeCustomWeights({
      school: Number((next.school / sum).toFixed(3)),
      hospital: Number((next.hospital / sum).toFixed(3)),
      bus: Number((next.bus / sum).toFixed(3)),
    })
  }

  const facilityMeta: Record<FacilityType, { label: string; icon: React.ReactNode; badgeBg: string }> = {
    school: {
      label: 'Trường học gần nhất',
      icon: <GraduationCap className="w-4 h-4 text-blue-600" />,
      badgeBg: 'bg-blue-50 text-blue-700',
    },
    hospital: {
      label: 'Bệnh viện / Y tế gần nhất',
      icon: <Hospital className="w-4 h-4 text-red-600" />,
      badgeBg: 'bg-red-50 text-red-700',
    },
    bus: {
      label: 'Trạm xe buýt gần nhất',
      icon: <Bus className="w-4 h-4 text-emerald-600" />,
      badgeBg: 'bg-emerald-50 text-emerald-700',
    },
  }

  return (
    <aside className="fixed top-[64px] left-3 bottom-3 w-[348px] max-w-[92vw] z-20 flex flex-col bg-white rounded-2xl shadow-map-lg border border-slate-200 overflow-hidden">
      {/* Drawer Header Tabs */}
      <div className="flex items-center justify-between px-3 pt-2.5 pb-2 border-b border-slate-100 bg-slate-50/70">
        <div className="flex gap-1 bg-slate-200/70 p-1 rounded-xl flex-1 mr-2">
          <button
            type="button"
            onClick={() => setActiveTab('inspect')}
            className={`flex-1 inline-flex items-center justify-center gap-1.5 py-1.5 px-2 rounded-lg text-xs font-semibold transition-all ${
              activeTab === 'inspect' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <MapPin className="w-3.5 h-3.5 text-blue-600" />
            Tra cứu Vị trí
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('layers')}
            className={`flex-1 inline-flex items-center justify-center gap-1.5 py-1.5 px-2 rounded-lg text-xs font-semibold transition-all ${
              activeTab === 'layers' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Sliders className="w-3.5 h-3.5 text-indigo-600" />
            Trọng số & Lớp GIS
          </button>
        </div>
        <button
          type="button"
          onClick={onClose}
          title="Thu gọn panel"
          className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-200/70 transition-colors"
        >
          <ChevronLeft className="w-4 h-4" />
        </button>
      </div>

      {/* Scrollable Drawer Body */}
      <div className="flex-1 overflow-y-auto custom-scroll p-3.5 space-y-3.5">
        {activeTab === 'inspect' ? (
          <>
            {pointLoading ? (
              <div className="flex flex-col items-center justify-center py-12 text-slate-500 gap-2">
                <Loader2 className="w-7 h-7 animate-spin text-blue-600" />
                <span className="text-xs font-medium">Đang chạy thuật toán Dijkstra tìm 3 lộ trình ngắn nhất...</span>
              </div>
            ) : !pointResult ? (
              <div className="rounded-xl bg-blue-50/70 border border-blue-100 p-4 text-center space-y-2">
                <Compass className="w-8 h-8 text-blue-600 mx-auto" />
                <div className="text-sm font-semibold text-slate-800">Click bất kỳ vị trí nào trên bản đồ</div>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Hệ thống sẽ tính điểm tiếp cận tổng hợp (CAI) và vẽ trực tiếp 3 tuyến đường ngắn nhất tới Trường học,
                  Bệnh viện/Y tế và Trạm xe buýt gần nhất.
                </p>
              </div>
            ) : (
              <>
                {/* Place Header Card */}
                <div className="rounded-xl border border-slate-200 bg-gradient-to-br from-slate-50 to-white p-3.5 shadow-sm">
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <div className="text-[11px] font-semibold uppercase tracking-wider text-blue-600">
                        {pointResult.in_district ? `Phường ${pointResult.ward_name}` : 'Ngoài phạm vi quận'}
                      </div>
                      <h3 className="text-sm font-bold text-slate-900 mt-0.5 leading-snug">
                        {pointResult.label || `Điểm khảo sát (${pointResult.lat.toFixed(4)}, ${pointResult.lon.toFixed(4)})`}
                      </h3>
                      <div className="text-[11px] text-slate-500 mt-1 font-mono">
                        {pointResult.lat.toFixed(5)}°N, {pointResult.lon.toFixed(5)}°E
                      </div>
                    </div>

                    {livePointCai !== null && (
                      <div
                        className="shrink-0 flex flex-col items-center justify-center w-16 h-16 rounded-2xl text-white shadow-sm"
                        style={{ backgroundColor: getCaiColor(livePointCai) }}
                      >
                        <span className="text-lg font-extrabold leading-none">{livePointCai}</span>
                        <span className="text-[10px] font-medium opacity-90 mt-0.5">{getCaiLabel(livePointCai)}</span>
                      </div>
                    )}
                  </div>

                  {livePointCai !== null && (
                    <div className="mt-3 pt-2.5 border-t border-slate-100 flex items-center justify-between text-[11px] text-slate-600">
                      <span>Trọng số đang áp dụng:</span>
                      <span className="font-semibold text-slate-800">
                        🏫 {Math.round(weights.school * 100)}% • 🏥 {Math.round(weights.hospital * 100)}% • 🚌{' '}
                        {Math.round(weights.bus * 100)}%
                      </span>
                    </div>
                  )}
                </div>

                {!pointResult.in_district ? (
                  <div className="rounded-xl bg-amber-50 border border-amber-200 p-3 flex items-start gap-2.5 text-xs text-amber-800">
                    <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                    <span>Vị trí bạn chọn nằm ngoài ranh giới 3 phường khu vực Cầu Giấy. Hãy click vào bên trong vùng phân tích để xem lộ trình!</span>
                  </div>
                ) : (
                  <div className="space-y-2.5">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-bold text-slate-700 uppercase tracking-wide">
                        Lộ trình thực tế (Multi-modal Dijkstra)
                      </span>
                      <span className="text-[11px] text-slate-500">Click biểu tượng mắt để ẩn/hiện</span>
                    </div>

                    {(['school', 'hospital', 'bus'] as FacilityType[]).map((cat) => {
                      const info = pointResult.nearest[cat]
                      if (!info) return null
                      const meta = facilityMeta[cat]
                      const routeOn = visibleRoutes[cat]
                      return (
                        <div
                          key={cat}
                          className="rounded-xl border border-slate-200 bg-white p-3 hover:border-slate-300 transition-all shadow-sm"
                        >
                          <div className="flex items-start justify-between gap-2">
                            <div className="flex items-center gap-2 min-w-0">
                              <span className={`p-1.5 rounded-lg shrink-0 ${meta.badgeBg}`}>{meta.icon}</span>
                              <div className="min-w-0">
                                <div className="text-[11px] font-semibold text-slate-500">{meta.label}</div>
                                <div className="text-xs font-bold text-slate-900 truncate" title={info.name}>
                                  {info.name}
                                </div>
                              </div>
                            </div>

                            <div className="flex items-center gap-1 shrink-0">
                              <button
                                type="button"
                                onClick={() => onToggleRoute(cat)}
                                title={routeOn ? 'Ẩn tuyến đường này' : 'Hiện tuyến đường này'}
                                className={`p-1.5 rounded-lg transition-colors ${
                                  routeOn
                                    ? 'bg-slate-100 text-slate-800 hover:bg-slate-200'
                                    : 'text-slate-400 hover:bg-slate-100'
                                }`}
                              >
                                {routeOn ? <Eye className="w-3.5 h-3.5" /> : <EyeOff className="w-3.5 h-3.5" />}
                              </button>
                              <button
                                type="button"
                                onClick={() => onFlyTo(info.lat, info.lon, 16)}
                                title="Bay tới cơ sở này"
                                className="p-1.5 rounded-lg text-blue-600 hover:bg-blue-50 transition-colors"
                              >
                                <Navigation className="w-3.5 h-3.5" />
                              </button>
                            </div>
                          </div>

                          <div className="mt-2.5 flex flex-wrap items-center gap-2 text-[11px]">
                            <span
                              className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md font-bold text-white"
                              style={{ backgroundColor: info.color }}
                            >
                              {info.dist_net_m} m ({info.time_min} phút {info.travel_mode === 'walk' ? 'đi bộ' : 'xe máy'})
                            </span>
                            <span className="px-2 py-0.5 rounded-md bg-slate-100 text-slate-700 font-semibold">
                              Điểm: {info.score}/100
                            </span>
                            {info.meets_qcvn ? (
                              <span className="inline-flex items-center gap-0.5 text-emerald-700 font-semibold">
                                <CheckCircle2 className="w-3.5 h-3.5" /> Đạt QCVN
                              </span>
                            ) : (
                              <span className="inline-flex items-center gap-0.5 text-rose-700 font-semibold">
                                <AlertCircle className="w-3.5 h-3.5" /> Vượt chuẩn
                              </span>
                            )}
                          </div>

                          <div className="mt-1.5 flex items-center justify-between text-[11px] text-slate-500">
                            <span>
                              Khu vực: <strong className="text-slate-700">{info.ward_name}</strong>
                            </span>
                            <span>Chim bay: {info.dist_euc_m} m</span>
                          </div>
                        </div>
                      )
                    })}
                  </div>
                )}

                {/* Quick Landmarks list */}
                <div className="pt-2 border-t border-slate-100">
                  <div className="text-[11px] font-bold uppercase tracking-wide text-slate-500 mb-2">
                    Điểm kiểm chứng nhanh tại Cầu Giấy
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {summary.landmarks.map((lm) => (
                      <button
                        key={lm.name}
                        type="button"
                        onClick={() => onFlyTo(lm.lat, lm.lon, 15.5)}
                        className="text-[11px] px-2.5 py-1 rounded-full bg-slate-100 hover:bg-blue-50 hover:text-blue-700 text-slate-700 font-medium transition-colors text-left"
                      >
                        📍 {lm.name.split('(')[0].trim()}
                      </button>
                    ))}
                  </div>
                </div>
              </>
            )}
          </>
        ) : (
          /* TAB 2: WEIGHTS & GIS OVERLAY SETTINGS */
          <div className="space-y-4">
            {/* Weighting Scenario Selector */}
            <div className="space-y-2">
              <label className="text-xs font-bold text-slate-700 uppercase tracking-wide block">
                1. Kịch bản Trọng số Dân cư (Weighted Overlay)
              </label>
              <div className="grid grid-cols-1 gap-1.5">
                {(Object.entries(summary.scenarios) as [Exclude<ScenarioKey, 'custom'>, { label: string; description: string; weights: Weights }][]).map(
                  ([key, sc]) => (
                    <button
                      key={key}
                      type="button"
                      onClick={() => onSelectScenario(key)}
                      className={`text-left px-3 py-2 rounded-xl border transition-all ${
                        scenario === key
                          ? 'bg-blue-50/90 border-blue-500 shadow-sm'
                          : 'bg-white border-slate-200 hover:bg-slate-50'
                      }`}
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-bold text-slate-900">{sc.label}</span>
                        <span className="text-[10px] font-semibold text-slate-500">
                          {Math.round(sc.weights.school * 100)}/{Math.round(sc.weights.hospital * 100)}/{Math.round(sc.weights.bus * 100)}
                        </span>
                      </div>
                      <div className="text-[11px] text-slate-500 mt-0.5">{sc.description}</div>
                    </button>
                  )
                )}
              </div>
            </div>

            {/* Live Sliders */}
            <div className="rounded-xl bg-slate-50 border border-slate-200 p-3 space-y-2.5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-slate-800">Tinh chỉnh trọng số động (60 FPS GPU)</span>
                {scenario === 'custom' && (
                  <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-indigo-100 text-indigo-700">
                    Tùy chỉnh
                  </span>
                )}
              </div>

              {(
                [
                  ['school', '🏫 Trường học', 'accent-blue-600'],
                  ['hospital', '🏥 Bệnh viện / Y tế', 'accent-red-600'],
                  ['bus', '🚌 Trạm xe buýt', 'accent-emerald-600'],
                ] as [FacilityType, string, string][]
              ).map(([key, label, accent]) => (
                <div key={key}>
                  <div className="flex justify-between text-xs mb-1">
                    <span className="font-medium text-slate-700">{label}</span>
                    <span className="font-bold text-slate-900">{Math.round(weights[key] * 100)}%</span>
                  </div>
                  <input
                    type="range"
                    min={0.05}
                    max={0.85}
                    step={0.05}
                    value={weights[key]}
                    onChange={(e) => updateSlider(key, parseFloat(e.target.value))}
                    className={`w-full h-1.5 bg-slate-200 rounded-lg cursor-pointer ${accent}`}
                  />
                </div>
              ))}
            </div>

            {/* Spatial Analysis Layer Mode */}
            <div className="space-y-2">
              <label className="text-xs font-bold text-slate-700 uppercase tracking-wide flex items-center gap-1.5">
                <Layers className="w-3.5 h-3.5 text-indigo-600" />
                2. Lớp phân tích không gian phủ lên bản đồ
              </label>
              <div className="grid grid-cols-2 gap-1.5">
                {(
                  [
                    ['cai', 'Chỉ số Tổng hợp CAI'],
                    ['school', 'Điểm Trường học'],
                    ['hospital', 'Điểm Bệnh viện/Y tế'],
                    ['bus', 'Điểm Trạm xe buýt'],
                    ['voronoi', 'Đa giác Voronoi'],
                    ['buffer_vs_network', 'Buffer vs Network'],
                    ['none', 'Tắt lớp phủ (Đường phố)'],
                  ] as [AnalysisOverlayMode, string][]
                ).map(([mode, title]) => (
                  <button
                    key={mode}
                    type="button"
                    onClick={() => onChangeOverlayMode(mode)}
                    className={`px-2.5 py-2 rounded-xl border text-xs font-semibold text-left transition-all ${
                      overlayMode === mode
                        ? 'bg-slate-900 text-white border-slate-900 shadow-sm'
                        : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
                    }`}
                  >
                    {title}
                  </button>
                ))}
              </div>

              {(overlayMode === 'voronoi' || overlayMode === 'buffer_vs_network') && (
                <div className="pt-1.5">
                  <div className="text-[11px] font-semibold text-slate-600 mb-1">Chọn nhóm tiện ích phân tích:</div>
                  <div className="flex gap-1.5">
                    {(['bus', 'school', 'hospital'] as FacilityType[]).map((cat) => (
                      <button
                        key={cat}
                        type="button"
                        onClick={() => onChangeCompareFacility(cat)}
                        className={`flex-1 py-1.5 rounded-lg text-xs font-semibold border ${
                          compareFacility === cat
                            ? 'bg-blue-600 text-white border-blue-600'
                            : 'bg-white text-slate-700 border-slate-200'
                        }`}
                      >
                        {cat === 'bus' ? 'Xe buýt' : cat === 'school' ? 'Trường học' : 'Y tế'}
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>

            {/* Opacity, Threshold Filter & 3D CAI Extrusion */}
            {overlayMode !== 'none' && (
              <div className="rounded-xl bg-slate-50 border border-slate-200 p-3 space-y-3">
                <div>
                  <div className="flex justify-between text-xs mb-1">
                    <span className="font-medium text-slate-700">Độ trong suốt lớp phủ GIS</span>
                    <span className="font-bold text-slate-900">{Math.round(overlayOpacity * 100)}%</span>
                  </div>
                  <input
                    type="range"
                    min={0.15}
                    max={0.85}
                    step={0.05}
                    value={overlayOpacity}
                    onChange={(e) => onChangeOverlayOpacity(parseFloat(e.target.value))}
                    className="w-full h-1.5 bg-slate-200 rounded-lg cursor-pointer accent-slate-800"
                  />
                </div>

                {['cai', 'school', 'hospital', 'bus'].includes(overlayMode) && (
                  <>
                    <div>
                      <div className="flex justify-between text-xs mb-1">
                        <span className="font-medium text-slate-700">Lọc ô lưới có điểm ≤ ngưỡng</span>
                        <span className="font-bold text-rose-700">{caiMaxFilter} điểm</span>
                      </div>
                      <input
                        type="range"
                        min={30}
                        max={100}
                        step={5}
                        value={caiMaxFilter}
                        onChange={(e) => onChangeCaiMaxFilter(parseInt(e.target.value, 10))}
                        className="w-full h-1.5 bg-slate-200 rounded-lg cursor-pointer accent-rose-600"
                      />
                    </div>

                    <button
                      type="button"
                      onClick={onToggleCai3D}
                      className={`w-full inline-flex items-center justify-center gap-2 py-2 px-3 rounded-xl text-xs font-semibold border transition-all ${
                        enableCai3D
                          ? 'bg-indigo-600 text-white border-indigo-700 shadow-sm'
                          : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-100'
                      }`}
                    >
                      <Box className="w-4 h-4" />
                      {enableCai3D ? 'Đang bật: Biểu đồ Cột 3D CAI trên bản đồ' : 'Bật Biểu đồ Cột 3D CAI trên bản đồ'}
                    </button>
                  </>
                )}
              </div>
            )}
          </div>
        )}
      </div>
    </aside>
  )
}
