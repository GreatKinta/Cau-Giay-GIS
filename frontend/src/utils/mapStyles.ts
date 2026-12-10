import type { StyleSpecification } from 'maplibre-gl'
import type { BaseMapId } from '../types/gis'

export interface BaseMapOption {
  id: BaseMapId
  name: string
  shortLabel: string
  description: string
  previewGradient: string
  style: string | StyleSpecification
  defaultPitch: number
}

// High-resolution Esri World Imagery + Reference Road/Place Overlay (no API key required)
const SATELLITE_STYLE: StyleSpecification = {
  version: 8,
  name: 'Esri Satellite Hybrid',
  glyphs: 'https://tiles.openfreemap.org/fonts/{fontstack}/{range}.pbf',
  sources: {
    'esri-imagery': {
      type: 'raster',
      tiles: [
        'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
      ],
      tileSize: 256,
      maxzoom: 19,
      attribution: 'Imagery © Esri, Maxar, Earthstar Geographics',
    },
    'esri-labels': {
      type: 'raster',
      tiles: [
        'https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}',
      ],
      tileSize: 256,
      maxzoom: 19,
    },
  },
  layers: [
    {
      id: 'esri-satellite-base',
      type: 'raster',
      source: 'esri-imagery',
      minzoom: 0,
      maxzoom: 20,
    },
    {
      id: 'esri-hybrid-labels',
      type: 'raster',
      source: 'esri-labels',
      minzoom: 0,
      maxzoom: 20,
      paint: {
        'raster-opacity': 0.85,
      },
    },
  ],
}

export const BASEMAP_OPTIONS: BaseMapOption[] = [
  {
    id: 'bright',
    name: 'Bản đồ Chi tiết',
    shortLabel: 'Mặc định',
    description: 'Vector sắc nét kiểu Google Maps / VietMap, đầy đủ tên phố & hẻm',
    previewGradient: 'linear-gradient(135deg, #f8fafc 0%, #fef3c7 50%, #bbf7d0 100%)',
    style: 'https://tiles.openfreemap.org/styles/bright',
    defaultPitch: 0,
  },
  {
    id: 'liberty3d',
    name: 'Bản đồ 3D',
    shortLabel: '3D Phố',
    description: 'Hiển thị khối tòa nhà 3D chân thực quanh quận Cầu Giấy',
    previewGradient: 'linear-gradient(135deg, #e0f2fe 0%, #c7d2fe 50%, #cbd5e1 100%)',
    style: 'https://tiles.openfreemap.org/styles/liberty',
    defaultPitch: 52,
  },
  {
    id: 'positron',
    name: 'Nền Phân tích',
    shortLabel: 'GIS Sáng',
    description: 'Nền tối giản làm nổi bật lớp lưới CAI, Voronoi và Isochrone',
    previewGradient: 'linear-gradient(135deg, #f8fafc 0%, #e2e8f0 100%)',
    style: 'https://tiles.openfreemap.org/styles/positron',
    defaultPitch: 0,
  },
  {
    id: 'satellite',
    name: 'Ảnh Vệ tinh',
    shortLabel: 'Vệ tinh',
    description: 'Ảnh vệ tinh độ phân giải cao kết hợp tên địa danh',
    previewGradient: 'linear-gradient(135deg, #14532d 0%, #1e3a5f 55%, #334155 100%)',
    style: SATELLITE_STYLE,
    defaultPitch: 0,
  },
]

export function normalizeVietnamese(text: string): string {
  return text
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/đ/g, 'd')
    .trim()
}

export function getCaiColor(score: number): string {
  if (score >= 85) return '#15803d'
  if (score >= 70) return '#65a30d'
  if (score >= 55) return '#eab308'
  if (score >= 40) return '#f97316'
  return '#dc2626'
}

export function getCaiLabel(score: number): string {
  if (score >= 85) return 'Rất tốt'
  if (score >= 70) return 'Tốt'
  if (score >= 55) return 'Khá'
  if (score >= 40) return 'Trung bình'
  return 'Vùng lõm'
}
