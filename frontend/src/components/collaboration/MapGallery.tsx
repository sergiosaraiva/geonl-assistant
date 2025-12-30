"use client";

/**
 * Map Gallery component for browsing publicly published maps.
 */
import { useState } from "react";
import { usePublicMaps, usePublishedMap } from "@/hooks/useCollaboration";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import type { PublishedMapSummary } from "@/types/collaboration";

interface MapGalleryProps {
  onViewMap?: (mapSlug: string) => void;
}

const CATEGORIES = [
  { value: "", label: "All Categories" },
  { value: "environment", label: "Environment" },
  { value: "urban", label: "Urban Planning" },
  { value: "demographics", label: "Demographics" },
  { value: "transportation", label: "Transportation" },
  { value: "health", label: "Health" },
  { value: "education", label: "Education" },
  { value: "economic", label: "Economic" },
  { value: "other", label: "Other" },
];

const SORT_OPTIONS = [
  { value: "recent", label: "Most Recent" },
  { value: "popular", label: "Most Viewed" },
  { value: "title", label: "Alphabetical" },
];

export function MapGallery({ onViewMap }: MapGalleryProps) {
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [sortBy, setSortBy] = useState("recent");
  const [selectedMap, setSelectedMap] = useState<string | null>(null);

  const { data, isLoading, error } = usePublicMaps({
    search: search || undefined,
    category: category || undefined,
    sort_by: sortBy,
    limit: 20,
  });

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    // Search is reactive via the query params
  };

  if (error) {
    return (
      <div className="text-center py-8">
        <p className="text-red-500">Failed to load maps</p>
        <p className="text-sm text-muted-foreground mt-2">
          {error instanceof Error ? error.message : "Unknown error"}
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Search and Filters */}
      <div className="flex flex-col sm:flex-row gap-4">
        <form onSubmit={handleSearch} className="flex-1">
          <Input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search maps..."
          />
        </form>
        <div className="flex gap-2">
          <Select value={category} onValueChange={setCategory}>
            <SelectTrigger className="w-40">
              <SelectValue placeholder="Category" />
            </SelectTrigger>
            <SelectContent>
              {CATEGORIES.map((cat) => (
                <SelectItem key={cat.value} value={cat.value}>
                  {cat.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <Select value={sortBy} onValueChange={setSortBy}>
            <SelectTrigger className="w-36">
              <SelectValue placeholder="Sort by" />
            </SelectTrigger>
            <SelectContent>
              {SORT_OPTIONS.map((opt) => (
                <SelectItem key={opt.value} value={opt.value}>
                  {opt.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      </div>

      {/* Results */}
      {isLoading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[1, 2, 3, 4, 5, 6].map((i) => (
            <Skeleton key={i} className="h-48 w-full" />
          ))}
        </div>
      ) : data?.maps.length === 0 ? (
        <Card>
          <CardContent className="py-8 text-center">
            <p className="text-muted-foreground">
              {search || category
                ? "No maps found matching your criteria."
                : "No published maps yet."}
            </p>
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {data?.maps.map((map) => (
            <MapCard
              key={map.id}
              map={map}
              onView={() => {
                if (onViewMap) {
                  onViewMap(map.slug);
                } else {
                  setSelectedMap(map.slug);
                }
              }}
            />
          ))}
        </div>
      )}

      {/* Pagination */}
      {data && data.total > data.maps.length && (
        <div className="flex justify-center">
          <p className="text-sm text-muted-foreground">
            Showing {data.maps.length} of {data.total} maps
          </p>
        </div>
      )}

      {/* Map Detail Dialog */}
      {selectedMap && (
        <MapDetailDialog
          slug={selectedMap}
          open={!!selectedMap}
          onOpenChange={(open) => !open && setSelectedMap(null)}
        />
      )}
    </div>
  );
}

interface MapCardProps {
  map: PublishedMapSummary;
  onView: () => void;
}

function MapCard({ map, onView }: MapCardProps) {
  return (
    <Card
      className="cursor-pointer hover:border-primary transition-colors"
      onClick={onView}
    >
      {/* Thumbnail placeholder */}
      <div className="h-32 bg-gradient-to-br from-blue-100 to-green-100 rounded-t-lg flex items-center justify-center">
        <svg
          className="h-12 w-12 text-blue-400"
          fill="none"
          viewBox="0 0 24 24"
          stroke="currentColor"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={1.5}
            d="M9 20l-5.447-2.724A1 1 0 013 16.382V5.618a1 1 0 011.447-.894L9 7m0 13l6-3m-6 3V7m6 10l4.553 2.276A1 1 0 0021 18.382V7.618a1 1 0 00-.553-.894L15 4m0 13V4m0 0L9 7"
          />
        </svg>
      </div>
      <CardHeader className="pb-2">
        <CardTitle className="text-base line-clamp-1">{map.title}</CardTitle>
        {map.description && (
          <CardDescription className="line-clamp-2">
            {map.description}
          </CardDescription>
        )}
      </CardHeader>
      <CardContent>
        <div className="flex items-center justify-between text-sm">
          <span className="text-muted-foreground">by {map.author_name}</span>
          <div className="flex items-center gap-2">
            <span className="text-muted-foreground flex items-center gap-1">
              <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z" />
              </svg>
              {map.view_count}
            </span>
          </div>
        </div>
        {map.tags && map.tags.length > 0 && (
          <div className="flex flex-wrap gap-1 mt-2">
            {map.tags.slice(0, 3).map((tag) => (
              <Badge key={tag} variant="secondary" className="text-xs">
                {tag}
              </Badge>
            ))}
            {map.tags.length > 3 && (
              <Badge variant="outline" className="text-xs">
                +{map.tags.length - 3}
              </Badge>
            )}
          </div>
        )}
      </CardContent>
    </Card>
  );
}

interface MapDetailDialogProps {
  slug: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

function MapDetailDialog({ slug, open, onOpenChange }: MapDetailDialogProps) {
  const { data, isLoading } = usePublishedMap(slug);

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>{isLoading ? "Loading..." : data?.map.title}</DialogTitle>
        </DialogHeader>

        {isLoading ? (
          <div className="space-y-4">
            <Skeleton className="h-64 w-full" />
            <Skeleton className="h-4 w-3/4" />
            <Skeleton className="h-4 w-1/2" />
          </div>
        ) : data ? (
          <div className="space-y-4">
            {/* Map preview placeholder */}
            <div className="h-64 bg-gradient-to-br from-blue-100 to-green-100 rounded-lg flex items-center justify-center">
              <span className="text-muted-foreground">Map Preview</span>
            </div>

            {data.map.description && (
              <p className="text-sm text-muted-foreground">{data.map.description}</p>
            )}

            <div className="flex items-center justify-between text-sm">
              <span>by {data.map.author_name}</span>
              <span className="text-muted-foreground">
                {data.map.view_count} views
              </span>
            </div>

            {data.map.tags && data.map.tags.length > 0 && (
              <div className="flex flex-wrap gap-1">
                {data.map.tags.map((tag) => (
                  <Badge key={tag} variant="secondary">
                    {tag}
                  </Badge>
                ))}
              </div>
            )}

            <div className="flex justify-end gap-2">
              <Button variant="outline" onClick={() => onOpenChange(false)}>
                Close
              </Button>
              <Button>Open Full Map</Button>
            </div>
          </div>
        ) : (
          <p className="text-red-500">Failed to load map details</p>
        )}
      </DialogContent>
    </Dialog>
  );
}
