"use client";

import { useState, useMemo } from "react";
import { useAppStore } from "@/stores/appStore";
import { Button, ScrollArea, Badge, Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "@/components/ui";
import { Table2, Download, ChevronUp, ChevronDown, X, MapPin } from "lucide-react";
import type { Feature, Geometry } from "geojson";

interface DataTableProps {
  className?: string;
  onClose?: () => void;
}

export function DataTable({ className, onClose }: DataTableProps) {
  const { queryResults, setSelectedFeature } = useAppStore();
  const [sortColumn, setSortColumn] = useState<string | null>(null);
  const [sortDirection, setSortDirection] = useState<"asc" | "desc">("asc");

  type RowData = {
    _feature: Feature<Geometry>;
    _index: number;
    [key: string]: unknown;
  };

  // Extract columns and rows from GeoJSON
  const { columns, rows } = useMemo(() => {
    if (!queryResults?.features?.length) {
      return { columns: [] as string[], rows: [] as RowData[] };
    }

    // Get all unique property keys
    const allKeys = new Set<string>();
    queryResults.features.forEach((feature) => {
      if (feature.properties) {
        Object.keys(feature.properties).forEach((key) => {
          // Exclude internal/geometry fields
          if (!["geom", "geometry", "_layer"].includes(key.toLowerCase())) {
            allKeys.add(key);
          }
        });
      }
    });

    const cols = Array.from(allKeys);

    // Create rows with feature reference
    const rowData: RowData[] = queryResults.features.map((feature, index) => ({
      _feature: feature,
      _index: index,
      ...feature.properties,
    }));

    return { columns: cols, rows: rowData };
  }, [queryResults]);

  // Sort rows
  const sortedRows = useMemo(() => {
    if (!sortColumn) return rows;

    return [...rows].sort((a, b) => {
      const aVal = a[sortColumn];
      const bVal = b[sortColumn];

      if (aVal === null || aVal === undefined) return 1;
      if (bVal === null || bVal === undefined) return -1;

      const comparison =
        typeof aVal === "number" && typeof bVal === "number"
          ? aVal - bVal
          : String(aVal).localeCompare(String(bVal));

      return sortDirection === "asc" ? comparison : -comparison;
    });
  }, [rows, sortColumn, sortDirection]);

  const handleSort = (column: string) => {
    if (sortColumn === column) {
      setSortDirection(sortDirection === "asc" ? "desc" : "asc");
    } else {
      setSortColumn(column);
      setSortDirection("asc");
    }
  };

  const handleRowClick = (row: RowData) => {
    setSelectedFeature(row._feature);
  };

  const handleExport = () => {
    if (!queryResults) return;

    // Export as GeoJSON
    const blob = new Blob([JSON.stringify(queryResults, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `geonl-export-${Date.now()}.geojson`;
    a.click();
    URL.revokeObjectURL(url);
  };

  if (!queryResults?.features?.length) {
    return (
      <div className={`flex items-center justify-center p-8 ${className || ""}`}>
        <div className="text-center text-muted-foreground">
          <Table2 className="mx-auto h-12 w-12 opacity-50" />
          <p className="mt-2">No data to display</p>
          <p className="text-sm">Run a query to see results here</p>
        </div>
      </div>
    );
  }

  return (
    <div className={`flex flex-col ${className || ""}`}>
      {/* Header */}
      <div className="flex items-center justify-between border-b px-4 py-2">
        <div className="flex items-center gap-2">
          <Table2 className="h-4 w-4 text-muted-foreground" />
          <span className="text-sm font-medium">Results</span>
          <Badge variant="secondary">{rows.length} rows</Badge>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm" onClick={handleExport}>
            <Download className="mr-1 h-4 w-4" />
            Export
          </Button>
          {onClose && (
            <Button variant="ghost" size="icon" onClick={onClose}>
              <X className="h-4 w-4" />
            </Button>
          )}
        </div>
      </div>

      {/* Table */}
      <ScrollArea className="flex-1">
        <div className="min-w-full">
          <table className="w-full text-sm">
            <thead className="bg-muted/50 sticky top-0">
              <tr>
                <th className="w-10 px-2 py-2 text-left">
                  <MapPin className="h-4 w-4 text-muted-foreground" />
                </th>
                {columns.map((column) => (
                  <th
                    key={column}
                    className="cursor-pointer px-3 py-2 text-left font-medium hover:bg-muted"
                    onClick={() => handleSort(column)}
                  >
                    <div className="flex items-center gap-1">
                      <span className="truncate">
                        {formatColumnName(column)}
                      </span>
                      {sortColumn === column && (
                        sortDirection === "asc" ? (
                          <ChevronUp className="h-4 w-4" />
                        ) : (
                          <ChevronDown className="h-4 w-4" />
                        )
                      )}
                    </div>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {sortedRows.map((row, idx) => (
                <tr
                  key={row._index as number}
                  className="cursor-pointer border-b hover:bg-muted/50"
                  onClick={() => handleRowClick(row)}
                >
                  <td className="px-2 py-2 text-center text-xs text-muted-foreground">
                    {idx + 1}
                  </td>
                  {columns.map((column) => {
                    const formatted = formatCellValue(row[column]);
                    return (
                      <td key={column} className="max-w-[200px] px-3 py-2">
                        {formatted.isTruncated && formatted.full ? (
                          <TooltipProvider>
                            <Tooltip>
                              <TooltipTrigger asChild>
                                <span className="truncate block cursor-help">
                                  {formatted.display}
                                </span>
                              </TooltipTrigger>
                              <TooltipContent
                                side="top"
                                className="max-w-md max-h-64 overflow-auto whitespace-pre-wrap"
                              >
                                {formatted.full}
                              </TooltipContent>
                            </Tooltip>
                          </TooltipProvider>
                        ) : (
                          <span className="truncate block">
                            {formatted.display}
                          </span>
                        )}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </ScrollArea>
    </div>
  );
}

function formatColumnName(name: string): string {
  return name
    .replace(/_/g, " ")
    .replace(/\b\w/g, (l) => l.toUpperCase());
}

const MAX_CELL_LENGTH = 500;

interface FormattedValue {
  display: string;
  full: string | null;
  isTruncated: boolean;
}

function formatCellValue(value: unknown): FormattedValue {
  // Handle null/undefined
  if (value === null || value === undefined) {
    return { display: "—", full: null, isTruncated: false };
  }

  // Handle boolean
  if (typeof value === "boolean") {
    const display = value ? "Yes" : "No";
    return { display, full: null, isTruncated: false };
  }

  // Handle number
  if (typeof value === "number") {
    const display = Number.isInteger(value)
      ? value.toLocaleString()
      : value.toLocaleString(undefined, { maximumFractionDigits: 2 });
    return { display, full: null, isTruncated: false };
  }

  // Handle string
  if (typeof value === "string") {
    if (value.length > MAX_CELL_LENGTH) {
      return {
        display: value.substring(0, MAX_CELL_LENGTH) + "…",
        full: value,
        isTruncated: true,
      };
    }
    return { display: value, full: null, isTruncated: false };
  }

  // Handle array
  if (Array.isArray(value)) {
    const display = `[Array: ${value.length} items]`;
    const full = JSON.stringify(value, null, 2);
    return {
      display,
      full: full.length > MAX_CELL_LENGTH ? full.substring(0, MAX_CELL_LENGTH) + "…" : full,
      isTruncated: true,
    };
  }

  // Handle object
  if (typeof value === "object") {
    const keys = Object.keys(value as object);
    if (keys.length === 0) {
      return { display: "[Empty Object]", full: null, isTruncated: false };
    }
    const display = `[Object: ${keys.length} properties]`;
    const full = JSON.stringify(value, null, 2);
    return {
      display,
      full: full.length > MAX_CELL_LENGTH ? full.substring(0, MAX_CELL_LENGTH) + "…" : full,
      isTruncated: true,
    };
  }

  // Fallback for any other type
  const str = String(value);
  if (str.length > MAX_CELL_LENGTH) {
    return {
      display: str.substring(0, MAX_CELL_LENGTH) + "…",
      full: str,
      isTruncated: true,
    };
  }
  return { display: str, full: null, isTruncated: false };
}
