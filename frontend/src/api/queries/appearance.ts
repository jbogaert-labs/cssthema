import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, multipart, send, shouldRetry } from "../client";
import type { components } from "../schema";
import { securityKeys } from "./security";

export type AppearanceView = components["schemas"]["AppearanceView"];
export type AppearanceKind = "logo" | "achtergrond";
type UploadBody = components["schemas"]["Body_appearance_image_put"];

export const appearanceKeys = { settings: ["settings", "appearance"] as const };

/** Beheer › Uiterlijk van LookForge (403 voor wie geen Admin is, 404 als de plugin uit staat). */
export function useAppearanceSettings(enabled = true) {
  return useQuery({
    queryKey: appearanceKeys.settings,
    queryFn: async ({ signal }) =>
      (await send(api.GET("/api/v1/settings/appearance", { signal }))).data,
    retry: shouldRetry,
    enabled,
    refetchOnWindowFocus: false,
  });
}

/** Na elke wijziging: de instellingen bijwerken en /meta opnieuw, zodat het meteen toegepast wordt. */
function useAfterChange() {
  const client = useQueryClient();
  return (data: AppearanceView) => {
    client.setQueryData(appearanceKeys.settings, data);
    void client.invalidateQueries({ queryKey: securityKeys.meta });
  };
}

export function useSaveAppearance() {
  const done = useAfterChange();
  return useMutation({
    mutationFn: async (body: { accent: string | null; background_on: boolean }) =>
      (await send(api.PUT("/api/v1/settings/appearance", { body }))).data,
    onSuccess: done,
  });
}

export function useUploadAppearanceImage() {
  const done = useAfterChange();
  return useMutation({
    mutationFn: async ({ kind, file }: { kind: AppearanceKind; file: File }) =>
      (
        await send(
          api.PUT("/api/v1/settings/appearance/{kind}", {
            params: { path: { kind } },
            ...multipart<UploadBody>({ file: { blob: file, filename: file.name } }),
          }),
        )
      ).data,
    onSuccess: done,
  });
}

export function useDeleteAppearanceImage() {
  const done = useAfterChange();
  return useMutation({
    mutationFn: async (kind: AppearanceKind) =>
      (await send(api.DELETE("/api/v1/settings/appearance/{kind}", { params: { path: { kind } } })))
        .data,
    onSuccess: done,
  });
}
