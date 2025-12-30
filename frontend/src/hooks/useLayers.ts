"use client";

import { useQuery } from "@tanstack/react-query";
import { useSession } from "next-auth/react";
import { getLayers, getLayerById } from "@/lib/api";
import type { LayerInfo } from "@/types";

export function useLayers() {
  const { data: session } = useSession();
  const token = session?.accessToken;

  return useQuery<LayerInfo[]>({
    queryKey: ["layers"],
    queryFn: () => getLayers(token),
    staleTime: 5 * 60 * 1000, // 5 minutes
  });
}

export function useLayer(id: string) {
  const { data: session } = useSession();
  const token = session?.accessToken;

  return useQuery<LayerInfo>({
    queryKey: ["layers", id],
    queryFn: () => getLayerById(id, token),
    enabled: !!id,
    staleTime: 5 * 60 * 1000,
  });
}
