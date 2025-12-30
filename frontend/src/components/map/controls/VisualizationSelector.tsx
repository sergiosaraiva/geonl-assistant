"use client";

/**
 * VisualizationSelector Component
 * Dropdown control for selecting visualization type and attribute.
 * Automatically detects available visualization types based on data geometry.
 * Supports 2D (Leaflet) and 3D (deck.gl) visualization modes.
 */

import { useState, useMemo, useCallback } from "react";
import type {
  VisualizationType,
  ClassificationMethod,
} from "@/types/visualization";
import {
  analyzeGeometryTypes,
  detectNumericAttributes,
  detectTemporalAttributes,
} from "../utils/colorScales";
import { useAppStore } from "@/stores/appStore";

export interface VisualizationSelectorProps {
  /** Current GeoJSON data */
  data: GeoJSON.FeatureCollection | null;
  /** Current visualization type */
  currentType: VisualizationType;
  /** Current attribute for data-driven viz */
  currentAttribute?: string;
  /** Current classification method */
  currentClassification?: ClassificationMethod;
  /** Callback when visualization type changes */
  onTypeChange: (type: VisualizationType) => void;
  /** Callback when attribute changes */
  onAttributeChange: (attribute: string | undefined) => void;
  /** Callback when classification method changes */
  onClassificationChange?: (method: ClassificationMethod) => void;
  /** Optional class name */
  className?: string;
}

/** Visualization type configuration */
interface VizTypeOption {
  type: VisualizationType;
  label: string;
  description: string;
  requiresPoints: boolean;
  requiresPolygons: boolean;
  requiresNumeric: boolean;
  minFeatures: number;
  requires3D?: boolean;
}

/** 2D visualization types (Leaflet) */
const VIZ_TYPES_2D: VizTypeOption[] = [
  {
    type: "default",
    label: "Default",
    description: "Standard map markers and fills",
    requiresPoints: false,
    requiresPolygons: false,
    requiresNumeric: false,
    minFeatures: 0,
  },
  {
    type: "cluster",
    label: "Cluster",
    description: "Group nearby points into clusters",
    requiresPoints: true,
    requiresPolygons: false,
    requiresNumeric: false,
    minFeatures: 20,
  },
  {
    type: "heatmap",
    label: "Heatmap",
    description: "Show point density as heat colors",
    requiresPoints: true,
    requiresPolygons: false,
    requiresNumeric: false,
    minFeatures: 5,
  },
  {
    type: "choropleth",
    label: "Choropleth",
    description: "Color polygons by attribute value",
    requiresPoints: false,
    requiresPolygons: true,
    requiresNumeric: true,
    minFeatures: 1,
  },
  {
    type: "graduated",
    label: "Graduated",
    description: "Size points by attribute value",
    requiresPoints: true,
    requiresPolygons: false,
    requiresNumeric: true,
    minFeatures: 1,
  },
  {
    type: "temporal",
    label: "Temporal",
    description: "Animate points over time",
    requiresPoints: true,
    requiresPolygons: false,
    requiresNumeric: false,
    minFeatures: 2,
  },
];

/** 3D visualization types (deck.gl) */
const VIZ_TYPES_3D: VizTypeOption[] = [
  {
    type: "default",
    label: "Default",
    description: "Standard 3D rendering",
    requiresPoints: false,
    requiresPolygons: false,
    requiresNumeric: false,
    minFeatures: 0,
    requires3D: true,
  },
  {
    type: "extruded3d",
    label: "Extruded",
    description: "3D polygon extrusion by height",
    requiresPoints: false,
    requiresPolygons: true,
    requiresNumeric: true,
    minFeatures: 1,
    requires3D: true,
  },
  {
    type: "3d-choropleth",
    label: "3D Choropleth",
    description: "Extruded polygons colored by attribute",
    requiresPoints: false,
    requiresPolygons: true,
    requiresNumeric: true,
    minFeatures: 1,
    requires3D: true,
  },
];

const CLASSIFICATION_METHODS: { value: ClassificationMethod; label: string }[] = [
  { value: "quantile", label: "Quantile" },
  { value: "equalInterval", label: "Equal Interval" },
  { value: "natural", label: "Natural Breaks" },
];

export function VisualizationSelector({
  data,
  currentType,
  currentAttribute,
  currentClassification = "quantile",
  onTypeChange,
  onAttributeChange,
  onClassificationChange,
  className = "",
}: VisualizationSelectorProps) {
  const [isOpen, setIsOpen] = useState(false);
  const { is3DEnabled, extrusionConfig, setExtrusionConfig } = useAppStore();

  // Select appropriate viz types based on 3D mode
  const VIZ_TYPES = is3DEnabled ? VIZ_TYPES_3D : VIZ_TYPES_2D;

  // Analyze data to determine available visualization types
  const { geometryInfo, numericAttributes, temporalAttributes, availableTypes } = useMemo(() => {
    if (!data?.features?.length) {
      return {
        geometryInfo: {
          hasPoints: false,
          hasPolygons: false,
          hasLines: false,
          pointCount: 0,
          polygonCount: 0,
          lineCount: 0,
        },
        numericAttributes: [],
        temporalAttributes: [],
        availableTypes: VIZ_TYPES.filter((v) => v.type === "default"),
      };
    }

    const geometryInfo = analyzeGeometryTypes(data);
    const numericAttributes = detectNumericAttributes(data);
    const temporalAttributes = detectTemporalAttributes(data);
    const featureCount = data.features.length;

    const availableTypes = VIZ_TYPES.filter((vizType) => {
      // Check minimum features
      if (featureCount < vizType.minFeatures) return false;

      // Check geometry requirements
      if (vizType.requiresPoints && !geometryInfo.hasPoints) return false;
      if (vizType.requiresPolygons && !geometryInfo.hasPolygons) return false;

      // Check numeric attribute requirement
      if (vizType.requiresNumeric && numericAttributes.length === 0)
        return false;

      // Temporal requires temporal attributes
      if (vizType.type === "temporal" && temporalAttributes.length === 0)
        return false;

      return true;
    });

    return { geometryInfo, numericAttributes, temporalAttributes, availableTypes };
  }, [data, VIZ_TYPES]);

  // Check if current type needs an attribute
  const needsAttribute = currentType === "choropleth" || currentType === "graduated";
  const needsTemporalAttribute = currentType === "temporal";
  const needs3DAttribute =
    currentType === "extruded3d" || currentType === "3d-choropleth";
  const needs3DColorAttribute = currentType === "3d-choropleth";

  // Handle type selection
  const handleTypeSelect = useCallback(
    (type: VisualizationType) => {
      onTypeChange(type);
      // Clear attribute if new type doesn't need one
      if (
        type !== "choropleth" &&
        type !== "graduated" &&
        type !== "temporal" &&
        type !== "extruded3d" &&
        type !== "3d-choropleth"
      ) {
        onAttributeChange(undefined);
      } else if (type === "temporal" && temporalAttributes.length > 0) {
        // Auto-select first temporal attribute
        onAttributeChange(temporalAttributes[0]);
      } else if (
        (type === "choropleth" || type === "graduated") &&
        numericAttributes.length > 0 &&
        !currentAttribute
      ) {
        // Auto-select first numeric attribute
        onAttributeChange(numericAttributes[0]);
      } else if (
        (type === "extruded3d" || type === "3d-choropleth") &&
        numericAttributes.length > 0
      ) {
        // Auto-select first numeric attribute for height
        if (!extrusionConfig.heightAttribute) {
          setExtrusionConfig({ heightAttribute: numericAttributes[0] });
        }
        // For 3d-choropleth, also set color attribute
        if (type === "3d-choropleth" && !extrusionConfig.colorAttribute) {
          const colorAttr =
            numericAttributes.length > 1
              ? numericAttributes[1]
              : numericAttributes[0];
          setExtrusionConfig({ colorAttribute: colorAttr });
        }
      }
    },
    [
      onTypeChange,
      onAttributeChange,
      numericAttributes,
      temporalAttributes,
      currentAttribute,
      extrusionConfig,
      setExtrusionConfig,
    ]
  );

  // Handle attribute selection
  const handleAttributeSelect = useCallback(
    (e: React.ChangeEvent<HTMLSelectElement>) => {
      const value = e.target.value || undefined;
      onAttributeChange(value);
    },
    [onAttributeChange]
  );

  // Handle classification method change
  const handleClassificationSelect = useCallback(
    (e: React.ChangeEvent<HTMLSelectElement>) => {
      if (onClassificationChange) {
        onClassificationChange(e.target.value as ClassificationMethod);
      }
    },
    [onClassificationChange]
  );

  // Handle 3D height attribute selection
  const handle3DHeightAttributeSelect = useCallback(
    (e: React.ChangeEvent<HTMLSelectElement>) => {
      const value = e.target.value || undefined;
      setExtrusionConfig({ heightAttribute: value });
    },
    [setExtrusionConfig]
  );

  // Handle 3D color attribute selection
  const handle3DColorAttributeSelect = useCallback(
    (e: React.ChangeEvent<HTMLSelectElement>) => {
      const value = e.target.value || undefined;
      setExtrusionConfig({ colorAttribute: value });
    },
    [setExtrusionConfig]
  );

  // Handle 3D height scale change
  const handle3DHeightScaleChange = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      const value = parseFloat(e.target.value) || 1;
      setExtrusionConfig({ heightScale: Math.max(0.1, Math.min(100, value)) });
    },
    [setExtrusionConfig]
  );

  // Toggle dropdown
  const toggleDropdown = useCallback(() => {
    setIsOpen((prev) => !prev);
  }, []);

  // Close dropdown on escape
  const handleKeyDown = useCallback((e: React.KeyboardEvent) => {
    if (e.key === "Escape") {
      setIsOpen(false);
    }
  }, []);

  return (
    <div
      className={`absolute top-2 left-2 sm:top-4 sm:left-4 z-[1000] ${className}`}
      onKeyDown={handleKeyDown}
    >
      <div className="bg-white rounded-lg shadow-lg">
        {/* Toggle button */}
        <button
          onClick={toggleDropdown}
          className="flex items-center gap-2 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
          aria-expanded={isOpen}
          aria-haspopup="true"
          aria-label="Visualization options"
        >
          <svg
            className="w-4 h-4"
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
            aria-hidden="true"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={2}
              d="M4 6h16M4 12h16M4 18h16"
            />
          </svg>
          <span>Visualization</span>
          <svg
            className={`w-4 h-4 transition-transform ${isOpen ? "rotate-180" : ""}`}
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
            aria-hidden="true"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={2}
              d="M19 9l-7 7-7-7"
            />
          </svg>
        </button>

        {/* Dropdown panel */}
        {isOpen && (
          <div
            className="absolute top-full left-0 mt-1 bg-white rounded-lg shadow-lg p-2 sm:p-3 min-w-[180px] sm:min-w-[220px] max-w-[calc(100vw-1rem)]"
            role="menu"
            aria-label="Visualization options"
          >
            {/* Visualization type selector */}
            <div className="space-y-2">
              <label className="text-xs font-medium text-gray-500 uppercase tracking-wide">
                Type
              </label>
              <div className="flex flex-wrap gap-1" role="radiogroup">
                {availableTypes.map((vizType) => {
                  const isSelected = currentType === vizType.type;
                  return (
                    <button
                      key={vizType.type}
                      onClick={() => handleTypeSelect(vizType.type)}
                      className={`px-2 py-1 text-xs rounded transition-colors focus:outline-none focus:ring-2 focus:ring-blue-500 ${
                        isSelected
                          ? "bg-blue-500 text-white"
                          : "bg-gray-100 text-gray-700 hover:bg-gray-200"
                      }`}
                      role="radio"
                      aria-checked={isSelected}
                      title={vizType.description}
                    >
                      {vizType.label}
                    </button>
                  );
                })}
              </div>

              {/* Attribute selector for data-driven visualizations */}
              {needsAttribute && numericAttributes.length > 0 && (
                <div className="mt-3">
                  <label
                    htmlFor="viz-attribute"
                    className="text-xs font-medium text-gray-500 uppercase tracking-wide block mb-1"
                  >
                    Attribute
                  </label>
                  <select
                    id="viz-attribute"
                    value={currentAttribute || ""}
                    onChange={handleAttributeSelect}
                    className="w-full px-2 py-1.5 text-sm border border-gray-300 rounded focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                    aria-label="Select attribute for visualization"
                  >
                    <option value="">Select attribute...</option>
                    {numericAttributes.map((attr) => (
                      <option key={attr} value={attr}>
                        {attr.replace(/_/g, " ")}
                      </option>
                    ))}
                  </select>
                </div>
              )}

              {/* Classification method for choropleth */}
              {currentType === "choropleth" && onClassificationChange && (
                <div className="mt-3">
                  <label
                    htmlFor="viz-classification"
                    className="text-xs font-medium text-gray-500 uppercase tracking-wide block mb-1"
                  >
                    Classification
                  </label>
                  <select
                    id="viz-classification"
                    value={currentClassification}
                    onChange={handleClassificationSelect}
                    className="w-full px-2 py-1.5 text-sm border border-gray-300 rounded focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                    aria-label="Select classification method"
                  >
                    {CLASSIFICATION_METHODS.map((method) => (
                      <option key={method.value} value={method.value}>
                        {method.label}
                      </option>
                    ))}
                  </select>
                </div>
              )}

              {/* Temporal attribute selector */}
              {needsTemporalAttribute && temporalAttributes.length > 0 && (
                <div className="mt-3">
                  <label
                    htmlFor="viz-temporal-attribute"
                    className="text-xs font-medium text-gray-500 uppercase tracking-wide block mb-1"
                  >
                    Time Field
                  </label>
                  <select
                    id="viz-temporal-attribute"
                    value={currentAttribute || ""}
                    onChange={handleAttributeSelect}
                    className="w-full px-2 py-1.5 text-sm border border-gray-300 rounded focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                    aria-label="Select time field for animation"
                  >
                    <option value="">Select time field...</option>
                    {temporalAttributes.map((attr) => (
                      <option key={attr} value={attr}>
                        {attr.replace(/_/g, " ")}
                      </option>
                    ))}
                  </select>
                </div>
              )}

              {/* 3D Height attribute selector */}
              {needs3DAttribute && numericAttributes.length > 0 && (
                <div className="mt-3">
                  <label
                    htmlFor="viz-3d-height"
                    className="text-xs font-medium text-gray-500 uppercase tracking-wide block mb-1"
                  >
                    Height Attribute
                  </label>
                  <select
                    id="viz-3d-height"
                    value={extrusionConfig.heightAttribute || ""}
                    onChange={handle3DHeightAttributeSelect}
                    className="w-full px-2 py-1.5 text-sm border border-gray-300 rounded focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                    aria-label="Select attribute for 3D height"
                  >
                    <option value="">Select height attribute...</option>
                    {numericAttributes.map((attr) => (
                      <option key={attr} value={attr}>
                        {attr.replace(/_/g, " ")}
                      </option>
                    ))}
                  </select>
                </div>
              )}

              {/* 3D Color attribute selector (for 3d-choropleth) */}
              {needs3DColorAttribute && numericAttributes.length > 0 && (
                <div className="mt-3">
                  <label
                    htmlFor="viz-3d-color"
                    className="text-xs font-medium text-gray-500 uppercase tracking-wide block mb-1"
                  >
                    Color Attribute
                  </label>
                  <select
                    id="viz-3d-color"
                    value={extrusionConfig.colorAttribute || ""}
                    onChange={handle3DColorAttributeSelect}
                    className="w-full px-2 py-1.5 text-sm border border-gray-300 rounded focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                    aria-label="Select attribute for 3D color"
                  >
                    <option value="">Select color attribute...</option>
                    {numericAttributes.map((attr) => (
                      <option key={attr} value={attr}>
                        {attr.replace(/_/g, " ")}
                      </option>
                    ))}
                  </select>
                </div>
              )}

              {/* 3D Height scale slider */}
              {needs3DAttribute && (
                <div className="mt-3">
                  <label
                    htmlFor="viz-3d-scale"
                    className="text-xs font-medium text-gray-500 uppercase tracking-wide block mb-1"
                  >
                    Height Scale: {extrusionConfig.heightScale.toFixed(1)}x
                  </label>
                  <input
                    id="viz-3d-scale"
                    type="range"
                    min="0.1"
                    max="10"
                    step="0.1"
                    value={extrusionConfig.heightScale}
                    onChange={handle3DHeightScaleChange}
                    className="w-full h-2 bg-gray-200 rounded-lg appearance-none cursor-pointer"
                    aria-label="Adjust height scale"
                  />
                </div>
              )}

              {/* Data info */}
              {data && (
                <div className="mt-3 pt-2 border-t border-gray-200">
                  <p className="text-xs text-gray-500">
                    {data.features.length} features
                    {geometryInfo.hasPoints && ` (${geometryInfo.pointCount} points)`}
                    {geometryInfo.hasPolygons &&
                      ` (${geometryInfo.polygonCount} polygons)`}
                  </p>
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export default VisualizationSelector;
