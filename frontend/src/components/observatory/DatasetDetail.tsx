"use client";

import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import {
  useDatasetDetail,
  useEnableDataset,
  useDisableDataset,
} from "@/hooks/useObservatory";
import type { DatasetTier } from "@/types";

interface DatasetDetailProps {
  slug: string;
  onBack?: () => void;
}

const TIER_COLORS: Record<DatasetTier, string> = {
  free: "bg-green-100 text-green-800 border-green-200",
  pro: "bg-blue-100 text-blue-800 border-blue-200",
  enterprise: "bg-purple-100 text-purple-800 border-purple-200",
};

export function DatasetDetail({ slug, onBack }: DatasetDetailProps) {
  const { data: dataset, isLoading, error } = useDatasetDetail(slug);
  const enableMutation = useEnableDataset();
  const disableMutation = useDisableDataset();

  const handleToggle = async () => {
    if (!dataset) return;
    if (dataset.is_enabled) {
      await disableMutation.mutateAsync(slug);
    } else {
      await enableMutation.mutateAsync(slug);
    }
  };

  if (isLoading) {
    return (
      <div className="p-4 space-y-4">
        <Skeleton className="h-8 w-1/3" />
        <Skeleton className="h-4 w-2/3" />
        <Skeleton className="h-32 w-full" />
        <Skeleton className="h-48 w-full" />
      </div>
    );
  }

  if (error || !dataset) {
    return (
      <div className="p-4">
        <Button variant="ghost" onClick={onBack} className="mb-4">
          Back to Catalog
        </Button>
        <p className="text-destructive">
          {error ? (error as Error).message : "Dataset not found"}
        </p>
      </div>
    );
  }

  const tier = dataset.tier as DatasetTier;

  return (
    <div className="h-full overflow-auto">
      {/* Header */}
      <div className="p-4 border-b">
        <Button variant="ghost" size="sm" onClick={onBack} className="mb-3">
          <svg
            className="w-4 h-4 mr-1"
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={2}
              d="M15 19l-7-7 7-7"
            />
          </svg>
          Back
        </Button>

        <div className="flex items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 mb-2">
              <h2 className="text-xl font-semibold">{dataset.name}</h2>
              <Badge variant="outline" className={TIER_COLORS[tier]}>
                {tier}
              </Badge>
            </div>
            <p className="text-muted-foreground">{dataset.description}</p>
          </div>

          <Button
            variant={dataset.is_enabled ? "default" : "outline"}
            onClick={handleToggle}
            disabled={
              enableMutation.isPending ||
              disableMutation.isPending ||
              tier !== "free"
            }
          >
            {dataset.is_enabled
              ? "Enabled"
              : tier === "free"
              ? "Enable Dataset"
              : "Upgrade Required"}
          </Button>
        </div>
      </div>

      {/* Content */}
      <div className="p-4 space-y-6">
        {/* Metadata */}
        <Card className="p-4">
          <h3 className="font-medium mb-3">Dataset Information</h3>
          <div className="grid grid-cols-2 gap-4 text-sm">
            <div>
              <p className="text-muted-foreground">Category</p>
              <p className="capitalize">{dataset.category?.replace(/_/g, " ")}</p>
            </div>
            <div>
              <p className="text-muted-foreground">Geometry Type</p>
              <p>{dataset.geometry_type}</p>
            </div>
            <div>
              <p className="text-muted-foreground">Feature Count</p>
              <p>{dataset.row_count?.toLocaleString() || "Unknown"}</p>
            </div>
            <div>
              <p className="text-muted-foreground">Source</p>
              <p>{dataset.source || "Unknown"}</p>
            </div>
            {dataset.license && (
              <div>
                <p className="text-muted-foreground">License</p>
                <p>{dataset.license}</p>
              </div>
            )}
            {dataset.update_frequency && (
              <div>
                <p className="text-muted-foreground">Update Frequency</p>
                <p>{dataset.update_frequency}</p>
              </div>
            )}
            {dataset.last_updated && (
              <div>
                <p className="text-muted-foreground">Last Updated</p>
                <p>{new Date(dataset.last_updated).toLocaleDateString()}</p>
              </div>
            )}
            {dataset.table_name && (
              <div className="col-span-2">
                <p className="text-muted-foreground">Table Name</p>
                <code className="text-xs bg-muted px-2 py-1 rounded">
                  {dataset.table_name}
                </code>
              </div>
            )}
          </div>
        </Card>

        {/* Schema */}
        {dataset.column_schema && dataset.column_schema.length > 0 && (
          <Card className="p-4">
            <h3 className="font-medium mb-3">Schema</h3>
            <div className="overflow-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b">
                    <th className="text-left py-2 pr-4">Column</th>
                    <th className="text-left py-2 pr-4">Type</th>
                    <th className="text-left py-2">Description</th>
                  </tr>
                </thead>
                <tbody>
                  {dataset.column_schema.map((col) => (
                    <tr key={col.name} className="border-b last:border-0">
                      <td className="py-2 pr-4">
                        <code className="text-xs bg-muted px-1 rounded">
                          {col.name}
                        </code>
                      </td>
                      <td className="py-2 pr-4 text-muted-foreground">
                        {col.type}
                      </td>
                      <td className="py-2 text-muted-foreground">
                        {col.description || "-"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        )}

        {/* Tags */}
        {dataset.tags && dataset.tags.length > 0 && (
          <Card className="p-4">
            <h3 className="font-medium mb-3">Tags</h3>
            <div className="flex flex-wrap gap-2">
              {dataset.tags.map((tag) => (
                <Badge key={tag} variant="secondary">
                  {tag}
                </Badge>
              ))}
            </div>
          </Card>
        )}

        {/* Usage Hint */}
        {dataset.is_enabled && (
          <Card className="p-4 bg-muted/50">
            <h3 className="font-medium mb-2">How to Query</h3>
            <p className="text-sm text-muted-foreground mb-2">
              This dataset is enabled and ready to use. Try queries like:
            </p>
            <ul className="text-sm space-y-1">
              <li>
                <code className="bg-muted px-2 py-0.5 rounded">
                  &quot;Show all features from {dataset.name}&quot;
                </code>
              </li>
              <li>
                <code className="bg-muted px-2 py-0.5 rounded">
                  &quot;Find {dataset.geometry_type === "Point" ? "locations" : "areas"} in {dataset.name}&quot;
                </code>
              </li>
            </ul>
          </Card>
        )}
      </div>
    </div>
  );
}
