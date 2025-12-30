'use client';

import { useState } from 'react';
import {
  MapPin,
  TrendingUp,
  Navigation,
  Shield,
  BarChart3,
  ChevronDown,
  ChevronUp,
  X,
} from 'lucide-react';

import { useFullAnalytics } from '@/hooks/useAnalytics';
import type {
  FullAnalyticsRequest,
  FullAnalyticsResponse,
  BusinessType,
  TravelMode,
} from '@/types/analytics';
import {
  getGradeColor,
  getScoreColor,
  getRiskLevelColor,
  formatNumber,
  formatConfidence,
  BUSINESS_TYPE_OPTIONS,
  TRAVEL_MODE_OPTIONS,
} from '@/types/analytics';

interface AnalyticsDashboardProps {
  location?: { lat: number; lng: number };
  onLocationSelect?: () => void;
  onCatchmentGenerated?: (polygon: GeoJSON.Polygon | GeoJSON.MultiPolygon) => void;
  onClose?: () => void;
}

export function AnalyticsDashboard({
  location,
  onLocationSelect,
  onCatchmentGenerated,
  onClose,
}: AnalyticsDashboardProps) {
  const [businessType, setBusinessType] = useState<BusinessType>('coffee_shop');
  const [travelMode, setTravelMode] = useState<TravelMode>('drive');
  const [catchmentMinutes, setCatchmentMinutes] = useState(10);
  const [radiusMeters, setRadiusMeters] = useState(1000);
  const [showAdvanced, setShowAdvanced] = useState(false);

  const { mutate, data, isPending, error, reset } = useFullAnalytics();

  const handleAnalyze = () => {
    if (!location) return;

    const request: FullAnalyticsRequest = {
      lat: location.lat,
      lng: location.lng,
      business_type: businessType,
      include_site_score: true,
      include_catchment: true,
      include_demand: true,
      include_risk: true,
      catchment_mode: travelMode,
      catchment_minutes: catchmentMinutes,
      radius_meters: radiusMeters,
    };

    mutate(request, {
      onSuccess: (result) => {
        if (onCatchmentGenerated && result.catchment?.polygon) {
          onCatchmentGenerated(result.catchment.polygon);
        }
      },
    });
  };

  return (
    <div className="bg-white rounded-lg shadow-lg border overflow-hidden max-h-[80vh] flex flex-col">
      {/* Header */}
      <div className="flex items-center justify-between p-4 border-b bg-gradient-to-r from-blue-600 to-purple-600">
        <div className="flex items-center gap-2 text-white">
          <BarChart3 className="w-5 h-5" />
          <h2 className="font-semibold text-lg">Location Analytics</h2>
        </div>
        {onClose && (
          <button
            onClick={onClose}
            className="text-white/80 hover:text-white"
          >
            <X className="w-5 h-5" />
          </button>
        )}
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {/* Input Controls */}
        <div className="space-y-4">
          {/* Location */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Location
            </label>
            {location ? (
              <div className="text-sm bg-gray-50 p-2 rounded border flex items-center gap-2">
                <MapPin className="w-4 h-4 text-gray-400" />
                {location.lat.toFixed(6)}, {location.lng.toFixed(6)}
              </div>
            ) : (
              <button
                onClick={onLocationSelect}
                className="w-full text-left text-sm bg-gray-50 p-2 rounded border text-gray-500 hover:bg-gray-100 flex items-center gap-2"
              >
                <MapPin className="w-4 h-4" />
                Click on map to select location
              </button>
            )}
          </div>

          {/* Business Type */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Business Type
            </label>
            <select
              value={businessType}
              onChange={(e) => setBusinessType(e.target.value as BusinessType)}
              className="w-full p-2 border rounded-md text-sm"
            >
              {BUSINESS_TYPE_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          {/* Advanced Options Toggle */}
          <button
            onClick={() => setShowAdvanced(!showAdvanced)}
            className="flex items-center gap-1 text-sm text-gray-600 hover:text-gray-800"
          >
            {showAdvanced ? (
              <ChevronUp className="w-4 h-4" />
            ) : (
              <ChevronDown className="w-4 h-4" />
            )}
            Advanced Options
          </button>

          {/* Advanced Options */}
          {showAdvanced && (
            <div className="space-y-4 p-3 bg-gray-50 rounded-lg">
              {/* Travel Mode */}
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  Catchment Travel Mode
                </label>
                <div className="grid grid-cols-4 gap-2">
                  {TRAVEL_MODE_OPTIONS.map((opt) => (
                    <button
                      key={opt.value}
                      onClick={() => setTravelMode(opt.value)}
                      className={`px-2 py-1.5 text-xs rounded-md border transition-colors ${
                        travelMode === opt.value
                          ? 'bg-blue-600 text-white border-blue-600'
                          : 'bg-white text-gray-700 border-gray-300 hover:bg-gray-50'
                      }`}
                    >
                      {opt.label}
                    </button>
                  ))}
                </div>
              </div>

              {/* Catchment Time */}
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  Catchment Time: {catchmentMinutes} min
                </label>
                <input
                  type="range"
                  min={5}
                  max={30}
                  step={5}
                  value={catchmentMinutes}
                  onChange={(e) => setCatchmentMinutes(parseInt(e.target.value))}
                  className="w-full"
                />
              </div>

              {/* Analysis Radius */}
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  Analysis Radius: {radiusMeters}m
                </label>
                <input
                  type="range"
                  min={100}
                  max={5000}
                  step={100}
                  value={radiusMeters}
                  onChange={(e) => setRadiusMeters(parseInt(e.target.value))}
                  className="w-full"
                />
              </div>
            </div>
          )}

          {/* Analyze Button */}
          <button
            onClick={handleAnalyze}
            disabled={!location || isPending}
            className="w-full bg-gradient-to-r from-blue-600 to-purple-600 text-white py-3 px-4 rounded-md hover:from-blue-700 hover:to-purple-700 disabled:from-gray-300 disabled:to-gray-300 disabled:cursor-not-allowed font-medium"
          >
            {isPending ? 'Analyzing...' : 'Run Full Analysis'}
          </button>
        </div>

        {/* Error */}
        {error && (
          <div className="bg-red-50 text-red-700 p-3 rounded-md text-sm">
            {error.message}
          </div>
        )}

        {/* Results */}
        {data && <FullAnalyticsResults data={data} />}
      </div>
    </div>
  );
}

function FullAnalyticsResults({ data }: { data: FullAnalyticsResponse }) {
  return (
    <div className="space-y-4">
      {/* Summary */}
      <div className="bg-gradient-to-r from-blue-50 to-purple-50 rounded-lg p-4">
        <h3 className="font-semibold text-gray-800 mb-2">Executive Summary</h3>
        <p className="text-sm text-gray-600">{data.summary}</p>
      </div>

      {/* Quick Stats Grid */}
      <div className="grid grid-cols-2 gap-3">
        {data.site_score && (
          <QuickStatCard
            icon={<MapPin className="w-4 h-4" />}
            label="Site Score"
            value={data.site_score.score.toString()}
            sublabel={data.site_score.grade}
            color={getGradeColor(data.site_score.grade)}
          />
        )}
        {data.demand && (
          <QuickStatCard
            icon={<TrendingUp className="w-4 h-4" />}
            label="Daily Visitors"
            value={formatNumber(data.demand.daily_visitors)}
            sublabel={formatConfidence(data.demand.confidence)}
            color="#8b5cf6"
          />
        )}
        {data.catchment && (
          <QuickStatCard
            icon={<Navigation className="w-4 h-4" />}
            label="Catchment"
            value={`${data.catchment.area_sq_km.toFixed(1)} km²`}
            sublabel={
              data.catchment.population
                ? `${formatNumber(data.catchment.population)} people`
                : undefined
            }
            color="#22c55e"
          />
        )}
        {data.risk && (
          <QuickStatCard
            icon={<Shield className="w-4 h-4" />}
            label="Risk Level"
            value={data.risk.overall_level.toUpperCase()}
            sublabel={`Score: ${data.risk.overall_score}`}
            color={getRiskLevelColor(data.risk.overall_level)}
          />
        )}
      </div>

      {/* Detailed Sections */}
      <AnalyticsAccordion
        title="Site Selection"
        icon={<MapPin className="w-4 h-4" />}
        data={data.site_score}
        renderContent={(siteScore) => (
          <div className="space-y-3">
            {siteScore.factors.map((factor) => (
              <div key={factor.name} className="flex items-center justify-between">
                <span className="text-sm text-gray-600 capitalize">
                  {factor.name.replace(/_/g, ' ')}
                </span>
                <div className="flex items-center gap-2">
                  <div className="w-24 h-2 bg-gray-200 rounded-full overflow-hidden">
                    <div
                      className="h-full"
                      style={{
                        width: `${factor.score}%`,
                        backgroundColor: getScoreColor(factor.score),
                      }}
                    />
                  </div>
                  <span
                    className="text-sm font-medium w-8"
                    style={{ color: getScoreColor(factor.score) }}
                  >
                    {factor.score}
                  </span>
                </div>
              </div>
            ))}
          </div>
        )}
      />

      <AnalyticsAccordion
        title="Risk Assessment"
        icon={<Shield className="w-4 h-4" />}
        data={data.risk}
        renderContent={(risk) => (
          <div className="space-y-2">
            {[risk.flood_risk, risk.crime_risk, risk.competition_risk].map(
              (r) => (
                <div
                  key={r.category}
                  className="flex items-center justify-between p-2 bg-gray-50 rounded"
                >
                  <span className="text-sm text-gray-600 capitalize">
                    {r.category} Risk
                  </span>
                  <span
                    className="text-sm font-medium px-2 py-0.5 rounded"
                    style={{
                      backgroundColor: `${getRiskLevelColor(r.level)}20`,
                      color: getRiskLevelColor(r.level),
                    }}
                  >
                    {r.level}
                  </span>
                </div>
              )
            )}
          </div>
        )}
      />
    </div>
  );
}

function QuickStatCard({
  icon,
  label,
  value,
  sublabel,
  color,
}: {
  icon: React.ReactNode;
  label: string;
  value: string;
  sublabel?: string;
  color: string;
}) {
  return (
    <div className="bg-white border rounded-lg p-3">
      <div className="flex items-center gap-1.5 text-gray-500 mb-1">
        {icon}
        <span className="text-xs">{label}</span>
      </div>
      <div className="text-xl font-bold" style={{ color }}>
        {value}
      </div>
      {sublabel && (
        <div className="text-xs text-gray-500">{sublabel}</div>
      )}
    </div>
  );
}

function AnalyticsAccordion<T>({
  title,
  icon,
  data,
  renderContent,
}: {
  title: string;
  icon: React.ReactNode;
  data: T | undefined | null;
  renderContent: (data: T) => React.ReactNode;
}) {
  const [expanded, setExpanded] = useState(false);

  if (!data) return null;

  return (
    <div className="border rounded-lg overflow-hidden">
      <button
        onClick={() => setExpanded(!expanded)}
        className="w-full flex items-center justify-between p-3 bg-gray-50 hover:bg-gray-100 transition-colors"
      >
        <div className="flex items-center gap-2 text-gray-700">
          {icon}
          <span className="font-medium text-sm">{title}</span>
        </div>
        {expanded ? (
          <ChevronUp className="w-4 h-4 text-gray-400" />
        ) : (
          <ChevronDown className="w-4 h-4 text-gray-400" />
        )}
      </button>
      {expanded && <div className="p-3 border-t">{renderContent(data)}</div>}
    </div>
  );
}

export default AnalyticsDashboard;
