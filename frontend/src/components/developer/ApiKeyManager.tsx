"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useSession } from "next-auth/react";
import {
  getApiKeys,
  createApiKey,
  updateApiKey,
  deleteApiKey,
  getApiKeyUsage,
} from "@/lib/api";
import type {
  APIKey,
  APIKeyCreated,
  CreateAPIKeyRequest,
  APIKeyUsageResponse,
} from "@/types";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Key,
  Plus,
  Copy,
  Trash2,
  Eye,
  EyeOff,
  AlertTriangle,
  Check,
  BarChart3,
  Clock,
  Activity,
} from "lucide-react";

const AVAILABLE_SCOPES: { key: string; description: string }[] = [
  { key: "query:read", description: "Execute natural language queries" },
  { key: "layers:read", description: "List and view layer metadata" },
  { key: "layers:write", description: "Upload and manage custom layers" },
  { key: "export:read", description: "Export query results" },
  { key: "templates:read", description: "List and view templates" },
  { key: "templates:execute", description: "Execute analysis templates" },
  { key: "observatory:read", description: "Access observatory datasets" },
];

export function ApiKeyManager() {
  const { data: session } = useSession();
  const queryClient = useQueryClient();
  const [showCreateDialog, setShowCreateDialog] = useState(false);
  const [showDeleteDialog, setShowDeleteDialog] = useState(false);
  const [selectedKey, setSelectedKey] = useState<APIKey | null>(null);
  const [newKeyResult, setNewKeyResult] = useState<APIKeyCreated | null>(null);
  const [copiedKey, setCopiedKey] = useState(false);
  const [expandedUsage, setExpandedUsage] = useState<string | null>(null);

  // Form state for creating new key
  const [newKeyName, setNewKeyName] = useState("");
  const [newKeyScopes, setNewKeyScopes] = useState<string[]>([
    "query:read",
    "layers:read",
    "export:read",
  ]);
  const [newKeyExpiry, setNewKeyExpiry] = useState<number | undefined>(
    undefined
  );

  // Fetch API keys
  const {
    data: keysData,
    isLoading,
    error,
  } = useQuery({
    queryKey: ["apiKeys"],
    queryFn: () => getApiKeys(session?.accessToken),
    enabled: !!session?.accessToken,
  });

  // Fetch usage for expanded key
  const { data: usageData, isLoading: usageLoading } = useQuery({
    queryKey: ["apiKeyUsage", expandedUsage],
    queryFn: () =>
      getApiKeyUsage(expandedUsage!, 30, session?.accessToken),
    enabled: !!expandedUsage && !!session?.accessToken,
  });

  // Create API key mutation
  const createMutation = useMutation({
    mutationFn: (request: CreateAPIKeyRequest) =>
      createApiKey(request, session?.accessToken),
    onSuccess: (data) => {
      setNewKeyResult(data);
      queryClient.invalidateQueries({ queryKey: ["apiKeys"] });
    },
  });

  // Update API key mutation
  const updateMutation = useMutation({
    mutationFn: ({
      keyId,
      isActive,
    }: {
      keyId: string;
      isActive: boolean;
    }) => updateApiKey(keyId, { is_active: isActive }, session?.accessToken),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["apiKeys"] });
    },
  });

  // Delete API key mutation
  const deleteMutation = useMutation({
    mutationFn: (keyId: string) => deleteApiKey(keyId, session?.accessToken),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["apiKeys"] });
      setShowDeleteDialog(false);
      setSelectedKey(null);
    },
  });

  const handleCreateKey = () => {
    if (!newKeyName.trim()) return;

    createMutation.mutate({
      name: newKeyName.trim(),
      scopes: newKeyScopes,
      expires_in_days: newKeyExpiry,
    });
  };

  const handleCopyKey = async (key: string) => {
    await navigator.clipboard.writeText(key);
    setCopiedKey(true);
    setTimeout(() => setCopiedKey(false), 2000);
  };

  const handleCloseCreateDialog = () => {
    setShowCreateDialog(false);
    setNewKeyResult(null);
    setNewKeyName("");
    setNewKeyScopes(["query:read", "layers:read", "export:read"]);
    setNewKeyExpiry(undefined);
    createMutation.reset();
  };

  const toggleScope = (scope: string) => {
    setNewKeyScopes((prev) =>
      prev.includes(scope)
        ? prev.filter((s) => s !== scope)
        : [...prev, scope]
    );
  };

  const formatDate = (dateStr: string | undefined) => {
    if (!dateStr) return "Never";
    return new Date(dateStr).toLocaleDateString("en-US", {
      year: "numeric",
      month: "short",
      day: "numeric",
    });
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-12">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-red-50 border border-red-200 rounded-lg p-4 text-red-700">
        Failed to load API keys. Please try again.
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-semibold text-gray-900">API Keys</h2>
          <p className="text-sm text-gray-500 mt-1">
            Manage your API keys for programmatic access to GeoNL
          </p>
        </div>
        <Button onClick={() => setShowCreateDialog(true)}>
          <Plus className="h-4 w-4 mr-2" />
          Create API Key
        </Button>
      </div>

      {/* API Keys List */}
      {keysData?.keys && keysData.keys.length > 0 ? (
        <div className="space-y-4">
          {keysData.keys.map((key) => (
            <div
              key={key.id}
              className={`border rounded-lg p-4 ${
                key.is_active
                  ? "bg-white border-gray-200"
                  : "bg-gray-50 border-gray-200"
              }`}
            >
              <div className="flex items-start justify-between">
                <div className="flex items-start space-x-3">
                  <div
                    className={`p-2 rounded-lg ${
                      key.is_active ? "bg-blue-100" : "bg-gray-200"
                    }`}
                  >
                    <Key
                      className={`h-5 w-5 ${
                        key.is_active ? "text-blue-600" : "text-gray-500"
                      }`}
                    />
                  </div>
                  <div>
                    <div className="flex items-center space-x-2">
                      <h3 className="font-medium text-gray-900">{key.name}</h3>
                      {!key.is_active && (
                        <span className="text-xs bg-gray-200 text-gray-600 px-2 py-0.5 rounded">
                          Disabled
                        </span>
                      )}
                    </div>
                    <p className="text-sm text-gray-500 font-mono mt-1">
                      {key.key_prefix}...
                    </p>
                    <div className="flex flex-wrap gap-1 mt-2">
                      {key.scopes.map((scope) => (
                        <span
                          key={scope}
                          className="text-xs bg-gray-100 text-gray-600 px-2 py-0.5 rounded"
                        >
                          {scope}
                        </span>
                      ))}
                    </div>
                  </div>
                </div>
                <div className="flex items-center space-x-2">
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() =>
                      setExpandedUsage(expandedUsage === key.id ? null : key.id)
                    }
                  >
                    <BarChart3 className="h-4 w-4" />
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() =>
                      updateMutation.mutate({
                        keyId: key.id,
                        isActive: !key.is_active,
                      })
                    }
                  >
                    {key.is_active ? (
                      <EyeOff className="h-4 w-4" />
                    ) : (
                      <Eye className="h-4 w-4" />
                    )}
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => {
                      setSelectedKey(key);
                      setShowDeleteDialog(true);
                    }}
                    className="text-red-600 hover:text-red-700 hover:bg-red-50"
                  >
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </div>
              </div>

              {/* Key metadata */}
              <div className="mt-3 pt-3 border-t border-gray-100 flex items-center space-x-6 text-xs text-gray-500">
                <div className="flex items-center space-x-1">
                  <Clock className="h-3 w-3" />
                  <span>Created {formatDate(key.created_at)}</span>
                </div>
                {key.last_used_at && (
                  <div className="flex items-center space-x-1">
                    <Activity className="h-3 w-3" />
                    <span>Last used {formatDate(key.last_used_at)}</span>
                  </div>
                )}
                {key.expires_at && (
                  <div className="flex items-center space-x-1">
                    <AlertTriangle className="h-3 w-3" />
                    <span>Expires {formatDate(key.expires_at)}</span>
                  </div>
                )}
                <div>
                  <span>Rate limit: {key.rate_limit_per_minute}/min</span>
                </div>
              </div>

              {/* Usage stats (expandable) */}
              {expandedUsage === key.id && (
                <div className="mt-4 pt-4 border-t border-gray-200">
                  {usageLoading ? (
                    <div className="flex items-center justify-center py-4">
                      <div className="animate-spin rounded-full h-5 w-5 border-b-2 border-blue-600" />
                    </div>
                  ) : usageData ? (
                    <UsageStats usage={usageData} />
                  ) : (
                    <p className="text-sm text-gray-500">
                      No usage data available
                    </p>
                  )}
                </div>
              )}
            </div>
          ))}
        </div>
      ) : (
        <div className="text-center py-12 bg-gray-50 rounded-lg border border-dashed border-gray-300">
          <Key className="h-12 w-12 text-gray-400 mx-auto mb-4" />
          <h3 className="text-lg font-medium text-gray-900 mb-2">
            No API Keys Yet
          </h3>
          <p className="text-gray-500 mb-4">
            Create your first API key to start using the GeoNL API
          </p>
          <Button onClick={() => setShowCreateDialog(true)}>
            <Plus className="h-4 w-4 mr-2" />
            Create API Key
          </Button>
        </div>
      )}

      {/* Create API Key Dialog */}
      <Dialog open={showCreateDialog} onOpenChange={handleCloseCreateDialog}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>
              {newKeyResult ? "API Key Created" : "Create API Key"}
            </DialogTitle>
            <DialogDescription>
              {newKeyResult
                ? "Your new API key has been created. Copy it now - you won't be able to see it again."
                : "Create a new API key for programmatic access to the GeoNL API."}
            </DialogDescription>
          </DialogHeader>

          {newKeyResult ? (
            <div className="space-y-4">
              <div className="bg-amber-50 border border-amber-200 rounded-lg p-3 flex items-start space-x-2">
                <AlertTriangle className="h-5 w-5 text-amber-600 flex-shrink-0 mt-0.5" />
                <p className="text-sm text-amber-700">{newKeyResult.warning}</p>
              </div>
              <div className="relative">
                <Input
                  value={newKeyResult.key}
                  readOnly
                  className="pr-10 font-mono text-sm"
                />
                <Button
                  variant="ghost"
                  size="sm"
                  className="absolute right-1 top-1"
                  onClick={() => handleCopyKey(newKeyResult.key)}
                >
                  {copiedKey ? (
                    <Check className="h-4 w-4 text-green-600" />
                  ) : (
                    <Copy className="h-4 w-4" />
                  )}
                </Button>
              </div>
              <DialogFooter>
                <Button onClick={handleCloseCreateDialog}>Done</Button>
              </DialogFooter>
            </div>
          ) : (
            <div className="space-y-4">
              <div>
                <Label htmlFor="key-name">Key Name</Label>
                <Input
                  id="key-name"
                  placeholder="My Application"
                  value={newKeyName}
                  onChange={(e) => setNewKeyName(e.target.value)}
                />
              </div>

              <div>
                <Label>Permissions</Label>
                <div className="mt-2 space-y-2 max-h-48 overflow-y-auto">
                  {AVAILABLE_SCOPES.map((scope) => (
                    <div
                      key={scope.key}
                      className="flex items-start space-x-2"
                    >
                      <Checkbox
                        id={scope.key}
                        checked={newKeyScopes.includes(scope.key)}
                        onCheckedChange={() => toggleScope(scope.key)}
                      />
                      <div className="grid gap-1.5 leading-none">
                        <label
                          htmlFor={scope.key}
                          className="text-sm font-medium leading-none peer-disabled:cursor-not-allowed peer-disabled:opacity-70"
                        >
                          {scope.key}
                        </label>
                        <p className="text-xs text-gray-500">
                          {scope.description}
                        </p>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              <div>
                <Label htmlFor="expiry">Expiration (optional)</Label>
                <select
                  id="expiry"
                  className="w-full mt-1 border rounded-md p-2 text-sm"
                  value={newKeyExpiry ?? ""}
                  onChange={(e) =>
                    setNewKeyExpiry(
                      e.target.value ? parseInt(e.target.value) : undefined
                    )
                  }
                >
                  <option value="">Never expires</option>
                  <option value="7">7 days</option>
                  <option value="30">30 days</option>
                  <option value="90">90 days</option>
                  <option value="365">1 year</option>
                </select>
              </div>

              <DialogFooter>
                <Button
                  variant="outline"
                  onClick={handleCloseCreateDialog}
                >
                  Cancel
                </Button>
                <Button
                  onClick={handleCreateKey}
                  disabled={
                    !newKeyName.trim() ||
                    newKeyScopes.length === 0 ||
                    createMutation.isPending
                  }
                >
                  {createMutation.isPending ? "Creating..." : "Create Key"}
                </Button>
              </DialogFooter>
            </div>
          )}
        </DialogContent>
      </Dialog>

      {/* Delete Confirmation Dialog */}
      <AlertDialog open={showDeleteDialog} onOpenChange={setShowDeleteDialog}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Delete API Key</AlertDialogTitle>
            <AlertDialogDescription>
              Are you sure you want to delete the API key &quot;{selectedKey?.name}
              &quot;? This action cannot be undone and any applications using this
              key will stop working.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <AlertDialogAction
              onClick={() => selectedKey && deleteMutation.mutate(selectedKey.id)}
              className="bg-red-600 hover:bg-red-700"
            >
              {deleteMutation.isPending ? "Deleting..." : "Delete"}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}

function UsageStats({ usage }: { usage: APIKeyUsageResponse }) {
  const { summary } = usage;
  const maxRequests = Math.max(
    ...summary.requests_by_day.map((d) => d.count),
    1
  );

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-3 gap-4">
        <div className="bg-blue-50 rounded-lg p-3">
          <p className="text-2xl font-semibold text-blue-700">
            {summary.total_requests.toLocaleString()}
          </p>
          <p className="text-xs text-blue-600">Total Requests</p>
        </div>
        <div className="bg-red-50 rounded-lg p-3">
          <p className="text-2xl font-semibold text-red-700">
            {summary.total_errors.toLocaleString()}
          </p>
          <p className="text-xs text-red-600">Errors</p>
        </div>
        <div className="bg-green-50 rounded-lg p-3">
          <p className="text-2xl font-semibold text-green-700">
            {summary.total_tokens.toLocaleString()}
          </p>
          <p className="text-xs text-green-600">Tokens Used</p>
        </div>
      </div>

      {/* Simple bar chart for daily requests */}
      {summary.requests_by_day.length > 0 && (
        <div>
          <p className="text-sm font-medium text-gray-700 mb-2">
            Requests (Last 30 Days)
          </p>
          <div className="flex items-end space-x-1 h-16">
            {summary.requests_by_day.slice(-14).map((day) => (
              <div
                key={day.date}
                className="flex-1 bg-blue-500 rounded-t"
                style={{
                  height: `${(day.count / maxRequests) * 100}%`,
                  minHeight: day.count > 0 ? "4px" : "0",
                }}
                title={`${day.date}: ${day.count} requests`}
              />
            ))}
          </div>
        </div>
      )}

      {/* Requests by endpoint */}
      {Object.keys(summary.requests_by_endpoint).length > 0 && (
        <div>
          <p className="text-sm font-medium text-gray-700 mb-2">By Endpoint</p>
          <div className="space-y-1">
            {Object.entries(summary.requests_by_endpoint)
              .sort(([, a], [, b]) => b - a)
              .slice(0, 5)
              .map(([endpoint, count]) => (
                <div
                  key={endpoint}
                  className="flex items-center justify-between text-sm"
                >
                  <span className="text-gray-600 font-mono text-xs truncate max-w-[200px]">
                    {endpoint}
                  </span>
                  <span className="text-gray-900 font-medium">{count}</span>
                </div>
              ))}
          </div>
        </div>
      )}
    </div>
  );
}

export default ApiKeyManager;
