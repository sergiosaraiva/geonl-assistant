"use client";

/**
 * React hooks for Collaborative Workspaces feature.
 * Uses TanStack Query for data fetching and caching.
 */
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useSession } from "next-auth/react";
import {
  listWorkspaces,
  getWorkspace,
  createWorkspace,
  updateWorkspace,
  deleteWorkspace,
  listMembers,
  inviteMember,
  updateMemberRole,
  removeMember,
  createShareLink,
  listUserShares,
  revokeShareLink,
  getSharedContent,
  createComment,
  listComments,
  deleteComment,
  publishMap,
  getPublishedMap,
  updatePublishedMap,
  unpublishMap,
  listPublicMaps,
  listUserMaps,
} from "@/lib/collaborationApi";
import type {
  CreateWorkspaceRequest,
  UpdateWorkspaceRequest,
  InviteMemberRequest,
  UpdateMemberRoleRequest,
  CreateShareLinkRequest,
  CreateCommentRequest,
  PublishMapRequest,
  UpdatePublishedMapRequest,
  ContentType,
  WorkspaceListResponse,
  WorkspaceResponse,
  MemberListResponse,
  ShareListResponse,
  CommentListResponse,
  PublishedMapListResponse,
  PublishedMapDetail,
} from "@/types/collaboration";

// =============================================================================
// Workspace Hooks
// =============================================================================

export function useWorkspaces(params: { limit?: number; offset?: number } = {}) {
  const { data: session } = useSession();
  const token = session?.accessToken;

  return useQuery<WorkspaceListResponse>({
    queryKey: ["workspaces", params],
    queryFn: () => listWorkspaces(params, token),
    enabled: !!token,
    staleTime: 1 * 60 * 1000, // 1 minute
  });
}

export function useWorkspace(workspaceId: string | undefined) {
  const { data: session } = useSession();
  const token = session?.accessToken;

  return useQuery<WorkspaceResponse>({
    queryKey: ["workspace", workspaceId],
    queryFn: () => getWorkspace(workspaceId!, token),
    enabled: !!workspaceId && !!token,
    staleTime: 1 * 60 * 1000,
  });
}

export function useCreateWorkspace() {
  const { data: session } = useSession();
  const token = session?.accessToken;
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: CreateWorkspaceRequest) => createWorkspace(data, token),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["workspaces"] });
    },
  });
}

export function useUpdateWorkspace() {
  const { data: session } = useSession();
  const token = session?.accessToken;
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({
      workspaceId,
      data,
    }: {
      workspaceId: string;
      data: UpdateWorkspaceRequest;
    }) => updateWorkspace(workspaceId, data, token),
    onSuccess: (_, variables) => {
      queryClient.invalidateQueries({ queryKey: ["workspace", variables.workspaceId] });
      queryClient.invalidateQueries({ queryKey: ["workspaces"] });
    },
  });
}

export function useDeleteWorkspace() {
  const { data: session } = useSession();
  const token = session?.accessToken;
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (workspaceId: string) => deleteWorkspace(workspaceId, token),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["workspaces"] });
    },
  });
}

// =============================================================================
// Member Hooks
// =============================================================================

export function useWorkspaceMembers(workspaceId: string | undefined) {
  const { data: session } = useSession();
  const token = session?.accessToken;

  return useQuery<MemberListResponse>({
    queryKey: ["workspace", workspaceId, "members"],
    queryFn: () => listMembers(workspaceId!, token),
    enabled: !!workspaceId && !!token,
    staleTime: 1 * 60 * 1000,
  });
}

export function useInviteMember() {
  const { data: session } = useSession();
  const token = session?.accessToken;
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({
      workspaceId,
      data,
    }: {
      workspaceId: string;
      data: InviteMemberRequest;
    }) => inviteMember(workspaceId, data, token),
    onSuccess: (_, variables) => {
      queryClient.invalidateQueries({ queryKey: ["workspace", variables.workspaceId, "members"] });
      queryClient.invalidateQueries({ queryKey: ["workspace", variables.workspaceId] });
    },
  });
}

export function useUpdateMemberRole() {
  const { data: session } = useSession();
  const token = session?.accessToken;
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({
      workspaceId,
      userId,
      data,
    }: {
      workspaceId: string;
      userId: string;
      data: UpdateMemberRoleRequest;
    }) => updateMemberRole(workspaceId, userId, data, token),
    onSuccess: (_, variables) => {
      queryClient.invalidateQueries({ queryKey: ["workspace", variables.workspaceId, "members"] });
    },
  });
}

export function useRemoveMember() {
  const { data: session } = useSession();
  const token = session?.accessToken;
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({
      workspaceId,
      userId,
    }: {
      workspaceId: string;
      userId: string;
    }) => removeMember(workspaceId, userId, token),
    onSuccess: (_, variables) => {
      queryClient.invalidateQueries({ queryKey: ["workspace", variables.workspaceId, "members"] });
      queryClient.invalidateQueries({ queryKey: ["workspace", variables.workspaceId] });
    },
  });
}

// =============================================================================
// Sharing Hooks
// =============================================================================

export function useUserShares(
  params: { content_type?: ContentType; limit?: number; offset?: number } = {}
) {
  const { data: session } = useSession();
  const token = session?.accessToken;

  return useQuery<ShareListResponse>({
    queryKey: ["shares", "user", params],
    queryFn: () => listUserShares(params, token),
    enabled: !!token,
    staleTime: 1 * 60 * 1000,
  });
}

export function useCreateShareLink() {
  const { data: session } = useSession();
  const token = session?.accessToken;
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: CreateShareLinkRequest) => createShareLink(data, token),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["shares"] });
    },
  });
}

export function useRevokeShareLink() {
  const { data: session } = useSession();
  const token = session?.accessToken;
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (shareToken: string) => revokeShareLink(shareToken, token),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["shares"] });
    },
  });
}

export function useSharedContent(shareToken: string | undefined, password?: string) {
  return useQuery({
    queryKey: ["shared", shareToken, password],
    queryFn: () => getSharedContent(shareToken!, password),
    enabled: !!shareToken,
    retry: false,
  });
}

// =============================================================================
// Comment Hooks
// =============================================================================

export function useComments(
  workspaceId: string | undefined,
  params: {
    content_type?: ContentType;
    content_id?: string;
    parent_id?: string;
    limit?: number;
    offset?: number;
  } = {}
) {
  const { data: session } = useSession();
  const token = session?.accessToken;

  return useQuery<CommentListResponse>({
    queryKey: ["workspace", workspaceId, "comments", params],
    queryFn: () => listComments(workspaceId!, params, token),
    enabled: !!workspaceId && !!token,
    staleTime: 30 * 1000, // 30 seconds for comments
  });
}

export function useCreateComment() {
  const { data: session } = useSession();
  const token = session?.accessToken;
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({
      workspaceId,
      data,
    }: {
      workspaceId: string;
      data: CreateCommentRequest;
    }) => createComment(workspaceId, data, token),
    onSuccess: (_, variables) => {
      queryClient.invalidateQueries({
        queryKey: ["workspace", variables.workspaceId, "comments"],
      });
    },
  });
}

export function useDeleteComment() {
  const { data: session } = useSession();
  const token = session?.accessToken;
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (commentId: string) => deleteComment(commentId, token),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["workspace"] });
    },
  });
}

// =============================================================================
// Publishing Hooks
// =============================================================================

export function usePublicMaps(params: { search?: string; limit?: number; offset?: number } = {}) {
  return useQuery<PublishedMapListResponse>({
    queryKey: ["maps", "public", params],
    queryFn: () => listPublicMaps(params),
    staleTime: 5 * 60 * 1000, // 5 minutes
  });
}

export function useUserMaps(params: { limit?: number; offset?: number } = {}) {
  const { data: session } = useSession();
  const token = session?.accessToken;

  return useQuery<PublishedMapListResponse>({
    queryKey: ["maps", "user", params],
    queryFn: () => listUserMaps(params, token),
    enabled: !!token,
    staleTime: 1 * 60 * 1000,
  });
}

export function usePublishedMap(slug: string | undefined) {
  return useQuery<PublishedMapDetail>({
    queryKey: ["map", slug],
    queryFn: () => getPublishedMap(slug!),
    enabled: !!slug,
    staleTime: 5 * 60 * 1000,
  });
}

export function usePublishMap() {
  const { data: session } = useSession();
  const token = session?.accessToken;
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: PublishMapRequest) => publishMap(data, token),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["maps"] });
    },
  });
}

export function useUpdatePublishedMap() {
  const { data: session } = useSession();
  const token = session?.accessToken;
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({
      slug,
      data,
    }: {
      slug: string;
      data: UpdatePublishedMapRequest;
    }) => updatePublishedMap(slug, data, token),
    onSuccess: (_, variables) => {
      queryClient.invalidateQueries({ queryKey: ["map", variables.slug] });
      queryClient.invalidateQueries({ queryKey: ["maps"] });
    },
  });
}

export function useUnpublishMap() {
  const { data: session } = useSession();
  const token = session?.accessToken;
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (slug: string) => unpublishMap(slug, token),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["maps"] });
    },
  });
}
