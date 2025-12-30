"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useSession } from "next-auth/react";
import {
  getTemplates,
  getFeaturedTemplates,
  getTemplateCategories,
  getTemplateDetail,
  executeTemplate,
  getTemplateExecutions,
  getTemplateExecution,
  duplicateTemplate,
  type TemplateSearchParams,
} from "@/lib/api";
import type {
  TemplateListResponse,
  TemplateDetail,
  TemplateSummary,
  TemplateExecution,
  TemplateExecutionListResponse,
  ExecuteTemplateRequest,
  TemplateCategoryInfo,
} from "@/types";

export function useTemplates(params: TemplateSearchParams = {}) {
  const { data: session } = useSession();
  const token = session?.accessToken;

  return useQuery<TemplateListResponse>({
    queryKey: ["templates", "list", params],
    queryFn: () => getTemplates(params, token),
    staleTime: 5 * 60 * 1000, // 5 minutes
  });
}

export function useFeaturedTemplates(limit: number = 6) {
  const { data: session } = useSession();
  const token = session?.accessToken;

  return useQuery<TemplateSummary[]>({
    queryKey: ["templates", "featured", limit],
    queryFn: () => getFeaturedTemplates(limit, token),
    staleTime: 10 * 60 * 1000, // 10 minutes
  });
}

export function useTemplateCategories() {
  return useQuery<Record<string, TemplateCategoryInfo>>({
    queryKey: ["templates", "categories"],
    queryFn: getTemplateCategories,
    staleTime: 60 * 60 * 1000, // 1 hour
  });
}

export function useTemplateDetail(slug: string) {
  const { data: session } = useSession();
  const token = session?.accessToken;

  return useQuery<TemplateDetail>({
    queryKey: ["templates", "detail", slug],
    queryFn: () => getTemplateDetail(slug, token),
    enabled: !!slug,
    staleTime: 5 * 60 * 1000,
  });
}

export function useExecuteTemplate() {
  const { data: session } = useSession();
  const token = session?.accessToken;
  const queryClient = useQueryClient();

  return useMutation<TemplateExecution, Error, ExecuteTemplateRequest>({
    mutationFn: (request) => executeTemplate(request, token),
    onSuccess: () => {
      // Invalidate executions list
      queryClient.invalidateQueries({ queryKey: ["templates", "executions"] });
      // Invalidate template detail to update use_count
      queryClient.invalidateQueries({ queryKey: ["templates", "detail"] });
      queryClient.invalidateQueries({ queryKey: ["templates", "list"] });
    },
  });
}

export function useTemplateExecutions(
  params: { template_id?: string; status?: string; limit?: number; offset?: number } = {}
) {
  const { data: session } = useSession();
  const token = session?.accessToken;

  return useQuery<TemplateExecutionListResponse>({
    queryKey: ["templates", "executions", params],
    queryFn: () => getTemplateExecutions(params, token),
    enabled: !!token,
    staleTime: 1 * 60 * 1000, // 1 minute
  });
}

export function useTemplateExecution(executionId: string) {
  const { data: session } = useSession();
  const token = session?.accessToken;

  return useQuery<TemplateExecution>({
    queryKey: ["templates", "execution", executionId],
    queryFn: () => getTemplateExecution(executionId, token),
    enabled: !!executionId && !!token,
    staleTime: 30 * 1000, // 30 seconds for active executions
    refetchInterval: (query) => {
      // Poll every 2 seconds if execution is still running
      const data = query.state.data;
      if (data && (data.status === "pending" || data.status === "running")) {
        return 2000;
      }
      return false;
    },
  });
}

export function useDuplicateTemplate() {
  const { data: session } = useSession();
  const token = session?.accessToken;
  const queryClient = useQueryClient();

  return useMutation<
    TemplateDetail,
    Error,
    { templateId: string; newName?: string; newSlug?: string }
  >({
    mutationFn: ({ templateId, newName, newSlug }) =>
      duplicateTemplate(templateId, newName, newSlug, token),
    onSuccess: () => {
      // Invalidate template list to show new duplicate
      queryClient.invalidateQueries({ queryKey: ["templates", "list"] });
    },
  });
}
