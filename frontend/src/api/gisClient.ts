import type { PointQueryResult, SummaryPayload } from '../types/gis'

const API_BASE = '/api'

async function fetchJson<T>(url: string): Promise<T> {
  const res = await fetch(url)
  if (!res.ok) {
    throw new Error(`HTTP ${res.status} when fetching ${url}`)
  }
  return res.json() as Promise<T>
}

export const gisApi = {
  getSummary: () => fetchJson<SummaryPayload>(`${API_BASE}/stats/summary`),
  getDistrict: () => fetchJson<GeoJSON.FeatureCollection>(`${API_BASE}/layers/district`),
  getWards: () => fetchJson<GeoJSON.FeatureCollection>(`${API_BASE}/layers/wards`),
  getPois: () => fetchJson<GeoJSON.FeatureCollection>(`${API_BASE}/layers/pois`),
  getGrid: () => fetchJson<GeoJSON.FeatureCollection>(`${API_BASE}/layers/grid`),
  getAnalysisLayer: (kind: 'buffers' | 'isochrones' | 'voronoi' | 'underserved') =>
    fetchJson<GeoJSON.FeatureCollection>(`${API_BASE}/layers/analysis/${kind}`),
  queryPoint: (lat: number, lon: number) =>
    fetchJson<PointQueryResult>(`${API_BASE}/query/point?lat=${lat.toFixed(6)}&lon=${lon.toFixed(6)}`),
}
