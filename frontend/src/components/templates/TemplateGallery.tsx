"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { TemplateCard } from "./TemplateCard";
import { useTemplates, useFeaturedTemplates } from "@/hooks/useTemplates";
import type { TemplateSummary, TemplateCategory } from "@/types";

interface TemplateGalleryProps {
  onSelectTemplate?: (template: TemplateSummary) => void;
  showFeatured?: boolean;
}

const CATEGORY_LABELS: Record<TemplateCategory | string, string> = {
  retail_real_estate: "Retail & Real Estate",
  logistics_operations: "Logistics & Operations",
  marketing_sales: "Marketing & Sales",
  public_sector: "Public Sector",
  custom: "Custom",
};

export function TemplateGallery({ onSelectTemplate, showFeatured = true }: TemplateGalleryProps) {
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedCategory, setSelectedCategory] = useState<string | undefined>();

  const { data: featuredData, isLoading: isFeaturedLoading } = useFeaturedTemplates(6);
  const { data, isLoading, error } = useTemplates({
    search: searchQuery || undefined,
    category: selectedCategory,
    limit: 50,
  });

  const handleSelectTemplate = (template: TemplateSummary) => {
    onSelectTemplate?.(template);
  };

  if (error) {
    return (
      <div className="p-4 text-destructive">
        <p>Failed to load templates: {(error as Error).message}</p>
      </div>
    );
  }

  return (
    <div className="h-full flex flex-col">
      {/* Featured Section */}
      {showFeatured && !searchQuery && !selectedCategory && (
        <div className="p-4 border-b">
          <h2 className="text-lg font-semibold mb-3">Featured Templates</h2>
          {isFeaturedLoading ? (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
              {Array.from({ length: 3 }).map((_, i) => (
                <Skeleton key={i} className="h-32 rounded-lg" />
              ))}
            </div>
          ) : featuredData && featuredData.length > 0 ? (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
              {featuredData.map((template) => (
                <TemplateCard
                  key={template.id}
                  template={template}
                  onClick={() => handleSelectTemplate(template)}
                />
              ))}
            </div>
          ) : null}
        </div>
      )}

      {/* Search and Filters */}
      <div className="p-4 space-y-3 border-b">
        <Input
          placeholder="Search templates..."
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
              >
                {CATEGORY_LABELS[cat] || cat.replace(/_/g, " ")}
              </Button>
            ))}
          </div>
        )}
      </div>

      {/* Template List */}
      <div className="flex-1 overflow-auto p-4 space-y-3">
        {isLoading ? (
          // Loading skeletons
          Array.from({ length: 5 }).map((_, i) => (
            <Skeleton key={i} className="h-28 rounded-lg" />
          ))
        ) : data?.templates.length === 0 ? (
          <div className="text-center text-muted-foreground py-8">
            <p>No templates found matching your criteria.</p>
            {(searchQuery || selectedCategory) && (
              <Button
                variant="link"
                className="mt-2"
                onClick={() => {
                  setSearchQuery("");
                  setSelectedCategory(undefined);
                }}
              >
                Clear filters
              </Button>
            )}
          </div>
        ) : (
          data?.templates.map((template) => (
            <TemplateCard
              key={template.id}
              template={template}
              onClick={() => handleSelectTemplate(template)}
            />
          ))
        )}
      </div>

      {/* Footer */}
      {data && (
        <div className="p-3 border-t text-sm text-muted-foreground">
          Showing {data.templates.length} of {data.total} templates
        </div>
      )}
    </div>
  );
}

export default TemplateGallery;
