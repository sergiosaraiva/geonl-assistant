import { useCallback } from "react";
import { useSession } from "next-auth/react";
import { useAppStore } from "@/stores/appStore";
import {
  parseOperation as apiParseOperation,
  confirmOperation as apiConfirmOperation,
  getSessionLayers,
  deleteLayer as apiDeleteLayer,
} from "@/lib/api";
import type { OperationPreview, OperationResult, TemporaryLayer } from "@/types";

interface UseOperationReturn {
  parseOperation: (query: string) => Promise<OperationPreview | null>;
  confirmOperation: (outputName?: string) => Promise<OperationResult | null>;
  cancelOperation: () => void;
  refreshLayers: () => Promise<void>;
  deleteLayer: (layerId: string) => Promise<void>;
  preview: OperationPreview | null;
  showConfirm: boolean;
  isExecuting: boolean;
  temporaryLayers: TemporaryLayer[];
}

export function useOperation(): UseOperationReturn {
  const { data: session } = useSession();
  const {
    sessionId,
    operationPreview,
    showOperationConfirm,
    isExecutingOperation,
    temporaryLayers,
    setOperationPreview,
    setShowOperationConfirm,
    setExecutingOperation,
    setTemporaryLayers,
    addTemporaryLayer,
    removeTemporaryLayer,
    addMessage,
    setQueryResults,
  } = useAppStore();

  const parseOperation = useCallback(
    async (query: string): Promise<OperationPreview | null> => {
      try {
        const preview = await apiParseOperation(
          { query, session_id: sessionId },
          session?.accessToken
        );

        setOperationPreview(preview);

        if (preview.requires_confirmation) {
          setShowOperationConfirm(true);
        } else {
          // Auto-execute if confirmation not required
          setExecutingOperation(true);
          try {
            const result = await apiConfirmOperation(
              { operation_id: preview.operation_id },
              session?.accessToken
            );

            handleOperationResult(result);
            return preview;
          } finally {
            setExecutingOperation(false);
          }
        }

        return preview;
      } catch (error) {
        console.error("Failed to parse operation:", error);
        throw error;
      }
    },
    [sessionId, session?.accessToken]
  );

  const confirmOperation = useCallback(
    async (outputName?: string): Promise<OperationResult | null> => {
      if (!operationPreview) {
        return null;
      }

      setExecutingOperation(true);
      try {
        const result = await apiConfirmOperation(
          {
            operation_id: operationPreview.operation_id,
            output_name: outputName,
          },
          session?.accessToken
        );

        handleOperationResult(result);
        setShowOperationConfirm(false);
        setOperationPreview(null);

        return result;
      } catch (error) {
        console.error("Failed to confirm operation:", error);
        throw error;
      } finally {
        setExecutingOperation(false);
      }
    },
    [operationPreview, session?.accessToken]
  );

  const handleOperationResult = (result: OperationResult) => {
    // Update map with results
    setQueryResults(result.geojson);

    // Add result message to chat
    addMessage({
      role: "assistant",
      content: result.explanation,
      geojson: result.geojson,
      suggestions: result.suggestions,
      operationResult: result,
    });

    // Refresh temporary layers
    refreshLayers();
  };

  const cancelOperation = useCallback(() => {
    setShowOperationConfirm(false);
    setOperationPreview(null);
  }, []);

  const refreshLayers = useCallback(async () => {
    try {
      const layers = await getSessionLayers(sessionId, session?.accessToken);
      setTemporaryLayers(layers);
    } catch (error) {
      console.error("Failed to refresh layers:", error);
    }
  }, [sessionId, session?.accessToken]);

  const deleteLayer = useCallback(
    async (layerId: string) => {
      try {
        await apiDeleteLayer(sessionId, layerId, session?.accessToken);
        removeTemporaryLayer(layerId);
      } catch (error) {
        console.error("Failed to delete layer:", error);
        throw error;
      }
    },
    [sessionId, session?.accessToken]
  );

  return {
    parseOperation,
    confirmOperation,
    cancelOperation,
    refreshLayers,
    deleteLayer,
    preview: operationPreview,
    showConfirm: showOperationConfirm,
    isExecuting: isExecutingOperation,
    temporaryLayers,
  };
}
