"use client";

import { useState } from "react";
import { useSession } from "next-auth/react";
import { redirect } from "next/navigation";
import { ChatInterface } from "@/components/chat";
import { MapView } from "@/components/map";
import { DataTable } from "@/components/data";
import { Button } from "@/components/ui";
import { useAppStore } from "@/stores/appStore";
import { Table2, Map, PanelLeftClose, PanelLeft } from "lucide-react";
import AnalyticsSlidePanel from "@/components/analytics/AnalyticsSlidePanel";

export default function Home() {
  const { data: session, status } = useSession();
  const { queryResults } = useAppStore();
  const [showTable, setShowTable] = useState(false);
  const [showChat, setShowChat] = useState(true);

  // Redirect to login if not authenticated
  if (status === "loading") {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <div className="text-muted-foreground">Loading...</div>
      </div>
    );
  }

  if (status === "unauthenticated") {
    redirect("/login");
  }

  const hasResults = queryResults && queryResults.features?.length > 0;

  return (
    <main className="flex h-screen overflow-hidden">
      {/* Chat Sidebar */}
      {showChat && (
        <aside className="w-[400px] shrink-0 border-r bg-card">
          <ChatInterface className="h-full" />
        </aside>
      )}

      {/* Main Content Area */}
      <div className="flex flex-1 flex-col">
        {/* Toolbar */}
        <div className="flex items-center justify-between border-b bg-card px-4 py-2">
          <div className="flex items-center gap-2">
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setShowChat(!showChat)}
              title={showChat ? "Hide chat" : "Show chat"}
            >
              {showChat ? (
                <PanelLeftClose className="h-4 w-4" />
              ) : (
                <PanelLeft className="h-4 w-4" />
              )}
            </Button>
            <span className="text-sm text-muted-foreground">
              {session?.user?.email}
            </span>
          </div>
          <div className="flex items-center gap-2">
            {hasResults && (
              <Button
                variant={showTable ? "default" : "outline"}
                size="sm"
                onClick={() => setShowTable(!showTable)}
              >
                <Table2 className="mr-1 h-4 w-4" />
                Data Table
              </Button>
            )}
          </div>
        </div>

        {/* Map and Table Container */}
        <div className="relative flex-1">
          {/* Map */}
          <MapView className={showTable ? "h-1/2" : "h-full"} />

          {/* Data Table (shown below map when enabled) */}
          {showTable && hasResults && (
            <div className="h-1/2 border-t bg-card">
              <DataTable
                className="h-full"
                onClose={() => setShowTable(false)}
              />
            </div>
          )}

          {/* Empty state overlay when no results */}
          {!hasResults && (
            <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
              <div className="rounded-lg bg-card/80 p-6 text-center shadow-lg backdrop-blur">
                <Map className="mx-auto h-12 w-12 text-muted-foreground opacity-50" />
                <p className="mt-2 font-medium">No results yet</p>
                <p className="text-sm text-muted-foreground">
                  Ask a question to see data on the map
                </p>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Analytics Slide Panel */}
      <AnalyticsSlidePanel />
    </main>
  );
}
