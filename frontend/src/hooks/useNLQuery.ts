"use client";

import { useMutation } from "@tanstack/react-query";
import { useSession } from "next-auth/react";
import { executeNLQuery } from "@/lib/api";
import { useAppStore } from "@/stores/appStore";
import { useMapInteractionStore } from "@/stores/mapInteractionStore";
import type { QueryRequest, QueryResponse } from "@/types";

export function useNLQuery() {
  const { data: session } = useSession();
  const { addMessage, updateLastMessage, setQuerying, setQueryResults } = useAppStore();
  const { getSpatialContext, clearAll: clearSpatialContext } = useMapInteractionStore();

  return useMutation({
    mutationFn: async (request: QueryRequest) => {
      // Get token from session
      const token = session?.accessToken;

      // Include spatial context in request if available
      const spatialContext = getSpatialContext();
      const enrichedRequest: QueryRequest = {
        ...request,
        ...(spatialContext && { spatial_context: spatialContext }),
      };

      return executeNLQuery(enrichedRequest, token);
    },
    onMutate: () => {
      setQuerying(true);
      // Add placeholder assistant message
      addMessage({
        role: "assistant",
        content: "",
        isLoading: true,
      });
    },
    onSuccess: (data: QueryResponse) => {
      // Update the loading message with actual response
      updateLastMessage({
        content: data.explanation || `Found ${data.result_count} results.`,
        isLoading: false,
        geojson: data.geojson,
        suggestions: data.suggestions,
      });

      // Update map with results
      if (data.geojson) {
        setQueryResults(data.geojson);
      }

      // Clear spatial context after successful query
      clearSpatialContext();
    },
    onError: (error: Error) => {
      updateLastMessage({
        content: "Sorry, I couldn't process your query.",
        isLoading: false,
        error: error.message,
      });
    },
    onSettled: () => {
      setQuerying(false);
    },
  });
}
