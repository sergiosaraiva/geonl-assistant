"use client";

/**
 * React hook for real-time collaboration WebSocket connection.
 * Provides user presence, cursor sharing, and typing indicators.
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { useSession } from "next-auth/react";
import type {
  PresenceInfo,
  CollaborationEvent,
  CollaborationState,
} from "@/types/collaboration";

const WS_URL = process.env.NEXT_PUBLIC_WS_URL || "ws://localhost:8000";

interface UseCollaborationWebSocketOptions {
  workspaceId: string | undefined;
  onUserJoined?: (event: CollaborationEvent) => void;
  onUserLeft?: (event: CollaborationEvent) => void;
  onCursorMoved?: (event: CollaborationEvent) => void;
  onTypingStarted?: (event: CollaborationEvent) => void;
  onTypingStopped?: (event: CollaborationEvent) => void;
  onCommentAdded?: (event: CollaborationEvent) => void;
  onContentUpdated?: (event: CollaborationEvent) => void;
}

interface UseCollaborationWebSocketReturn {
  state: CollaborationState;
  sendCursorMove: (x: number, y: number, contentId?: string) => void;
  sendTypingStart: (contentId?: string) => void;
  sendTypingStop: () => void;
  reconnect: () => void;
}

export function useCollaborationWebSocket(
  options: UseCollaborationWebSocketOptions
): UseCollaborationWebSocketReturn {
  const { data: session } = useSession();
  const token = session?.accessToken;

  const [state, setState] = useState<CollaborationState>({
    connected: false,
    workspace_id: options.workspaceId,
    active_users: [],
    typing_users: [],
  });

  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimeoutRef = useRef<NodeJS.Timeout | null>(null);
  const pingIntervalRef = useRef<NodeJS.Timeout | null>(null);

  // Cleanup function
  const cleanup = useCallback(() => {
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current);
      reconnectTimeoutRef.current = null;
    }
    if (pingIntervalRef.current) {
      clearInterval(pingIntervalRef.current);
      pingIntervalRef.current = null;
    }
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }
  }, []);

  // Connect to WebSocket
  const connect = useCallback(() => {
    if (!options.workspaceId || !token) {
      return;
    }

    cleanup();

    const wsUrl = `${WS_URL}/ws/collaboration/${options.workspaceId}?token=${encodeURIComponent(token)}`;
    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;

    ws.onopen = () => {
      console.log(`[Collaboration WS] Connected to workspace ${options.workspaceId}`);
      setState((prev) => ({ ...prev, connected: true }));

      // Start ping interval
      pingIntervalRef.current = setInterval(() => {
        if (ws.readyState === WebSocket.OPEN) {
          ws.send(JSON.stringify({ type: "ping" }));
        }
      }, 30000); // Ping every 30 seconds
    };

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        handleMessage(data);
      } catch (e) {
        console.error("[Collaboration WS] Failed to parse message:", e);
      }
    };

    ws.onerror = (error) => {
      console.error("[Collaboration WS] Error:", error);
    };

    ws.onclose = (event) => {
      console.log(`[Collaboration WS] Disconnected: ${event.code} ${event.reason}`);
      setState((prev) => ({ ...prev, connected: false, active_users: [] }));

      // Reconnect after delay (unless intentionally closed)
      if (event.code !== 1000 && event.code !== 4001 && event.code !== 4003) {
        reconnectTimeoutRef.current = setTimeout(() => {
          console.log("[Collaboration WS] Attempting reconnect...");
          connect();
        }, 3000);
      }
    };

    const handleMessage = (data: Record<string, unknown>) => {
      const type = data.type as string;

      switch (type) {
        case "presence_update":
          setState((prev) => ({
            ...prev,
            active_users: (data.users as PresenceInfo[]) || [],
            typing_users: (data.users as PresenceInfo[])
              ?.filter((u) => u.is_typing)
              .map((u) => u.user_id) || [],
          }));
          break;

        case "user_joined":
          options.onUserJoined?.(data as unknown as CollaborationEvent);
          // Add user to active_users
          setState((prev) => ({
            ...prev,
            active_users: [
              ...prev.active_users.filter((u) => u.user_id !== data.user_id),
              {
                user_id: data.user_id as string,
                username: data.username as string,
                workspace_id: options.workspaceId!,
                color: data.color as string,
                last_seen: new Date().toISOString(),
              },
            ],
          }));
          break;

        case "user_left":
          options.onUserLeft?.(data as unknown as CollaborationEvent);
          // Remove user from active_users
          setState((prev) => ({
            ...prev,
            active_users: prev.active_users.filter((u) => u.user_id !== data.user_id),
          }));
          break;

        case "cursor_moved":
          options.onCursorMoved?.(data as unknown as CollaborationEvent);
          // Update cursor position in active_users
          setState((prev) => ({
            ...prev,
            active_users: prev.active_users.map((u) =>
              u.user_id === data.user_id
                ? { ...u, cursor_position: data.cursor_position as { x: number; y: number } }
                : u
            ),
          }));
          break;

        case "typing_started":
          options.onTypingStarted?.(data as unknown as CollaborationEvent);
          setState((prev) => ({
            ...prev,
            typing_users: [...new Set([...prev.typing_users, data.user_id as string])],
          }));
          break;

        case "typing_stopped":
          options.onTypingStopped?.(data as unknown as CollaborationEvent);
          setState((prev) => ({
            ...prev,
            typing_users: prev.typing_users.filter((id) => id !== data.user_id),
          }));
          break;

        case "comment_added":
          options.onCommentAdded?.(data as unknown as CollaborationEvent);
          break;

        case "content_updated":
          options.onContentUpdated?.(data as unknown as CollaborationEvent);
          break;

        case "pong":
          // Heartbeat response, no action needed
          break;

        case "error":
          console.error("[Collaboration WS] Server error:", data.message);
          break;

        default:
          console.log("[Collaboration WS] Unknown message type:", type);
      }
    };
  }, [options.workspaceId, token, cleanup, options]);

  // Connect on mount / workspace change
  useEffect(() => {
    if (options.workspaceId && token) {
      connect();
    }

    return cleanup;
  }, [options.workspaceId, token, connect, cleanup]);

  // Send cursor move
  const sendCursorMove = useCallback((x: number, y: number, contentId?: string) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({
        type: "cursor_move",
        x,
        y,
        content_id: contentId,
      }));
    }
  }, []);

  // Send typing start
  const sendTypingStart = useCallback((contentId?: string) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({
        type: "typing_start",
        content_id: contentId,
      }));
    }
  }, []);

  // Send typing stop
  const sendTypingStop = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({
        type: "typing_stop",
      }));
    }
  }, []);

  // Manual reconnect
  const reconnect = useCallback(() => {
    connect();
  }, [connect]);

  return {
    state,
    sendCursorMove,
    sendTypingStart,
    sendTypingStop,
    reconnect,
  };
}

/**
 * Hook for typing indicator with debounce.
 * Automatically sends typing_stop after a period of inactivity.
 */
export function useTypingIndicator(
  sendTypingStart: (contentId?: string) => void,
  sendTypingStop: () => void,
  debounceMs: number = 2000
) {
  const timeoutRef = useRef<NodeJS.Timeout | null>(null);
  const isTypingRef = useRef(false);

  const startTyping = useCallback((contentId?: string) => {
    if (!isTypingRef.current) {
      isTypingRef.current = true;
      sendTypingStart(contentId);
    }

    // Reset timeout
    if (timeoutRef.current) {
      clearTimeout(timeoutRef.current);
    }

    timeoutRef.current = setTimeout(() => {
      isTypingRef.current = false;
      sendTypingStop();
    }, debounceMs);
  }, [sendTypingStart, sendTypingStop, debounceMs]);

  const stopTyping = useCallback(() => {
    if (timeoutRef.current) {
      clearTimeout(timeoutRef.current);
      timeoutRef.current = null;
    }
    if (isTypingRef.current) {
      isTypingRef.current = false;
      sendTypingStop();
    }
  }, [sendTypingStop]);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      if (timeoutRef.current) {
        clearTimeout(timeoutRef.current);
      }
    };
  }, []);

  return { startTyping, stopTyping };
}
