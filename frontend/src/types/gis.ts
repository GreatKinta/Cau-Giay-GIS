export type FacilityType = 'school' | 'hospital' | 'bus'

export type BaseMapId = 'bright' | 'liberty3d' | 'positron' | 'satellite'

export type AnalysisOverlayMode =
  | 'cai'
  | 'school'
  | 'hospital'
  | 'bus'
  | 'voronoi'
  | 'buffer_vs_network'
  | 'none'

export type ScenarioKey = 'balanced' | 'young_family' | 'elderly' | 'student' | 'custom'

export interface Weights {
  school: number
  hospital: number
  bus: number
}

export interface FacilitySpec {
  type_code: FacilityType
  type_name: string
  travel_mode: 'walk' | 'drive'
  speed_m_per_min: number
  threshold_good_m: number
  threshold_std_m: number
  threshold_max_m: number
  sigma_m: number
  default_weight: number
  color: string
}

export interface ScenarioSpec {
  label: string
  description: string
  weights: Weights
}

export interface Landmark {
  name: string
  lat: number
  lon: number
}

export interface WardRecord {
  ward_id: string
  ward_name: string
  area_km2: number
  population_est: number
  count_school: number
  count_hospital: number
  count_bus: number
  poi_density_per_km2: number
  mean_dist_school_net_m: number
  mean_dist_school_euc_m: number
  mean_dist_hospital_net_m: number
  mean_dist_hospital_euc_m: number
  mean_dist_bus_net_m: number
  mean_dist_bus_euc_m: number
  mean_score_school: number
  mean_score_hospital: number
  mean_score_bus: number
  mean_cai_balanced: number
  mean_cai_young_family: number
  mean_cai_elderly: number
  mean_cai_student: number
  pct_area_underserved: number
  pct_school_std_buf: number
  pct_school_std_net: number
  overest_school_pct: number
  pct_hospital_std_buf: number
  pct_hospital_std_net: number
  overest_hospital_pct: number
  pct_bus_std_buf: number
  pct_bus_std_net: number
  overest_bus_pct: number
  rank_accessibility: number
}

export interface BufferComparisonRow {
  facility_type: string
  threshold_m: number
  buffer_area_km2: number
  buffer_pct: number
  network_area_km2: number
  network_pct: number
  overestimation_pct: number
}

export interface UnderservedZoneRecord {
  zone_id: string
  ward_name: string
  area_ha: number
  mean_cai: number
  main_deficit: string
  center_lat: number
  center_lon: number
}

export interface SummaryPayload {
  center: { lat: number; lon: number }
  district_metrics: {
    total_area_km2: number
    ward_count: number
    grid_cell_count: number
    poi_counts_in_district: Record<FacilityType, number>
    poi_counts_total_with_buffer: Record<FacilityType, number>
    mean_cai_balanced: number
    mean_dist_school_m: number
    mean_dist_hospital_m: number
    mean_dist_bus_m: number
    underserved_threshold: number
  }
  wards: WardRecord[]
  buffer_vs_network: BufferComparisonRow[]
  underserved_zones: UnderservedZoneRecord[]
  landmarks: Landmark[]
  scenarios: Record<Exclude<ScenarioKey, 'custom'>, ScenarioSpec>
  facility_specs: Record<FacilityType, FacilitySpec>
}

export interface NearestFacilityDetail {
  poi_id: string
  name: string
  type_name: string
  ward_name: string
  in_cau_giay: boolean
  dist_net_m: number
  dist_euc_m: number
  time_min: number
  travel_mode: 'walk' | 'drive'
  score: number
  meets_qcvn: boolean
  threshold_std_m: number
  lat: number
  lon: number
  color: string
}

export interface PointQueryResult {
  in_district: boolean
  lat: number
  lon: number
  ward_id: string | null
  ward_name: string
  label?: string
  scores: {
    school: number
    hospital: number
    bus: number
    cai_balanced: number
    cai_young_family: number
    cai_elderly: number
    cai_student: number
  } | null
  nearest: Partial<Record<FacilityType, NearestFacilityDetail>>
  routes_geojson: GeoJSON.FeatureCollection
}

export interface SearchableItem {
  id: string
  name: string
  subtitle: string
  category: 'landmark' | 'ward' | FacilityType
  lat: number
  lon: number
  ward_name?: string
}
