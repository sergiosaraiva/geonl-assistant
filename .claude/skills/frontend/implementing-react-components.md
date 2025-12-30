---
name: implementing-react-components
description: Creates React components for the GeoNL frontend using Next.js 14 App Router, TypeScript, and shadcn/ui. Use when building UI components for chat interface, map views, data tables, or operation dialogs.
---

# Implementing React Components

## Quick Reference

- Use functional components with TypeScript strict mode
- Place domain components in `frontend/src/components/[domain]/`
- Use shadcn/ui primitives from `@/components/ui/`
- Add `"use client"` directive for components with hooks/interactivity
- Export named components, not default exports

## When to Use

- Creating new UI components for chat, map, or results display
- Building reusable components that combine shadcn/ui primitives
- Implementing feature-specific views (ChatInterface, MapView, LayerPanel)
- Adding interactive elements to the query interface

## When NOT to Use

- For global state logic (use `managing-zustand-state` skill)
- For API data fetching (use `using-tanstack-query` skill)
- For pure utility functions (place in `lib/utils.ts`)

## Implementation Guide

```
Is this a domain-specific component?
├─ Yes → Place in frontend/src/components/[domain]/
│   ├─ Chat component? → frontend/src/components/chat/
│   ├─ Map component? → frontend/src/components/map/
│   ├─ Data display? → frontend/src/components/data/
│   └─ Operations? → frontend/src/components/operations/
└─ No → Is it a reusable UI primitive?
    ├─ Yes → Extend shadcn/ui in frontend/src/components/ui/
    └─ No → Create in frontend/src/components/shared/
```

## Examples

**Example 1: Chat Interface with Zustand and Hooks**

```typescript
// From: frontend/src/components/chat/ChatInterface.tsx:1-92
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
    addMessage({
      role: "user",
      content: query,
    });
    executeQuery({ query, session_id: sessionId });
  };

  return (
    <div className={`flex h-full flex-col ${className || ""}`}>
      <header className="flex items-center justify-between border-b p-4">
        {/* Header content */}
      </header>

      <ScrollArea className="flex-1" ref={scrollRef}>
        <div className="space-y-4 p-4">
          {messages.length === 0 ? (
            <EmptyState />
          ) : (
            messages.map((message) => (
              <MessageBubble
                key={message.id}
                message={message}
                onSuggestionClick={handleSubmit}
              />
            ))
          )}
        </div>
      </ScrollArea>

      <footer className="border-t p-4">
        <QueryInput onSubmit={handleSubmit} isLoading={isQuerying} />
      </footer>
    </div>
  );
}
```

**Explanation**: Uses `"use client"` for interactivity. Extracts state from Zustand store with destructuring. Uses custom hook `useNLQuery` for API calls. Passes callbacks to child components.

**Example 2: Props Interface Pattern**

```typescript
// From: frontend/src/components/chat/ChatInterface.tsx:12-14
interface ChatInterfaceProps {
  className?: string;
}

export function ChatInterface({ className }: ChatInterfaceProps) {
  // ...
}
```

**Pattern rules**:
- Interface name: `{ComponentName}Props`
- Use `className?: string` for composable styling
- Extract and name handlers as functions (not inline)
- Destructure props in function signature

**Example 3: Empty State Component (Co-located)**

```typescript
// From: frontend/src/components/chat/ChatInterface.tsx:94-123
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
```

**Explanation**: Simple helper component co-located in same file. Not exported (private to module). Uses shadcn color tokens (`bg-primary/10`, `text-muted-foreground`).

**Example 4: Component with Callback Props**

```typescript
// From: frontend/src/components/chat/QueryInput.tsx (pattern)
interface QueryInputProps {
  onSubmit: (query: string) => void;
  isLoading?: boolean;
  placeholder?: string;
}

export function QueryInput({ onSubmit, isLoading, placeholder }: QueryInputProps) {
  const [value, setValue] = useState("");

  const handleSubmit = () => {
    if (value.trim() && !isLoading) {
      onSubmit(value.trim());
      setValue("");
    }
  };

  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  return (
    <div className="flex gap-2">
      <Textarea
        value={value}
        onChange={(e) => setValue(e.target.value)}
        onKeyDown={handleKeyDown}
        placeholder={placeholder ?? "Ask a question..."}
        disabled={isLoading}
      />
      <Button onClick={handleSubmit} disabled={isLoading || !value.trim()}>
        <Send className="h-4 w-4" />
      </Button>
    </div>
  );
}
```

**Explanation**: Callback props use `on` prefix. Local state for form input. Handles Enter key submission. Clears input after submit.

## Quality Checklist

- [ ] Component uses TypeScript with explicit `Props` interface
- [ ] Uses `"use client"` directive if has hooks/state/event handlers
- [ ] Follows naming: `PascalCase` for component, `camelCase` for props/handlers
- [ ] Imports shadcn primitives from `@/components/ui/`
- [ ] Uses Tailwind classes, no inline styles
- [ ] No prop drilling for global state (use Zustand)

## Common Mistakes

- **Using default exports**: Named exports enable better tree-shaking → Use `export function ComponentName`
- **Missing 'use client' directive**: Components with hooks need it → Add `"use client"` at file top
- **Hardcoding colors**: Use shadcn tokens → `bg-primary`, `text-muted-foreground` not hex values
- **Inline handlers in JSX**: Hard to debug → Extract to named functions (`handleSubmit`, `handleClick`)
- **Prop drilling global state**: Couples components → Use Zustand store directly in child components

## Validation

- [ ] Component renders without TypeScript errors
- [ ] Follows patterns in `frontend/src/components/chat/ChatInterface.tsx`
- [ ] Interactive elements have proper aria labels
- [ ] Responsive on mobile viewports

## Related Skills

- [managing-zustand-state](../frontend/managing-zustand-state.md) - For global state
- [using-tanstack-query](../frontend/using-tanstack-query.md) - For API data
- [writing-unit-tests](../testing/writing-unit-tests.md) - For component testing
