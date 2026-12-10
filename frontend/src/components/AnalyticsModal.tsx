import React, { useMemo, useState } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  PolarAngleAxis,
  PolarGrid,
  PolarRadiusAxis,
  Radar,
  RadarChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { AlertTriangle, BarChart3, Layers, Navigation, X } from 'lucide-react'
import type { SummaryPayload, Weights } from '../types/gis'

interface AnalyticsModalProps {
  open: boolean
  onClose: () => void
  summary: SummaryPayload
  weights: Weights
  onFlyToZone: (lat: number, lon: number, label: string) => void
}

export const AnalyticsModal: React.FC<AnalyticsModalProps> = ({
  open,
  onClose,
  summary,
  weights,
  onFlyToZone,
}) => {
  const [tab, setTab] = useState<'wards' | 'methods' | 'zones'>('wards')

  const rankedWards = useMemo(() => {
    return summary.wards
      .map((w) => ({
        ...w,
        cai_live: Number(
          (
            weights.school * w.mean_score_school +
            weights.hospital * w.mean_score_hospital +
            weights.bus * w.mean_score_bus
          ).toFixed(1)
        ),
      }))
      .sort((a, b) => b.cai_live - a.cai_live)
      .map((w, idx) => ({ ...w, rank_live: idx + 1 }))
  }, [summary.wards, weights])

  const radarData = useMemo(() => {
    if (rankedWards.length === 0) return []
    const buildPoint = (metric: string, field: 'mean_score_school' | 'mean_score_hospital' | 'mean_score_bus') => {
      const row: Record<string, string | number> = { metric }
      for (const w of rankedWards) {
        row[w.ward_name] = w[field]
      }
      return row
    }
    return [
      buildPoint('Trường học', 'mean_score_school'),
      buildPoint('Bệnh viện/Y tế', 'mean_score_hospital'),
      buildPoint('Trạm xe buýt', 'mean_score_bus'),
    ]
  }, [rankedWards])

  if (!open) return null

  const radarColors = ['#15803d', '#2563eb', '#dc2626', '#f59e0b']

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 backdrop-blur-sm p-4">
      <div className="w-full max-w-5xl max-h-[88vh] bg-white rounded-2xl shadow-2xl border border-slate-200 flex flex-col overflow-hidden">
        {/* Header */}
        <div className="flex items-center justify-between px-5 py-3.5 border-b border-slate-200 bg-slate-50">
          <div>
            <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
              <BarChart3 className="w-5 h-5 text-blue-600" />
              Bảng Thống kê & Đối chiếu Phương pháp GIS — Quận Cầu Giấy
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Tổng diện tích {summary.district_metrics.total_area_km2} km² • {summary.district_metrics.grid_cell_count} ô lưới 100m×100m • Trọng số hiện tại:{' '}
              <strong>
                Trường {Math.round(weights.school * 100)}% / Y tế {Math.round(weights.hospital * 100)}% / Buýt {Math.round(weights.bus * 100)}%
              </strong>
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-2 rounded-full text-slate-500 hover:bg-slate-200 hover:text-slate-900 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Modal Tabs */}
        <div className="flex gap-2 px-5 pt-3 border-b border-slate-200 bg-white">
          <button
            type="button"
            onClick={() => setTab('wards')}
            className={`pb-2.5 px-3 text-xs font-bold border-b-2 transition-colors ${
              tab === 'wards' ? 'border-blue-600 text-blue-600' : 'border-transparent text-slate-500 hover:text-slate-800'
            }`}
          >
            📊 Xếp hạng 3 Phường mới (CAI)
          </button>
          <button
            type="button"
            onClick={() => setTab('methods')}
            className={`pb-2.5 px-3 text-xs font-bold border-b-2 transition-colors ${
              tab === 'methods' ? 'border-blue-600 text-blue-600' : 'border-transparent text-slate-500 hover:text-slate-800'
            }`}
          >
            🔍 Đối chiếu Buffer vs Network Isochrone
          </button>
          <button
            type="button"
            onClick={() => setTab('zones')}
            className={`pb-2.5 px-3 text-xs font-bold border-b-2 transition-colors ${
              tab === 'zones' ? 'border-blue-600 text-blue-600' : 'border-transparent text-slate-500 hover:text-slate-800'
            }`}
          >
            🚨 Cụm Vùng lõm Tiếp cận ({summary.underserved_zones.length})
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto custom-scroll p-5 space-y-5">
          {tab === 'wards' && (
            <>
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
                <div className="lg:col-span-7 bg-slate-50 rounded-xl p-3.5 border border-slate-200">
                  <div className="text-xs font-bold text-slate-800 mb-2">
                    Điểm Tiếp cận 3 Tiện ích & Chỉ số Tổng hợp (CAI) theo 3 Phường mới
                  </div>
                  <div className="h-72">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={rankedWards} margin={{ top: 8, right: 12, left: -12, bottom: 20 }}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                        <XAxis dataKey="ward_name" tick={{ fontSize: 11 }} angle={-18} textAnchor="end" interval={0} />
                        <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                        <Tooltip />
                        <Legend wrapperStyle={{ fontSize: 11, paddingTop: 10 }} />
                        <Bar dataKey="cai_live" name="CAI Tổng hợp" fill="#0f172a" radius={[4, 4, 0, 0]} />
                        <Bar dataKey="mean_score_school" name="Trường học" fill="#2563eb" radius={[4, 4, 0, 0]} />
                        <Bar dataKey="mean_score_hospital" name="Bệnh viện/Y tế" fill="#dc2626" radius={[4, 4, 0, 0]} />
                        <Bar dataKey="mean_score_bus" name="Trạm buýt" fill="#059669" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                <div className="lg:col-span-5 bg-slate-50 rounded-xl p-3.5 border border-slate-200">
                  <div className="text-xs font-bold text-slate-800 mb-2">
                    Biểu đồ Radar: So sánh 3 Tiêu chí giữa 3 Phường mới
                  </div>
                  <div className="h-72">
                    <ResponsiveContainer width="100%" height="100%">
                      <RadarChart data={radarData}>
                        <PolarGrid stroke="#cbd5e1" />
                        <PolarAngleAxis dataKey="metric" tick={{ fontSize: 11, fontWeight: 600 }} />
                        <PolarRadiusAxis domain={[0, 100]} tick={{ fontSize: 10 }} />
                        {rankedWards.map((w, idx) => {
                          const c = radarColors[idx % radarColors.length]
                          return (
                            <Radar
                              key={w.ward_id}
                              name={`#${w.rank_live} ${w.ward_name}`}
                              dataKey={w.ward_name}
                              stroke={c}
                              fill={c}
                              fillOpacity={0.2}
                            />
                          )
                        })}
                        <Legend wrapperStyle={{ fontSize: 11 }} />
                        <Tooltip />
                      </RadarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              </div>

              <div className="overflow-x-auto rounded-xl border border-slate-200">
                <table className="w-full text-xs text-left">
                  <thead className="bg-slate-100 text-slate-700 font-bold">
                    <tr>
                      <th className="px-3 py-2.5">Hạng</th>
                      <th className="px-3 py-2.5">Phường</th>
                      <th className="px-3 py-2.5 text-right">DT (km²)</th>
                      <th className="px-3 py-2.5 text-right">Trường / Y tế / Buýt</th>
                      <th className="px-3 py-2.5 text-right">TB Trường (m)</th>
                      <th className="px-3 py-2.5 text-right">TB Y tế (m)</th>
                      <th className="px-3 py-2.5 text-right">TB Buýt (m)</th>
                      <th className="px-3 py-2.5 text-right">CAI Hiện tại</th>
                      <th className="px-3 py-2.5 text-right">% Vùng lõm</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {rankedWards.map((w) => (
                      <tr key={w.ward_id} className="hover:bg-blue-50/50">
                        <td className="px-3 py-2 font-bold text-slate-900">#{w.rank_live}</td>
                        <td className="px-3 py-2 font-semibold text-slate-900">{w.ward_name}</td>
                        <td className="px-3 py-2 text-right">{w.area_km2.toFixed(2)}</td>
                        <td className="px-3 py-2 text-right font-mono">
                          {w.count_school} / {w.count_hospital} / {w.count_bus}
                        </td>
                        <td className="px-3 py-2 text-right">{Math.round(w.mean_dist_school_net_m)} m</td>
                        <td className="px-3 py-2 text-right">{Math.round(w.mean_dist_hospital_net_m)} m</td>
                        <td className="px-3 py-2 text-right">{Math.round(w.mean_dist_bus_net_m)} m</td>
                        <td className="px-3 py-2 text-right font-extrabold text-slate-900">{w.cai_live}</td>
                        <td className="px-3 py-2 text-right font-semibold text-rose-700">{w.pct_area_underserved}%</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}

          {tab === 'methods' && (
            <div className="space-y-4">
              <div className="rounded-xl bg-blue-50/80 border border-blue-100 p-3.5 text-xs text-slate-700 leading-relaxed flex gap-2.5">
                <Layers className="w-4 h-4 text-blue-600 shrink-0 mt-0.5" />
                <div>
                  <strong>Phát hiện học thuật cốt lõi:</strong> Phương pháp vẽ vòng tròn <em>Euclidean Buffer</em> bỏ qua
                  cấu trúc Topology mạng lưới đường phố, ngõ cụt, đường một chiều và rào chắn đô thị (Vành đai 3, sông Tô Lịch),
                  dẫn đến <strong>đánh giá quá cao (overestimation)</strong> phạm vi tiếp cận thực tế so với <em>Network Isochrone</em>.
                </div>
              </div>

              <div className="h-72 bg-slate-50 rounded-xl p-3.5 border border-slate-200">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={summary.buffer_vs_network.map((r) => ({
                      ...r,
                      label: `${r.facility_type} (${r.threshold_m}m)`,
                    }))}
                    margin={{ top: 10, right: 20, left: -10, bottom: 20 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="label" tick={{ fontSize: 11 }} angle={-12} textAnchor="end" interval={0} />
                    <YAxis domain={[0, 100]} unit="%" tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: 11, paddingTop: 8 }} />
                    <Bar dataKey="buffer_pct" name="Euclidean Buffer (Đường chim bay %)" fill="#f87171" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="network_pct" name="Network Isochrone (Đường thực tế %)" fill="#10b981" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>

              <div className="overflow-x-auto rounded-xl border border-slate-200">
                <table className="w-full text-xs text-left">
                  <thead className="bg-slate-100 text-slate-700 font-bold">
                    <tr>
                      <th className="px-3 py-2.5">Nhóm tiện ích</th>
                      <th className="px-3 py-2.5 text-right">Ngưỡng bán kính</th>
                      <th className="px-3 py-2.5 text-right">Buffer (km² / %)</th>
                      <th className="px-3 py-2.5 text-right">Mạng đường (km² / %)</th>
                      <th className="px-3 py-2.5 text-right text-rose-700">Mức Buffer đánh giá quá cao</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {summary.buffer_vs_network.map((r, i) => (
                      <tr key={i} className="hover:bg-slate-50">
                        <td className="px-3 py-2 font-semibold text-slate-900">{r.facility_type}</td>
                        <td className="px-3 py-2 text-right font-mono">{r.threshold_m} m</td>
                        <td className="px-3 py-2 text-right">
                          {r.buffer_area_km2.toFixed(2)} km² ({r.buffer_pct}%)
                        </td>
                        <td className="px-3 py-2 text-right font-semibold text-emerald-700">
                          {r.network_area_km2.toFixed(2)} km² ({r.network_pct}%)
                        </td>
                        <td className="px-3 py-2 text-right font-bold text-rose-700">+{r.overestimation_pct}%</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {tab === 'zones' && (
            <div className="space-y-3">
              <div className="rounded-xl bg-rose-50 border border-rose-200 p-3.5 text-xs text-rose-900 flex gap-2.5">
                <AlertTriangle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
                <span>
                  Các cụm vùng lõm có chỉ số <strong>CAI &lt; 50</strong> hoặc vượt đồng thời ≥ 2 ngưỡng chuẩn QCVN 01:2021/BXD.
                  Nhấn <strong>"Xem trên bản đồ"</strong> để bay thẳng đến vị trí ưu tiên quy hoạch.
                </span>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                {summary.underserved_zones.map((z) => (
                  <div
                    key={z.zone_id}
                    className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm flex flex-col justify-between gap-3"
                  >
                    <div>
                      <div className="flex items-center justify-between">
                        <span className="px-2.5 py-0.5 rounded-full bg-rose-700 text-white text-xs font-bold">
                          {z.zone_id}
                        </span>
                        <span className="text-xs font-bold text-rose-700">CAI: {z.mean_cai}/100</span>
                      </div>
                      <h4 className="text-sm font-bold text-slate-900 mt-2">Phường {z.ward_name}</h4>
                      <div className="text-xs text-slate-600 mt-1 space-y-1">
                        <div>
                          Diện tích cụm lõm: <strong>{z.area_ha} ha</strong>
                        </div>
                        <div>
                          Thiếu hụt chính: <strong className="text-rose-700">{z.main_deficit}</strong>
                        </div>
                        <div className="font-mono text-[11px] text-slate-500">
                          {z.center_lat.toFixed(5)}, {z.center_lon.toFixed(5)}
                        </div>
                      </div>
                    </div>

                    <button
                      type="button"
                      onClick={() => {
                        onFlyToZone(z.center_lat, z.center_lon, `Cụm vùng lõm ${z.zone_id} (${z.ward_name})`)
                        onClose()
                      }}
                      className="w-full inline-flex items-center justify-center gap-1.5 py-2 px-3 rounded-xl bg-slate-900 hover:bg-blue-600 text-white text-xs font-semibold transition-colors"
                    >
                      <Navigation className="w-3.5 h-3.5" />
                      Xem trên bản đồ
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
