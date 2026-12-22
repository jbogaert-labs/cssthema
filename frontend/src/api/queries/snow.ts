import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, send, shouldRetry } from "../client";
import type { components } from "../schema";

export type SnowSettings = components["schemas"]["SnowSettings"];
export type SnowTheme = components["schemas"]["SnowTheme"];

export const snowKeys = { settings: ["settings", "snow"] as const };

/** Beheer › Sneeuw (403 voor wie geen Admin is, 404 als de plugin uit staat). */
export function useSnowSettings(enabled = true) {
  return useQuery({
    queryKey: snowKeys.settings,
    queryFn: async ({ signal }) => (await send(api.GET("/api/v1/settings/snow", { signal }))).data,
    retry: shouldRetry,
    enabled,
    refetchOnWindowFocus: false,
  });
}

export function useSaveSnowSettings() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (themes: SnowTheme[]) =>
      (await send(api.PUT("/api/v1/settings/snow", { body: { themes } }))).data,
    onSuccess: (data) => client.setQueryData(snowKeys.settings, data),
  });
}
