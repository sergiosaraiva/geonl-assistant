"use client";

/**
 * Publish Dialog component for publishing maps to the public gallery.
 */
import { useState } from "react";
import { usePublishMap } from "@/hooks/useCollaboration";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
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
import type { PublishMapResponse } from "@/types/collaboration";

interface PublishDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  workspaceId?: string;
  onPublished?: (response: PublishMapResponse) => void;
}

const CATEGORIES = [
  { value: "environment", label: "Environment" },
  { value: "urban", label: "Urban Planning" },
  { value: "demographics", label: "Demographics" },
  { value: "transportation", label: "Transportation" },
  { value: "health", label: "Health" },
  { value: "education", label: "Education" },
  { value: "economic", label: "Economic" },
  { value: "other", label: "Other" },
];

export function PublishDialog({
  open,
  onOpenChange,
  workspaceId,
  onPublished,
}: PublishDialogProps) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState("other");
  const [isListed, setIsListed] = useState(true);
  const [allowComments, setAllowComments] = useState(true);
  const [tags, setTags] = useState("");
  const [publishResult, setPublishResult] = useState<PublishMapResponse | null>(null);
  const [copied, setCopied] = useState(false);

  const publishMutation = usePublishMap();

  const handlePublish = async () => {
    if (!title.trim()) return;

    try {
      const response = await publishMutation.mutateAsync({
        title: title.trim(),
        description: description.trim() || undefined,
        workspace_id: workspaceId,
        map_state: {
          // Current map state would be passed here
          center: [0, 0],
          zoom: 2,
          layers: [],
        },
        is_listed: isListed,
        allow_comments: allowComments,
        tags: tags.split(",").map((t) => t.trim()).filter(Boolean),
        category: category || undefined,
      });

      setPublishResult(response);
      onPublished?.(response);
    } catch (e) {
      console.error("Failed to publish map:", e);
    }
  };

  const handleCopyLink = async () => {
    if (publishResult?.full_url) {
      await navigator.clipboard.writeText(publishResult.full_url);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  const handleClose = () => {
    setPublishResult(null);
    setTitle("");
    setDescription("");
    setCategory("other");
    setIsListed(true);
    setAllowComments(true);
    setTags("");
    setCopied(false);
    onOpenChange(false);
  };

  return (
    <Dialog open={open} onOpenChange={handleClose}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Publish Map</DialogTitle>
          <DialogDescription>
            Share your map with the community. Published maps can be discovered
            and viewed by others.
          </DialogDescription>
        </DialogHeader>

        {publishResult ? (
          // Show publish result
          <div className="space-y-4 py-4">
            <div className="rounded-lg border bg-green-50 p-4">
              <p className="text-sm font-medium text-green-800">
                Map published successfully!
              </p>
            </div>

            <div className="space-y-2">
              <Label>Public URL</Label>
              <div className="flex items-center space-x-2">
                <Input readOnly value={publishResult.full_url} className="flex-1" />
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={handleCopyLink}
                >
                  {copied ? "Copied!" : "Copy"}
                </Button>
              </div>
            </div>

            <div className="text-sm text-muted-foreground space-y-1">
              {publishResult.published_map.is_listed ? (
                <p>Your map is listed in the public gallery.</p>
              ) : (
                <p>Your map is unlisted - only people with the link can view it.</p>
              )}
              {publishResult.published_map.allow_comments && (
                <p>Comments are enabled on this map.</p>
              )}
            </div>

            <DialogFooter>
              <Button onClick={handleClose}>Done</Button>
            </DialogFooter>
          </div>
        ) : (
          // Show publish form
          <div className="space-y-4 py-4">
            <div className="space-y-2">
              <Label htmlFor="title">Title *</Label>
              <Input
                id="title"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="My Analysis Map"
                maxLength={255}
              />
            </div>

            <div className="space-y-2">
              <Label htmlFor="description">Description</Label>
              <Textarea
                id="description"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Describe what this map shows..."
                maxLength={2000}
                rows={3}
              />
            </div>

            <div className="space-y-2">
              <Label htmlFor="category">Category</Label>
              <Select value={category} onValueChange={setCategory}>
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {CATEGORIES.map((cat) => (
                    <SelectItem key={cat.value} value={cat.value}>
                      {cat.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-2">
              <Label htmlFor="tags">Tags</Label>
              <Input
                id="tags"
                value={tags}
                onChange={(e) => setTags(e.target.value)}
                placeholder="parks, urban, analysis (comma separated)"
              />
              <p className="text-xs text-muted-foreground">
                Separate tags with commas
              </p>
            </div>

            <div className="flex items-center justify-between">
              <div className="space-y-0.5">
                <Label>List in Gallery</Label>
                <p className="text-sm text-muted-foreground">
                  Show in the public map gallery
                </p>
              </div>
              <Switch checked={isListed} onCheckedChange={setIsListed} />
            </div>

            <div className="flex items-center justify-between">
              <div className="space-y-0.5">
                <Label>Allow Comments</Label>
                <p className="text-sm text-muted-foreground">
                  Let others comment on your map
                </p>
              </div>
              <Switch checked={allowComments} onCheckedChange={setAllowComments} />
            </div>

            <DialogFooter>
              <Button variant="outline" onClick={handleClose}>
                Cancel
              </Button>
              <Button
                onClick={handlePublish}
                disabled={!title.trim() || publishMutation.isPending}
              >
                {publishMutation.isPending ? "Publishing..." : "Publish"}
              </Button>
            </DialogFooter>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}
