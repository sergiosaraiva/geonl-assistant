'use client';

import { useState } from 'react';
import { MapPin, TrendingUp, AlertCircle, CheckCircle } from 'lucide-react';

import { useSiteScore } from '@/hooks/useAnalytics';
import type {
  SiteScoreRequest,
  SiteScoreResponse,
  ScoreFactor,
  BusinessType,
} from '@/types/analytics';
import {
  getGradeColor,
  getScoreColor,
  BUSINESS_TYPE_OPTIONS,
} from '@/types/analytics';

interface SiteScorePanelProps {
  location?: { lat: number; lng: number };
  onLocationSelect?: () => void;
}

export function SiteScorePanel({
  location,
  onLocationSelect,
}: SiteScorePanelProps) {
  const [businessType, setBusinessType] = useState<BusinessType>('coffee_shop');
  const [radiusMeters, setRadiusMeters] = useState(1000);
  const { mutate, data, isPending, error, reset } = useSiteScore();

  const handleAnalyze = () => {
    if (!location) return;

    const request: SiteScoreRequest = {
      lat: location.lat,
      lng: location.lng,
      business_type: businessType,
      radius_meters: radiusMeters,
    };

    mutate(request);
  };

  return (
    <div className="bg-white rounded-lg shadow-sm border p-4">
      <div className="flex items-center gap-2 mb-4">
        <MapPin className="w-5 h-5 text-blue-600" />
        <h3 className="font-semibold text-lg">Site Selection Score</h3>
      </div>

      {/* Input Controls */}
      <div className="space-y-4 mb-4">
        {/* Location */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">
            Location
          </label>
          {location ? (
            <div className="text-sm bg-gray-50 p-2 rounded border">
              {location.lat.toFixed(6)}, {location.lng.toFixed(6)}
            </div>
          ) : (
            <button
              onClick={onLocationSelect}
              className="w-full text-left text-sm bg-gray-50 p-2 rounded border text-gray-500 hover:bg-gray-100"
            >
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

        {/* Radius */}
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

        {/* Analyze Button */}
        <button
          onClick={handleAnalyze}
          disabled={!location || isPending}
          className="w-full bg-blue-600 text-white py-2 px-4 rounded-md hover:bg-blue-700 disabled:bg-gray-300 disabled:cursor-not-allowed"
        >
          {isPending ? 'Analyzing...' : 'Analyze Location'}
        </button>
      </div>

      {/* Error */}
      {error && (
        <div className="bg-red-50 text-red-700 p-3 rounded-md mb-4 text-sm">
          {error.message}
        </div>
      )}

      {/* Results */}
      {data && <SiteScoreResults data={data} />}
    </div>
  );
}

function SiteScoreResults({ data }: { data: SiteScoreResponse }) {
  return (
    <div className="space-y-4">
      {/* Overall Score */}
      <div className="text-center p-4 bg-gray-50 rounded-lg">
        <div
          className="text-5xl font-bold mb-1"
          style={{ color: getScoreColor(data.score) }}
        >
          {data.score}
        </div>
        <div
          className="text-2xl font-semibold"
          style={{ color: getGradeColor(data.grade) }}
        >
          Grade: {data.grade}
        </div>
        <div className="text-sm text-gray-500 mt-1">
          out of 100
        </div>
      </div>

      {/* Factors */}
      <div>
        <h4 className="font-medium text-sm text-gray-700 mb-2">
          Factor Breakdown
        </h4>
        <div className="space-y-2">
          {data.factors.map((factor) => (
            <FactorBar key={factor.name} factor={factor} />
          ))}
        </div>
      </div>

      {/* Recommendations */}
      {data.recommendations.length > 0 && (
        <div>
          <h4 className="font-medium text-sm text-gray-700 mb-2">
            Recommendations
          </h4>
          <ul className="space-y-2">
            {data.recommendations.map((rec, idx) => (
              <li
                key={idx}
                className="flex items-start gap-2 text-sm text-gray-600"
              >
                <CheckCircle className="w-4 h-4 text-green-500 mt-0.5 flex-shrink-0" />
                {rec}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function FactorBar({ factor }: { factor: ScoreFactor }) {
  const formatName = (name: string) =>
    name.replace(/_/g, ' ').replace(/\b\w/g, (l) => l.toUpperCase());

  return (
    <div>
      <div className="flex justify-between text-sm mb-1">
        <span className="text-gray-600">{formatName(factor.name)}</span>
        <span className="font-medium" style={{ color: getScoreColor(factor.score) }}>
          {factor.score}
        </span>
      </div>
      <div className="h-2 bg-gray-200 rounded-full overflow-hidden">
        <div
          className="h-full transition-all duration-300"
          style={{
            width: `${factor.score}%`,
            backgroundColor: getScoreColor(factor.score),
          }}
        />
      </div>
      <div className="text-xs text-gray-500 mt-1">{factor.description}</div>
    </div>
  );
}

export default SiteScorePanel;
