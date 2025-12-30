"use client";

/**
 * Share Dialog component for creating and managing share links.
 */
import { useState } from "react";
import { useCreateShareLink } from "@/hooks/useCollaboration";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import type { ContentType, ShareVisibility, CreateShareLinkResponse } from "@/types/collaboration";

interface ShareDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  contentType: ContentType;
  contentId: string;
  workspaceId?: string;
  onShareCreated?: (response: CreateShareLinkResponse) => void;
}

export function ShareDialog({
  open,
  onOpenChange,
  contentType,
  contentId,
  workspaceId,
  onShareCreated,
}: ShareDialogProps) {
  const [visibility, setVisibility] = useState<ShareVisibility>("link");
  const [hasPassword, setHasPassword] = useState(false);
  const [password, setPassword] = useState("");
  const [hasExpiration, setHasExpiration] = useState(false);
  const [expirationDays, setExpirationDays] = useState("7");
  const [shareResult, setShareResult] = useState<CreateShareLinkResponse | null>(null);
  const [copied, setCopied] = useState(false);

  const createMutation = useCreateShareLink();

  const handleCreate = async () => {
    try {
      const response = await createMutation.mutateAsync({
        content_type: contentType,
        content_id: contentId,
        workspace_id: workspaceId,
        visibility,
        password: hasPassword ? password : undefined,
        expires_in_days: hasExpiration ? parseInt(expirationDays) : undefined,
      });

      setShareResult(response);
      onShareCreated?.(response);
    } catch (e) {
      console.error("Failed to create share link:", e);
    }
  };

  const handleCopyLink = async () => {
    if (shareResult?.full_url) {
      await navigator.clipboard.writeText(shareResult.full_url);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  const handleClose = () => {
    setShareResult(null);
    setVisibility("link");
    setHasPassword(false);
    setPassword("");
    setHasExpiration(false);
    setExpirationDays("7");
    setCopied(false);
    onOpenChange(false);
  };

  const contentTypeLabel = {
    query: "Query Result",
    workflow: "Workflow",
    layer: "Layer",
    map: "Map",
  }[contentType];

  return (
    <Dialog open={open} onOpenChange={handleClose}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Share {contentTypeLabel}</DialogTitle>
          <DialogDescription>
            Create a shareable link for this {contentTypeLabel.toLowerCase()}.
          </DialogDescription>
        </DialogHeader>

        {shareResult ? (
          // Show share result
          <div className="space-y-4 py-4">
            <div className="flex items-center space-x-2">
              <Input
                readOnly
                value={shareResult.full_url}
                className="flex-1"
              />
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={handleCopyLink}
              >
                {copied ? "Copied!" : "Copy"}
              </Button>
            </div>

            {shareResult.share_link.has_password && (
              <p className="text-sm text-muted-foreground">
                This link is password protected. Recipients will need the password
                to access the content.
              </p>
            )}

            {shareResult.share_link.expires_at && (
              <p className="text-sm text-muted-foreground">
                This link expires on{" "}
                {new Date(shareResult.share_link.expires_at).toLocaleDateString()}.
              </p>
            )}

            <DialogFooter>
              <Button onClick={handleClose}>Done</Button>
            </DialogFooter>
          </div>
        ) : (
          // Show create form
          <div className="space-y-4 py-4">
            <div className="space-y-2">
              <Label>Visibility</Label>
              <Select
                value={visibility}
                onValueChange={(v) => setVisibility(v as ShareVisibility)}
              >
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="link">
                    Anyone with link - Share with anyone who has the URL
                  </SelectItem>
                  <SelectItem value="public">
                    Public - Discoverable in public listings
                  </SelectItem>
                  <SelectItem value="workspace">
                    Workspace only - Only workspace members
                  </SelectItem>
                  <SelectItem value="private">
                    Private - Only you can access
                  </SelectItem>
                </SelectContent>
              </Select>
            </div>

            <div className="flex items-center justify-between">
              <div className="space-y-0.5">
                <Label>Password Protection</Label>
                <p className="text-sm text-muted-foreground">
                  Require a password to access
                </p>
              </div>
              <Switch checked={hasPassword} onCheckedChange={setHasPassword} />
            </div>

            {hasPassword && (
              <div className="space-y-2">
                <Label htmlFor="password">Password</Label>
                <Input
                  id="password"
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter password"
                  minLength={6}
                />
              </div>
            )}

            <div className="flex items-center justify-between">
              <div className="space-y-0.5">
                <Label>Expiration</Label>
                <p className="text-sm text-muted-foreground">
                  Automatically expire the link
                </p>
              </div>
              <Switch checked={hasExpiration} onCheckedChange={setHasExpiration} />
            </div>

            {hasExpiration && (
              <div className="space-y-2">
                <Label>Expires in</Label>
                <Select value={expirationDays} onValueChange={setExpirationDays}>
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="1">1 day</SelectItem>
                    <SelectItem value="7">7 days</SelectItem>
                    <SelectItem value="30">30 days</SelectItem>
                    <SelectItem value="90">90 days</SelectItem>
                    <SelectItem value="365">1 year</SelectItem>
                  </SelectContent>
                </Select>
              </div>
            )}

            <DialogFooter>
              <Button variant="outline" onClick={handleClose}>
                Cancel
              </Button>
              <Button
                onClick={handleCreate}
                disabled={createMutation.isPending || (hasPassword && password.length < 6)}
              >
                {createMutation.isPending ? "Creating..." : "Create Link"}
              </Button>
            </DialogFooter>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}
