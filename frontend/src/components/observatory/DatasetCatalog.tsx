"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useObservatoryDatasets, useEnableDataset, useDisableDataset, useEnabledDatasets } from "@/hooks/useObservatory";
import type { DatasetSummary, DatasetTier } from "@/types";

interface DatasetCatalogProps {
  onSelectDataset?: (slug: string) => void;
}

const TIER_COLORS: Record<DatasetTier, string> = {
  free: "bg-green-100 text-green-800 border-green-200",
  pro: "bg-blue-100 text-blue-800 border-blue-200",
  enterprise: "bg-purple-100 text-purple-800 border-purple-200",
};

const GEOMETRY_ICONS: Record<string, string> = {
  Point: "M12 2C8.13 2 5 5.13 5 9c0 5.25 7 13 7 13s7-7.75 7-13c0-3.87-3.13-7-7-7z",
  MultiPolygon: "M3 3h18v18H3V3zm2 2v14h14V5H5z",
  Polygon: "M3 3h18v18H3V3zm2 2v14h14V5H5z",
  LineString: "M3 17h18M3 12h18M3 7h18",
  MultiLineString: "M3 17h18M3 12h18M3 7h18",
};

export function DatasetCatalog({ onSelectDataset }: DatasetCatalogProps) {
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedCategory, setSelectedCategory] = useState<string | undefined>();
  const [selectedTier, setSelectedTier] = useState<string | undefined>();

  const { data, isLoading, error } = useObservatoryDatasets({
    search: searchQuery || undefined,
    category: selectedCategory,
    tier: selectedTier,
    limit: 50,
  });

  const { data: enabledData } = useEnabledDatasets();
  const enableMutation = useEnableDataset();
  const disableMutation = useDisableDataset();

  const enabledSlugs = new Set(enabledData?.datasets.map(d => d.slug) || []);

  const handleToggleDataset = async (dataset: DatasetSummary) => {
    if (enabledSlugs.has(dataset.slug)) {
      await disableMutation.mutateAsync(dataset.slug);
    } else {
      await enableMutation.mutateAsync(dataset.slug);
    }
  };

  if (error) {
    return (
      <div className="p-4 text-destructive">
        <p>Failed to load datasets: {(error as Error).message}</p>
      </div>
    );
  }

  return (
    <div className="h-full flex flex-col">
      {/* Search and Filters */}
      <div className="p-4 space-y-3 border-b">
        <Input
          placeholder="Search datasets..."
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          className="w-full"
        />

        {/* Category Filter */}
        {data?.categories && data.categories.length > 0 && (
          <div className="flex flex-wrap gap-2">
            <Button
              variant={!selectedCategory ? "default" : "outline"}
              size="sm"
              onClick={() => setSelectedCategory(undefined)}
            >
              All
            </Button>
            {data.categories.map((cat) => (
              <Button
                key={cat}
                variant={selectedCategory === cat ? "default" : "outline"}
                size="sm"
                onClick={() => setSelectedCategory(cat)}
                className="capitalize"
              >
                {cat.replace(/_/g, " ")}
              </Button>
            ))}
          </div>
        )}

        {/* Tier Filter */}
        {data?.tiers && data.tiers.length > 0 && (
          <div className="flex flex-wrap gap-2">
            <span className="text-sm text-muted-foreground self-center">Tier:</span>
            <Button
              variant={!selectedTier ? "secondary" : "ghost"}
              size="sm"
              onClick={() => setSelectedTier(undefined)}
            >
              All
            </Button>
            {data.tiers.map((tier) => (
              <Button
                key={tier}
                variant={selectedTier === tier ? "secondary" : "ghost"}
                size="sm"
                onClick={() => setSelectedTier(tier)}
                className="capitalize"
              >
                {tier}
              </Button>
            ))}
          </div>
        )}
      </div>

      {/* Dataset List */}
      <div className="flex-1 overflow-auto p-4 space-y-3">
        {isLoading ? (
          // Loading skeletons
          Array.from({ length: 5 }).map((_, i) => (
            <Card key={i} className="p-4">
              <div className="flex items-start gap-4">
                <Skeleton className="h-10 w-10 rounded" />
                <div className="flex-1 space-y-2">
                  <Skeleton className="h-4 w-1/3" />
                  <Skeleton className="h-3 w-2/3" />
                  <Skeleton className="h-3 w-1/4" />
                </div>
              </div>
            </Card>
          ))
        ) : data?.datasets.length === 0 ? (
          <div className="text-center text-muted-foreground py-8">
            <p>No datasets found matching your criteria.</p>
          </div>
        ) : (
          data?.datasets.map((dataset) => (
            <DatasetCard
              key={dataset.id}
              dataset={dataset}
              isEnabled={enabledSlugs.has(dataset.slug)}
              onToggle={() => handleToggleDataset(dataset)}
              onSelect={() => onSelectDataset?.(dataset.slug)}
              isTogglingEnabled={
                enableMutation.isPending || disableMutation.isPending
              }
            />
          ))
        )}
      </div>

      {/* Footer */}
      {data && (
        <div className="p-3 border-t text-sm text-muted-foreground">
          Showing {data.datasets.length} of {data.total} datasets
        </div>
      )}
    </div>
  );
}

interface DatasetCardProps {
  dataset: DatasetSummary;
  isEnabled: boolean;
  onToggle: () => void;
  onSelect: () => void;
  isTogglingEnabled: boolean;
}

function DatasetCard({
  dataset,
  isEnabled,
  onToggle,
  onSelect,
  isTogglingEnabled,
}: DatasetCardProps) {
  const tier = dataset.tier as DatasetTier;

  return (
    <Card
      className={`p-4 cursor-pointer hover:bg-muted/50 transition-colors ${
        isEnabled ? "border-primary" : ""
      }`}
      onClick={onSelect}
    >
      <div className="flex items-start gap-4">
        {/* Geometry Icon */}
        <div className="flex-shrink-0 w-10 h-10 rounded bg-muted flex items-center justify-center">
          <svg
            className="w-5 h-5 text-muted-foreground"
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={2}
              d={GEOMETRY_ICONS[dataset.geometry_type] || GEOMETRY_ICONS.Polygon}
            />
          </svg>
        </div>

        {/* Content */}
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-1">
            <h3 className="font-medium truncate">{dataset.name}</h3>
            <Badge
              variant="outline"
              className={`text-xs ${TIER_COLORS[tier] || ""}`}
            >
              {tier}
            </Badge>
          </div>

          <p className="text-sm text-muted-foreground line-clamp-2 mb-2">
            {dataset.description || "No description available"}
          </p>

          <div className="flex items-center gap-3 text-xs text-muted-foreground">
            <span className="capitalize">{dataset.category?.replace(/_/g, " ")}</span>
            {dataset.row_count && (
              <>
                <span className="text-muted-foreground/50">|</span>
                <span>{dataset.row_count.toLocaleString()} features</span>
              </>
            )}
            {dataset.source && (
              <>
                <span className="text-muted-foreground/50">|</span>
                <span>{dataset.source}</span>
              </>
            )}
          </div>

          {/* Tags */}
          {dataset.tags && dataset.tags.length > 0 && (
            <div className="flex flex-wrap gap-1 mt-2">
              {dataset.tags.slice(0, 5).map((tag) => (
                <Badge key={tag} variant="secondary" className="text-xs">
                  {tag}
                </Badge>
              ))}
            </div>
          )}
        </div>

        {/* Enable/Disable Button */}
        <Button
          variant={isEnabled ? "default" : "outline"}
          size="sm"
          onClick={(e) => {
            e.stopPropagation();
            onToggle();
          }}
          disabled={isTogglingEnabled || tier !== "free"}
          className="flex-shrink-0"
        >
          {isEnabled ? "Enabled" : tier === "free" ? "Enable" : "Upgrade"}
        </Button>
      </div>
    </Card>
  );
}
