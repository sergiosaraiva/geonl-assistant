"use client";

/**
 * Workspace detail component with member management and collaboration features.
 */
import { useState } from "react";
import {
  useWorkspace,
  useWorkspaceMembers,
  useInviteMember,
  useUpdateMemberRole,
  useRemoveMember,
  useDeleteWorkspace,
} from "@/hooks/useCollaboration";
import { useCollaborationWebSocket } from "@/hooks/useCollaborationWebSocket";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import type { WorkspaceRole } from "@/types/collaboration";

interface WorkspaceDetailProps {
  workspaceId: string;
  onBack: () => void;
}

const ROLE_LABELS: Record<WorkspaceRole, string> = {
  owner: "Owner",
  admin: "Admin",
  editor: "Editor",
  viewer: "Viewer",
};

const ROLE_COLORS: Record<WorkspaceRole, string> = {
  owner: "bg-purple-100 text-purple-800",
  admin: "bg-blue-100 text-blue-800",
  editor: "bg-green-100 text-green-800",
  viewer: "bg-gray-100 text-gray-800",
};

export function WorkspaceDetail({ workspaceId, onBack }: WorkspaceDetailProps) {
  const [isInviteOpen, setIsInviteOpen] = useState(false);
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState<WorkspaceRole>("viewer");
  const [inviteError, setInviteError] = useState<string | null>(null);

  const { data: workspaceData, isLoading: isLoadingWorkspace } = useWorkspace(workspaceId);
  const { data: membersData, isLoading: isLoadingMembers } = useWorkspaceMembers(workspaceId);

  const inviteMutation = useInviteMember();
  const updateRoleMutation = useUpdateMemberRole();
  const removeMutation = useRemoveMember();
  const deleteMutation = useDeleteWorkspace();

  // Real-time collaboration
  const { state: collaborationState } = useCollaborationWebSocket({
    workspaceId,
  });

  const workspace = workspaceData?.workspace;
  const currentUserRole = workspace?.current_user_role;
  const canManageMembers = currentUserRole === "owner" || currentUserRole === "admin";
  const isOwner = currentUserRole === "owner";

  const handleInvite = async () => {
    if (!inviteEmail.trim()) return;

    setInviteError(null);
    try {
      await inviteMutation.mutateAsync({
        workspaceId,
        data: { email: inviteEmail.trim(), role: inviteRole },
      });
      setIsInviteOpen(false);
      setInviteEmail("");
      setInviteRole("viewer");
    } catch (e) {
      setInviteError(e instanceof Error ? e.message : "Failed to invite member");
    }
  };

  const handleRoleChange = async (userId: string, newRole: WorkspaceRole) => {
    try {
      await updateRoleMutation.mutateAsync({
        workspaceId,
        userId,
        data: { role: newRole },
      });
    } catch (e) {
      console.error("Failed to update role:", e);
    }
  };

  const handleRemoveMember = async (userId: string) => {
    try {
      await removeMutation.mutateAsync({ workspaceId, userId });
    } catch (e) {
      console.error("Failed to remove member:", e);
    }
  };

  const handleDeleteWorkspace = async () => {
    try {
      await deleteMutation.mutateAsync(workspaceId);
      onBack();
    } catch (e) {
      console.error("Failed to delete workspace:", e);
    }
  };

  if (isLoadingWorkspace) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-8 w-48" />
        <Skeleton className="h-32 w-full" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  if (!workspace) {
    return (
      <div className="text-center py-8">
        <p className="text-red-500">Workspace not found</p>
        <Button onClick={onBack} variant="outline" className="mt-4">
          Back to Workspaces
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <Button variant="ghost" onClick={onBack} className="mb-2">
            &larr; Back
          </Button>
          <h2 className="text-2xl font-semibold">{workspace.name}</h2>
          {workspace.description && (
            <p className="text-muted-foreground mt-1">{workspace.description}</p>
          )}
        </div>
        <div className="flex items-center gap-2">
          <Badge className={ROLE_COLORS[currentUserRole || "viewer"]}>
            {ROLE_LABELS[currentUserRole || "viewer"]}
          </Badge>
          {isOwner && (
            <AlertDialog>
              <AlertDialogTrigger asChild>
                <Button variant="destructive" size="sm">
                  Delete
                </Button>
              </AlertDialogTrigger>
              <AlertDialogContent>
                <AlertDialogHeader>
                  <AlertDialogTitle>Delete Workspace?</AlertDialogTitle>
                  <AlertDialogDescription>
                    This will permanently delete the workspace and all its content.
                    This action cannot be undone.
                  </AlertDialogDescription>
                </AlertDialogHeader>
                <AlertDialogFooter>
                  <AlertDialogCancel>Cancel</AlertDialogCancel>
                  <AlertDialogAction
                    onClick={handleDeleteWorkspace}
                    className="bg-destructive text-destructive-foreground"
                  >
                    Delete
                  </AlertDialogAction>
                </AlertDialogFooter>
              </AlertDialogContent>
            </AlertDialog>
          )}
        </div>
      </div>

      {/* Online Users */}
      {collaborationState.active_users.length > 0 && (
        <Card>
          <CardHeader className="py-3">
            <CardTitle className="text-sm font-medium flex items-center gap-2">
              <span className="h-2 w-2 bg-green-500 rounded-full animate-pulse" />
              Online Now ({collaborationState.active_users.length})
            </CardTitle>
          </CardHeader>
          <CardContent className="pt-0">
            <div className="flex flex-wrap gap-2">
              {collaborationState.active_users.map((user) => (
                <Badge
                  key={user.user_id}
                  variant="outline"
                  style={{ borderColor: user.color }}
                >
                  <span
                    className="h-2 w-2 rounded-full mr-1"
                    style={{ backgroundColor: user.color }}
                  />
                  {user.username}
                </Badge>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {/* Members Section */}
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <div>
              <CardTitle>Members</CardTitle>
              <CardDescription>
                {membersData?.total || 0} member{(membersData?.total || 0) !== 1 ? "s" : ""}
              </CardDescription>
            </div>
            {canManageMembers && (
              <Dialog open={isInviteOpen} onOpenChange={setIsInviteOpen}>
                <DialogTrigger asChild>
                  <Button size="sm">Invite Member</Button>
                </DialogTrigger>
                <DialogContent>
                  <DialogHeader>
                    <DialogTitle>Invite Member</DialogTitle>
                    <DialogDescription>
                      Invite a user to this workspace by email.
                    </DialogDescription>
                  </DialogHeader>
                  <div className="space-y-4 py-4">
                    <div className="space-y-2">
                      <Label htmlFor="email">Email</Label>
                      <Input
                        id="email"
                        type="email"
                        value={inviteEmail}
                        onChange={(e) => setInviteEmail(e.target.value)}
                        placeholder="user@example.com"
                      />
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor="role">Role</Label>
                      <Select
                        value={inviteRole}
                        onValueChange={(v) => setInviteRole(v as WorkspaceRole)}
                      >
                        <SelectTrigger>
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="viewer">Viewer - Can view content</SelectItem>
                          <SelectItem value="editor">Editor - Can edit content</SelectItem>
                          <SelectItem value="admin">Admin - Can manage members</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                    {inviteError && (
                      <p className="text-sm text-red-500">{inviteError}</p>
                    )}
                  </div>
                  <DialogFooter>
                    <Button variant="outline" onClick={() => setIsInviteOpen(false)}>
                      Cancel
                    </Button>
                    <Button
                      onClick={handleInvite}
                      disabled={!inviteEmail.trim() || inviteMutation.isPending}
                    >
                      {inviteMutation.isPending ? "Inviting..." : "Invite"}
                    </Button>
                  </DialogFooter>
                </DialogContent>
              </Dialog>
            )}
          </div>
        </CardHeader>
        <CardContent>
          {isLoadingMembers ? (
            <div className="space-y-2">
              {[1, 2, 3].map((i) => (
                <Skeleton key={i} className="h-12 w-full" />
              ))}
            </div>
          ) : (
            <div className="space-y-2">
              {membersData?.members.map((member) => (
                <div
                  key={member.id}
                  className="flex items-center justify-between p-3 rounded-lg border"
                >
                  <div className="flex items-center gap-3">
                    <div
                      className="h-8 w-8 rounded-full flex items-center justify-center text-white text-sm font-medium"
                      style={{
                        backgroundColor:
                          collaborationState.active_users.find(
                            (u) => u.user_id === member.user_id
                          )?.color || "#9CA3AF",
                      }}
                    >
                      {member.username.charAt(0).toUpperCase()}
                    </div>
                    <div>
                      <p className="font-medium">{member.username}</p>
                      <p className="text-sm text-muted-foreground">{member.email}</p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    {canManageMembers && member.role !== "owner" ? (
                      <>
                        <Select
                          value={member.role}
                          onValueChange={(v) =>
                            handleRoleChange(member.user_id, v as WorkspaceRole)
                          }
                          disabled={updateRoleMutation.isPending}
                        >
                          <SelectTrigger className="w-28">
                            <SelectValue />
                          </SelectTrigger>
                          <SelectContent>
                            <SelectItem value="viewer">Viewer</SelectItem>
                            <SelectItem value="editor">Editor</SelectItem>
                            <SelectItem value="admin">Admin</SelectItem>
                          </SelectContent>
                        </Select>
                        <AlertDialog>
                          <AlertDialogTrigger asChild>
                            <Button
                              variant="ghost"
                              size="sm"
                              className="text-red-500 hover:text-red-700"
                            >
                              Remove
                            </Button>
                          </AlertDialogTrigger>
                          <AlertDialogContent>
                            <AlertDialogHeader>
                              <AlertDialogTitle>Remove Member?</AlertDialogTitle>
                              <AlertDialogDescription>
                                Are you sure you want to remove {member.username} from
                                this workspace?
                              </AlertDialogDescription>
                            </AlertDialogHeader>
                            <AlertDialogFooter>
                              <AlertDialogCancel>Cancel</AlertDialogCancel>
                              <AlertDialogAction
                                onClick={() => handleRemoveMember(member.user_id)}
                              >
                                Remove
                              </AlertDialogAction>
                            </AlertDialogFooter>
                          </AlertDialogContent>
                        </AlertDialog>
                      </>
                    ) : (
                      <Badge className={ROLE_COLORS[member.role]}>
                        {ROLE_LABELS[member.role]}
                      </Badge>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
