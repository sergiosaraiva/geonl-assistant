"use client";

import { useEffect, useRef } from "react";
import { ScrollArea } from "@/components/ui";
import { MessageBubble } from "./MessageBubble";
import { QueryInput } from "./QueryInput";
import { useAppStore } from "@/stores/appStore";
import { useNLQuery } from "@/hooks/useNLQuery";
import { Map, MessageSquare, Trash2 } from "lucide-react";
import { Button } from "@/components/ui";

interface ChatInterfaceProps {
  className?: string;
}

export function ChatInterface({ className }: ChatInterfaceProps) {
  const { messages, isQuerying, clearMessages, addMessage, sessionId } = useAppStore();
  const { mutate: executeQuery } = useNLQuery();
  const scrollRef = useRef<HTMLDivElement>(null);

  // Auto-scroll to bottom on new messages
  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages]);

  const handleSubmit = (query: string) => {
    // Add user message
    addMessage({
      role: "user",
      content: query,
    });

    // Execute query
    executeQuery({ query, session_id: sessionId });
  };

  const handleSuggestionClick = (suggestion: string) => {
    handleSubmit(suggestion);
  };

  return (
    <div className={`flex h-full flex-col ${className || ""}`}>
      {/* Header */}
      <header className="flex items-center justify-between border-b p-4">
        <div className="flex items-center gap-2">
          <Map className="h-5 w-5 text-primary" />
          <div>
            <h1 className="text-lg font-semibold">GeoNL Assistant</h1>
            <p className="text-xs text-muted-foreground">
              Query geographic data with natural language
            </p>
          </div>
        </div>
        {messages.length > 0 && (
          <Button
            variant="ghost"
            size="sm"
            onClick={clearMessages}
            className="text-muted-foreground hover:text-destructive"
          >
            <Trash2 className="h-4 w-4 mr-1" />
            Clear
          </Button>
        )}
      </header>

      {/* Messages */}
      <ScrollArea className="flex-1" ref={scrollRef}>
        <div className="space-y-4 p-4">
          {messages.length === 0 ? (
            <EmptyState />
          ) : (
            messages.map((message) => (
              <MessageBubble
                key={message.id}
                message={message}
                onSuggestionClick={handleSuggestionClick}
              />
            ))
          )}
        </div>
      </ScrollArea>

      {/* Input */}
      <footer className="border-t p-4">
        <QueryInput onSubmit={handleSubmit} isLoading={isQuerying} />
      </footer>
    </div>
  );
}

function EmptyState() {
  return (
    <div className="flex flex-col items-center justify-center py-12 text-center">
      <div className="rounded-full bg-primary/10 p-4">
        <MessageSquare className="h-8 w-8 text-primary" />
      </div>
      <h3 className="mt-4 font-semibold">Start a conversation</h3>
      <p className="mt-2 max-w-xs text-sm text-muted-foreground">
        Ask questions about geographic data in plain English
      </p>
      <div className="mt-6 space-y-2">
        <p className="text-xs font-medium text-muted-foreground">Try asking:</p>
        <div className="flex flex-wrap justify-center gap-2">
          {[
            "Show all parks in Manhattan",
            "Find hospitals near Central Park",
            "Which districts have flood zones?",
          ].map((example) => (
            <span
              key={example}
              className="rounded-full bg-muted px-3 py-1.5 text-xs"
            >
              {example}
            </span>
          ))}
        </div>
      </div>
    </div>
  );
}
