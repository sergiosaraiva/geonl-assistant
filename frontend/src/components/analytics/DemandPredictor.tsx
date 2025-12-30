'use client';

import { useState } from 'react';
import { TrendingUp, Users, Calendar, BarChart3 } from 'lucide-react';

import { useDemandPrediction } from '@/hooks/useAnalytics';
import type {
  DemandRequest,
  DemandResponse,
  BusinessType,
  ScoreFactor,
} from '@/types/analytics';
import {
  formatNumber,
  formatConfidence,
  getScoreColor,
  BUSINESS_TYPE_OPTIONS,
} from '@/types/analytics';

interface DemandPredictorProps {
  location?: { lat: number; lng: number };
  onLocationSelect?: () => void;
}

export function DemandPredictor({
  location,
  onLocationSelect,
}: DemandPredictorProps) {
  const [businessType, setBusinessType] = useState<BusinessType>('restaurant');
  const [radiusMeters, setRadiusMeters] = useState(1000);
  const { mutate, data, isPending, error, reset } = useDemandPrediction();

  const handlePredict = () => {
    if (!location) return;

    const request: DemandRequest = {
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
        <TrendingUp className="w-5 h-5 text-purple-600" />
        <h3 className="font-semibold text-lg">Demand Prediction</h3>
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

        {/* Predict Button */}
        <button
          onClick={handlePredict}
          disabled={!location || isPending}
          className="w-full bg-purple-600 text-white py-2 px-4 rounded-md hover:bg-purple-700 disabled:bg-gray-300 disabled:cursor-not-allowed"
        >
          {isPending ? 'Predicting...' : 'Predict Demand'}
        </button>
      </div>

      {/* Error */}
      {error && (
        <div className="bg-red-50 text-red-700 p-3 rounded-md mb-4 text-sm">
          {error.message}
        </div>
      )}

      {/* Results */}
      {data && <DemandResults data={data} />}
    </div>
  );
}

function DemandResults({ data }: { data: DemandResponse }) {
  return (
    <div className="space-y-4">
      {/* Main Prediction */}
      <div className="text-center p-4 bg-purple-50 rounded-lg">
        <div className="text-4xl font-bold text-purple-700 mb-1">
          {formatNumber(data.daily_visitors)}
        </div>
        <div className="text-sm text-purple-600">
          predicted daily visitors
        </div>
        <div className="flex items-center justify-center gap-2 mt-2">
          <span className="text-xs bg-purple-100 text-purple-700 px-2 py-1 rounded">
            {formatConfidence(data.confidence)} confidence
          </span>
          <span className="text-xs text-gray-500">
            ({data.confidence_interval[0]} - {data.confidence_interval[1]})
          </span>
        </div>
      </div>

      {/* Period Projections */}
      <div className="grid grid-cols-3 gap-2">
        <ProjectionCard
          icon={<Calendar className="w-4 h-4" />}
          label="Daily"
          value={formatNumber(data.daily_visitors)}
        />
        <ProjectionCard
          icon={<Calendar className="w-4 h-4" />}
          label="Weekly"
          value={formatNumber(data.weekly_visitors)}
        />
        <ProjectionCard
          icon={<Calendar className="w-4 h-4" />}
          label="Monthly"
          value={formatNumber(data.monthly_visitors)}
        />
      </div>

      {/* Factors */}
      {data.factors.length > 0 && (
        <div>
          <h4 className="font-medium text-sm text-gray-700 mb-2">
            Contributing Factors
          </h4>
          <div className="space-y-2">
            {data.factors.map((factor) => (
              <FactorItem key={factor.name} factor={factor} />
            ))}
          </div>
        </div>
      )}

      {/* Seasonality */}
      {data.seasonality && (
        <div>
          <h4 className="font-medium text-sm text-gray-700 mb-2">
            Seasonality Patterns
          </h4>
          <SeasonalityChart seasonality={data.seasonality} />
        </div>
      )}

      {/* Competition */}
      {data.comparable_businesses !== null &&
        data.comparable_businesses !== undefined && (
          <div className="bg-gray-50 rounded-lg p-3 text-sm">
            <div className="flex items-center gap-2 text-gray-600">
              <BarChart3 className="w-4 h-4" />
              <span>
                {data.comparable_businesses} comparable businesses in area
              </span>
            </div>
          </div>
        )}
    </div>
  );
}

function ProjectionCard({
  icon,
  label,
  value,
}: {
  icon: React.ReactNode;
  label: string;
  value: string;
}) {
  return (
    <div className="bg-gray-50 rounded-lg p-3 text-center">
      <div className="flex items-center justify-center gap-1 text-gray-500 mb-1">
        {icon}
        <span className="text-xs">{label}</span>
      </div>
      <div className="text-lg font-semibold text-gray-800">{value}</div>
    </div>
  );
}

function FactorItem({ factor }: { factor: ScoreFactor }) {
  const formatName = (name: string) =>
    name.replace(/_/g, ' ').replace(/\b\w/g, (l) => l.toUpperCase());

  return (
    <div className="flex items-center justify-between bg-gray-50 rounded p-2">
      <div>
        <div className="text-sm font-medium text-gray-700">
          {formatName(factor.name)}
        </div>
        <div className="text-xs text-gray-500">{factor.description}</div>
      </div>
      <div
        className="text-lg font-semibold"
        style={{ color: getScoreColor(factor.score) }}
      >
        {factor.score}
      </div>
    </div>
  );
}

function SeasonalityChart({
  seasonality,
}: {
  seasonality: DemandResponse['seasonality'];
}) {
  if (!seasonality) return null;

  const dayLabels = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
  const dayKeys = [
    'monday',
    'tuesday',
    'wednesday',
    'thursday',
    'friday',
    'saturday',
    'sunday',
  ];

  return (
    <div className="space-y-3">
      {/* Day of Week */}
      {Object.keys(seasonality.day_of_week_multipliers).length > 0 && (
        <div>
          <div className="text-xs text-gray-500 mb-2">Daily Pattern</div>
          <div className="flex items-end gap-1 h-16">
            {dayKeys.map((day, idx) => {
              const multiplier =
                seasonality.day_of_week_multipliers[day] || 1;
              const height = Math.round(multiplier * 50);
              const isHigh = multiplier > 1.1;
              const isLow = multiplier < 0.9;

              return (
                <div
                  key={day}
                  className="flex-1 flex flex-col items-center"
                >
                  <div
                    className={`w-full rounded-t ${
                      isHigh
                        ? 'bg-purple-500'
                        : isLow
                        ? 'bg-gray-300'
                        : 'bg-purple-300'
                    }`}
                    style={{ height: `${height}px` }}
                    title={`${dayLabels[idx]}: ${(multiplier * 100).toFixed(0)}%`}
                  />
                  <div className="text-[10px] text-gray-500 mt-1">
                    {dayLabels[idx]}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}

export default DemandPredictor;
