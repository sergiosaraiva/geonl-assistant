'use client';

import { useState } from 'react';
import { Navigation, Users, Building, Clock } from 'lucide-react';

import { useCatchment } from '@/hooks/useAnalytics';
import type {
  CatchmentRequest,
  CatchmentResponse,
  TravelMode,
} from '@/types/analytics';
import { formatNumber, TRAVEL_MODE_OPTIONS } from '@/types/analytics';

interface CatchmentAnalysisProps {
  location?: { lat: number; lng: number };
  onLocationSelect?: () => void;
  onCatchmentGenerated?: (polygon: GeoJSON.Polygon | GeoJSON.MultiPolygon) => void;
}

export function CatchmentAnalysis({
  location,
  onLocationSelect,
  onCatchmentGenerated,
}: CatchmentAnalysisProps) {
  const [travelMode, setTravelMode] = useState<TravelMode>('drive');
  const [minutes, setMinutes] = useState(10);
  const [includeDemographics, setIncludeDemographics] = useState(true);
  const { mutate, data, isPending, error, reset } = useCatchment();

  const handleAnalyze = () => {
    if (!location) return;

    const request: CatchmentRequest = {
      lat: location.lat,
      lng: location.lng,
      mode: travelMode,
      minutes: minutes,
      include_demographics: includeDemographics,
    };

    mutate(request, {
      onSuccess: (result) => {
        if (onCatchmentGenerated) {
          onCatchmentGenerated(result.polygon);
        }
      },
    });
  };

  return (
    <div className="bg-white rounded-lg shadow-sm border p-4">
      <div className="flex items-center gap-2 mb-4">
        <Navigation className="w-5 h-5 text-green-600" />
        <h3 className="font-semibold text-lg">Catchment Analysis</h3>
      </div>

      {/* Input Controls */}
      <div className="space-y-4 mb-4">
        {/* Location */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">
            Center Point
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

        {/* Travel Mode */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">
            Travel Mode
          </label>
          <div className="grid grid-cols-2 gap-2">
            {TRAVEL_MODE_OPTIONS.map((opt) => (
              <button
                key={opt.value}
                onClick={() => setTravelMode(opt.value)}
                className={`px-3 py-2 text-sm rounded-md border transition-colors ${
                  travelMode === opt.value
                    ? 'bg-green-600 text-white border-green-600'
                    : 'bg-white text-gray-700 border-gray-300 hover:bg-gray-50'
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>

        {/* Travel Time */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">
            Travel Time: {minutes} minutes
          </label>
          <input
            type="range"
            min={5}
            max={60}
            step={5}
            value={minutes}
            onChange={(e) => setMinutes(parseInt(e.target.value))}
            className="w-full"
          />
          <div className="flex justify-between text-xs text-gray-500 mt-1">
            <span>5 min</span>
            <span>30 min</span>
            <span>60 min</span>
          </div>
        </div>

        {/* Include Demographics */}
        <div className="flex items-center gap-2">
          <input
            type="checkbox"
            id="includeDemographics"
            checked={includeDemographics}
            onChange={(e) => setIncludeDemographics(e.target.checked)}
            className="rounded"
          />
          <label
            htmlFor="includeDemographics"
            className="text-sm text-gray-700"
          >
            Include demographic analysis
          </label>
        </div>

        {/* Analyze Button */}
        <button
          onClick={handleAnalyze}
          disabled={!location || isPending}
          className="w-full bg-green-600 text-white py-2 px-4 rounded-md hover:bg-green-700 disabled:bg-gray-300 disabled:cursor-not-allowed"
        >
          {isPending ? 'Generating...' : 'Generate Catchment'}
        </button>
      </div>

      {/* Error */}
      {error && (
        <div className="bg-red-50 text-red-700 p-3 rounded-md mb-4 text-sm">
          {error.message}
        </div>
      )}

      {/* Results */}
      {data && <CatchmentResults data={data} />}
    </div>
  );
}

function CatchmentResults({ data }: { data: CatchmentResponse }) {
  return (
    <div className="space-y-4">
      {/* Summary Stats */}
      <div className="grid grid-cols-2 gap-3">
        <StatCard
          icon={<Clock className="w-4 h-4" />}
          label="Travel Time"
          value={`${data.minutes} min`}
          sublabel={data.mode}
        />
        <StatCard
          icon={<Navigation className="w-4 h-4" />}
          label="Area"
          value={`${data.area_sq_km.toFixed(1)} km²`}
        />
        {data.population && (
          <StatCard
            icon={<Users className="w-4 h-4" />}
            label="Population"
            value={formatNumber(data.population)}
          />
        )}
        {data.households && (
          <StatCard
            icon={<Building className="w-4 h-4" />}
            label="Households"
            value={formatNumber(data.households)}
          />
        )}
      </div>

      {/* Demographics */}
      {data.demographics && (
        <div>
          <h4 className="font-medium text-sm text-gray-700 mb-2">
            Demographics
          </h4>
          <div className="bg-gray-50 rounded-lg p-3 space-y-2 text-sm">
            {data.demographics.population_density && (
              <div className="flex justify-between">
                <span className="text-gray-600">Population Density</span>
                <span className="font-medium">
                  {formatNumber(Math.round(data.demographics.population_density))} / km²
                </span>
              </div>
            )}
            {data.demographics.median_income && (
              <div className="flex justify-between">
                <span className="text-gray-600">Median Income</span>
                <span className="font-medium">
                  ${formatNumber(data.demographics.median_income)}
                </span>
              </div>
            )}
            {data.demographics.median_age && (
              <div className="flex justify-between">
                <span className="text-gray-600">Median Age</span>
                <span className="font-medium">{data.demographics.median_age}</span>
              </div>
            )}
          </div>
        </div>
      )}

      {/* POI Counts */}
      {data.poi_counts && Object.keys(data.poi_counts).length > 0 && (
        <div>
          <h4 className="font-medium text-sm text-gray-700 mb-2">
            Points of Interest
          </h4>
          <div className="grid grid-cols-3 gap-2">
            {Object.entries(data.poi_counts).map(([category, count]) => (
              <div
                key={category}
                className="bg-gray-50 rounded-lg p-2 text-center"
              >
                <div className="text-lg font-semibold text-gray-800">
                  {count}
                </div>
                <div className="text-xs text-gray-500 capitalize">
                  {category}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function StatCard({
  icon,
  label,
  value,
  sublabel,
}: {
  icon: React.ReactNode;
  label: string;
  value: string;
  sublabel?: string;
}) {
  return (
    <div className="bg-gray-50 rounded-lg p-3">
      <div className="flex items-center gap-1.5 text-gray-500 mb-1">
        {icon}
        <span className="text-xs">{label}</span>
      </div>
      <div className="text-lg font-semibold text-gray-800">{value}</div>
      {sublabel && (
        <div className="text-xs text-gray-500 capitalize">{sublabel}</div>
      )}
    </div>
  );
}

export default CatchmentAnalysis;
