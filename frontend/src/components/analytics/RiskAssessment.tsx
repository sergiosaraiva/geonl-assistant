'use client';

import { useState } from 'react';
import {
  Shield,
  Droplets,
  AlertTriangle,
  Users,
  DollarSign,
  CheckCircle,
} from 'lucide-react';

import { useRiskAssessment } from '@/hooks/useAnalytics';
import type {
  RiskRequest,
  RiskResponse,
  RiskScore,
  BusinessType,
  RiskLevel,
} from '@/types/analytics';
import { getRiskLevelColor, BUSINESS_TYPE_OPTIONS } from '@/types/analytics';

interface RiskAssessmentProps {
  location?: { lat: number; lng: number };
  onLocationSelect?: () => void;
}

export function RiskAssessment({
  location,
  onLocationSelect,
}: RiskAssessmentProps) {
  const [businessType, setBusinessType] = useState<BusinessType | ''>('');
  const [radiusMeters, setRadiusMeters] = useState(1000);
  const { mutate, data, isPending, error, reset } = useRiskAssessment();

  const handleAssess = () => {
    if (!location) return;

    const request: RiskRequest = {
      lat: location.lat,
      lng: location.lng,
      business_type: businessType || undefined,
      radius_meters: radiusMeters,
    };

    mutate(request);
  };

  return (
    <div className="bg-white rounded-lg shadow-sm border p-4">
      <div className="flex items-center gap-2 mb-4">
        <Shield className="w-5 h-5 text-orange-600" />
        <h3 className="font-semibold text-lg">Risk Assessment</h3>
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

        {/* Business Type (Optional) */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">
            Business Type (Optional)
          </label>
          <select
            value={businessType}
            onChange={(e) =>
              setBusinessType(e.target.value as BusinessType | '')
            }
            className="w-full p-2 border rounded-md text-sm"
          >
            <option value="">Any business type</option>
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

        {/* Assess Button */}
        <button
          onClick={handleAssess}
          disabled={!location || isPending}
          className="w-full bg-orange-600 text-white py-2 px-4 rounded-md hover:bg-orange-700 disabled:bg-gray-300 disabled:cursor-not-allowed"
        >
          {isPending ? 'Assessing...' : 'Assess Risks'}
        </button>
      </div>

      {/* Error */}
      {error && (
        <div className="bg-red-50 text-red-700 p-3 rounded-md mb-4 text-sm">
          {error.message}
        </div>
      )}

      {/* Results */}
      {data && <RiskResults data={data} />}
    </div>
  );
}

function RiskResults({ data }: { data: RiskResponse }) {
  return (
    <div className="space-y-4">
      {/* Overall Risk */}
      <div
        className="text-center p-4 rounded-lg"
        style={{
          backgroundColor: `${getRiskLevelColor(data.overall_level)}15`,
        }}
      >
        <div
          className="text-4xl font-bold mb-1"
          style={{ color: getRiskLevelColor(data.overall_level) }}
        >
          {data.overall_score}
        </div>
        <div
          className="text-sm font-semibold uppercase tracking-wide"
          style={{ color: getRiskLevelColor(data.overall_level) }}
        >
          {data.overall_level} Risk
        </div>
        <div className="text-xs text-gray-500 mt-1">
          Lower is better (0-100 scale)
        </div>
      </div>

      {/* Risk Categories */}
      <div className="space-y-3">
        <RiskCategoryCard
          icon={<Droplets className="w-4 h-4" />}
          risk={data.flood_risk}
          label="Flood Risk"
        />
        <RiskCategoryCard
          icon={<AlertTriangle className="w-4 h-4" />}
          risk={data.crime_risk}
          label="Crime Risk"
        />
        <RiskCategoryCard
          icon={<Users className="w-4 h-4" />}
          risk={data.competition_risk}
          label="Competition Risk"
        />
        {data.economic_risk && (
          <RiskCategoryCard
            icon={<DollarSign className="w-4 h-4" />}
            risk={data.economic_risk}
            label="Economic Risk"
          />
        )}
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

function RiskCategoryCard({
  icon,
  risk,
  label,
}: {
  icon: React.ReactNode;
  risk: RiskScore;
  label: string;
}) {
  const [expanded, setExpanded] = useState(false);

  return (
    <div className="bg-gray-50 rounded-lg overflow-hidden">
      <button
        onClick={() => setExpanded(!expanded)}
        className="w-full p-3 flex items-center justify-between hover:bg-gray-100 transition-colors"
      >
        <div className="flex items-center gap-2">
          <span style={{ color: getRiskLevelColor(risk.level) }}>{icon}</span>
          <span className="font-medium text-sm text-gray-700">{label}</span>
        </div>
        <div className="flex items-center gap-2">
          <span
            className="text-xs px-2 py-0.5 rounded uppercase font-medium"
            style={{
              backgroundColor: `${getRiskLevelColor(risk.level)}20`,
              color: getRiskLevelColor(risk.level),
            }}
          >
            {risk.level}
          </span>
          <span
            className="text-lg font-semibold"
            style={{ color: getRiskLevelColor(risk.level) }}
          >
            {risk.score}
          </span>
        </div>
      </button>

      {expanded && (
        <div className="px-3 pb-3 space-y-2 border-t border-gray-200 pt-2">
          <p className="text-sm text-gray-600">{risk.description}</p>

          {risk.factors.length > 0 && (
            <div>
              <div className="text-xs font-medium text-gray-500 mb-1">
                Factors:
              </div>
              <ul className="text-xs text-gray-600 space-y-1">
                {risk.factors.map((factor, idx) => (
                  <li key={idx} className="flex items-start gap-1">
                    <span className="text-gray-400">•</span>
                    {factor}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {risk.mitigation.length > 0 && (
            <div>
              <div className="text-xs font-medium text-gray-500 mb-1">
                Mitigation:
              </div>
              <ul className="text-xs text-gray-600 space-y-1">
                {risk.mitigation.map((item, idx) => (
                  <li key={idx} className="flex items-start gap-1">
                    <CheckCircle className="w-3 h-3 text-green-500 mt-0.5 flex-shrink-0" />
                    {item}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default RiskAssessment;
