import React, { useMemo, useRef, useState } from 'react'
import {
  AlertTriangle,
  BarChart3,
  Bus,
  GraduationCap,
  Hospital,
  Layers,
  MapPin,
  Menu,
  Search,
  SlidersHorizontal,
  X,
} from 'lucide-react'
import type { AnalysisOverlayMode, FacilityType, SearchableItem } from '../types/gis'
import { normalizeVietnamese } from '../utils/mapStyles'

interface SearchHeaderProps {
  drawerOpen: boolean
  onToggleDrawer: () => void
  searchableItems: SearchableItem[]
  onSelectSearchItem: (item: SearchableItem) => void
  visiblePois: Record<FacilityType, boolean>
  onTogglePoi: (cat: FacilityType) => void
  poiCounts: Record<FacilityType, number>
  overlayMode: AnalysisOverlayMode
  onChangeOverlayMode: (mode: AnalysisOverlayMode) => void
  showUnderserved: boolean
  onToggleUnderserved: () => void
  onOpenAnalytics: () => void
  selectedWard: string
  wardNames: string[]
  onSelectWard: (ward: string) => void
}

export const SearchHeader: React.FC<SearchHeaderProps> = ({
  drawerOpen,
  onToggleDrawer,
  searchableItems,
  onSelectSearchItem,
  visiblePois,
  onTogglePoi,
  poiCounts,
  overlayMode,
  onChangeOverlayMode,
  showUnderserved,
  onToggleUnderserved,
  onOpenAnalytics,
  selectedWard,
  wardNames,
  onSelectWard,
}) => {
  const [query, setQuery] = useState('')
  const [focused, setFocused] = useState(false)
  const inputRef = useRef<HTMLInputElement>(null)

  const suggestions = useMemo(() => {
    const q = normalizeVietnamese(query)
    if (!q) {
      // Show landmarks first when search bar is focused & empty
      return searchableItems.filter((it) => it.category === 'landmark').slice(0, 6)
    }
    return searchableItems
      .filter((it) => {
        const target = normalizeVietnamese(`${it.name} ${it.subtitle}`)
        return target.includes(q)
      })
      .slice(0, 10)
  }, [query, searchableItems])

  const getCategoryBadge = (cat: SearchableItem['category']) => {
    switch (cat) {
      case 'landmark':
        return { icon: <MapPin className="w-4 h-4 text-rose-600" />, bg: 'bg-rose-50' }
      case 'ward':
        return { icon: <Layers className="w-4 h-4 text-indigo-600" />, bg: 'bg-indigo-50' }
      case 'school':
        return { icon: <GraduationCap className="w-4 h-4 text-blue-600" />, bg: 'bg-blue-50' }
      case 'hospital':
        return { icon: <Hospital className="w-4 h-4 text-red-600" />, bg: 'bg-red-50' }
      case 'bus':
        return { icon: <Bus className="w-4 h-4 text-emerald-600" />, bg: 'bg-emerald-50' }
    }
  }

  return (
    <div className="pointer-events-none fixed top-3 left-3 right-3 z-30 flex items-center justify-between gap-2">
      {/* Left group: Single-row Google Maps-style Search Box + Category Filter Pills */}
      <div className="pointer-events-auto flex items-center gap-2 min-w-0 flex-1">
        {/* Floating Search Bar */}
        <div className="relative w-[348px] shrink-0 max-w-[88vw]">
          <div className="flex items-center bg-white rounded-full shadow-map border border-slate-200 px-2 py-1.5 transition-shadow focus-within:shadow-map-lg focus-within:border-blue-400">
            <button
              type="button"
              onClick={onToggleDrawer}
              title={drawerOpen ? 'Thu gọn bảng điều khiển' : 'Mở bảng điều khiển'}
              className="p-2 rounded-full text-slate-600 hover:bg-slate-100 hover:text-slate-900 transition-colors"
            >
              <Menu className="w-5 h-5" />
            </button>

            <input
              ref={inputRef}
              type="text"
              value={query}
              onFocus={() => setFocused(true)}
              onBlur={() => setTimeout(() => setFocused(false), 180)}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Tìm trường học, bệnh viện, trạm buýt, ĐH Điện Lực..."
              className="flex-1 bg-transparent px-2 text-sm text-slate-800 placeholder-slate-400 focus:outline-none"
            />

            {query ? (
              <button
                type="button"
                onClick={() => {
                  setQuery('')
                  inputRef.current?.focus()
                }}
                className="p-1.5 rounded-full text-slate-400 hover:text-slate-700 hover:bg-slate-100"
              >
                <X className="w-4 h-4" />
              </button>
            ) : (
              <div className="p-2 text-blue-600">
                <Search className="w-4 h-4" />
              </div>
            )}
          </div>

          {/* Autocomplete Dropdown */}
          {focused && suggestions.length > 0 && (
            <div className="absolute left-0 right-0 mt-2 bg-white rounded-2xl shadow-map-lg border border-slate-200 overflow-hidden z-50">
              <div className="px-3.5 py-2 bg-slate-50/90 border-b border-slate-100 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                {query ? `Kết quả tìm kiếm (${suggestions.length})` : 'Địa điểm kiểm chứng tiêu biểu tại Cầu Giấy'}
              </div>
              <div className="max-h-72 overflow-y-auto custom-scroll divide-y divide-slate-100">
                {suggestions.map((item) => {
                  const badge = getCategoryBadge(item.category)
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onMouseDown={(e) => {
                        e.preventDefault()
                        onSelectSearchItem(item)
                        setQuery(item.name)
                        setFocused(false)
                      }}
                      className="w-full flex items-center gap-3 px-3.5 py-2.5 text-left hover:bg-blue-50/70 transition-colors"
                    >
                      <div className={`w-8 h-8 rounded-full flex items-center justify-center shrink-0 ${badge.bg}`}>
                        {badge.icon}
                      </div>
                      <div className="min-w-0 flex-1">
                        <div className="text-sm font-medium text-slate-800 truncate">{item.name}</div>
                        <div className="text-xs text-slate-500 truncate">{item.subtitle}</div>
                      </div>
                    </button>
                  )
                })}
              </div>
            </div>
          )}
        </div>

        {/* Floating Quick Category & GIS Overlay Pills (strictly single-row, never wraps over left drawer) */}
        <div className="hidden md:flex items-center gap-1.5 overflow-x-auto no-scrollbar py-0.5 min-w-0">
          <button
            type="button"
            onClick={() => onTogglePoi('school')}
            className={`shrink-0 inline-flex items-center gap-1 px-2.5 py-1.5 rounded-full text-xs font-semibold shadow-map border transition-all ${
              visiblePois.school
                ? 'bg-blue-600 text-white border-blue-700'
                : 'bg-white/95 text-slate-700 border-slate-200 hover:bg-slate-50'
            }`}
          >
            <GraduationCap className="w-3.5 h-3.5" />
            Trường <span className="opacity-80">({poiCounts.school})</span>
          </button>

          <button
            type="button"
            onClick={() => onTogglePoi('hospital')}
            className={`shrink-0 inline-flex items-center gap-1 px-2.5 py-1.5 rounded-full text-xs font-semibold shadow-map border transition-all ${
              visiblePois.hospital
                ? 'bg-red-600 text-white border-red-700'
                : 'bg-white/95 text-slate-700 border-slate-200 hover:bg-slate-50'
            }`}
          >
            <Hospital className="w-3.5 h-3.5" />
            Y tế <span className="opacity-80">({poiCounts.hospital})</span>
          </button>

          <button
            type="button"
            onClick={() => onTogglePoi('bus')}
            className={`shrink-0 inline-flex items-center gap-1 px-2.5 py-1.5 rounded-full text-xs font-semibold shadow-map border transition-all ${
              visiblePois.bus
                ? 'bg-emerald-600 text-white border-emerald-700'
                : 'bg-white/95 text-slate-700 border-slate-200 hover:bg-slate-50'
            }`}
          >
            <Bus className="w-3.5 h-3.5" />
            Buýt <span className="opacity-80">({poiCounts.bus})</span>
          </button>

          <button
            type="button"
            onClick={() => onChangeOverlayMode(overlayMode === 'cai' ? 'none' : 'cai')}
            className={`shrink-0 inline-flex items-center gap-1 px-2.5 py-1.5 rounded-full text-xs font-semibold shadow-map border transition-all ${
              overlayMode === 'cai'
                ? 'bg-slate-900 text-white border-slate-900'
                : 'bg-white/95 text-slate-700 border-slate-200 hover:bg-slate-50'
            }`}
          >
            <SlidersHorizontal className="w-3.5 h-3.5" />
            Lưới CAI
          </button>

          <button
            type="button"
            onClick={onToggleUnderserved}
            className={`shrink-0 inline-flex items-center gap-1 px-2.5 py-1.5 rounded-full text-xs font-semibold shadow-map border transition-all ${
              showUnderserved
                ? 'bg-rose-700 text-white border-rose-800'
                : 'bg-white/95 text-slate-700 border-slate-200 hover:bg-slate-50'
            }`}
          >
            <AlertTriangle className="w-3.5 h-3.5" />
            Vùng lõm
          </button>

          {/* Ward quick selector pill */}
          <select
            value={selectedWard}
            onChange={(e) => onSelectWard(e.target.value)}
            aria-label="Lọc theo phường"
            className="shrink-0 px-2.5 py-1.5 rounded-full text-xs font-semibold bg-white/95 text-slate-700 border border-slate-200 shadow-map hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-blue-500 cursor-pointer"
          >
            <option value="ALL">3 phường</option>
            {wardNames.map((w) => (
              <option key={w} value={w}>
                P. {w}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Right Action Button: Open Analytics Dashboard */}
      <div className="pointer-events-auto flex items-center gap-2 shrink-0">
        <button
          type="button"
          onClick={onOpenAnalytics}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-full bg-white text-slate-800 hover:bg-blue-600 hover:text-white border border-slate-200 shadow-map text-xs font-semibold transition-colors"
        >
          <BarChart3 className="w-4 h-4" />
          Thống kê 3 Phường
        </button>
      </div>
    </div>
  )
}
