"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useSession } from "next-auth/react";
import {
  getObservatoryDatasets,
  getDatasetDetail,
  enableDataset,
  disableDataset,
  getEnabledDatasets,
  getDatasetPreview,
  type DatasetSearchParams,
} from "@/lib/api";
import type {
  DatasetCatalogResponse,
  DatasetDetail,
  EnabledDatasetsResponse,
  DatasetPreviewResponse,
} from "@/types";

export function useObservatoryDatasets(params: DatasetSearchParams = {}) {
  const { data: session } = useSession();
  const token = session?.accessToken;

  return useQuery<DatasetCatalogResponse>({
    queryKey: ["observatory", "datasets", params],
    queryFn: () => getObservatoryDatasets(params, token),
    staleTime: 5 * 60 * 1000, // 5 minutes
  });
}

export function useDatasetDetail(slug: string) {
  const { data: session } = useSession();
  const token = session?.accessToken;

  return useQuery<DatasetDetail>({
    queryKey: ["observatory", "dataset", slug],
    queryFn: () => getDatasetDetail(slug, token),
    enabled: !!slug,
    staleTime: 5 * 60 * 1000,
  });
}

export function useEnabledDatasets() {
  const { data: session } = useSession();
  const token = session?.accessToken;

  return useQuery<EnabledDatasetsResponse>({
    queryKey: ["observatory", "enabled"],
    queryFn: () => getEnabledDatasets(token),
    enabled: !!token,
    staleTime: 1 * 60 * 1000, // 1 minute
  });
}

export function useDatasetPreview(
  slug: string,
  params: { bbox?: string; limit?: number } = {}
) {
  const { data: session } = useSession();
  const token = session?.accessToken;

  return useQuery<DatasetPreviewResponse>({
    queryKey: ["observatory", "preview", slug, params],
    queryFn: () => getDatasetPreview(slug, params, token),
    enabled: !!slug && !!token,
    staleTime: 5 * 60 * 1000,
  });
}

export function useEnableDataset() {
  const { data: session } = useSession();
  const token = session?.accessToken;
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (slug: string) => enableDataset(slug, token),
    onSuccess: () => {
      // Invalidate relevant queries
      queryClient.invalidateQueries({ queryKey: ["observatory", "enabled"] });
      queryClient.invalidateQueries({ queryKey: ["observatory", "datasets"] });
      queryClient.invalidateQueries({ queryKey: ["observatory", "dataset"] });
    },
  });
}

export function useDisableDataset() {
  const { data: session } = useSession();
  const token = session?.accessToken;
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (slug: string) => disableDataset(slug, token),
    onSuccess: () => {
      // Invalidate relevant queries
      queryClient.invalidateQueries({ queryKey: ["observatory", "enabled"] });
      queryClient.invalidateQueries({ queryKey: ["observatory", "datasets"] });
      queryClient.invalidateQueries({ queryKey: ["observatory", "dataset"] });
    },
  });
}
