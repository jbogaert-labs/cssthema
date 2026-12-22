import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, send } from "@/api/client";
import type { components } from "@/api/schema";

export type UserRow = components["schemas"]["UserOut"];
export type UserUpdate = components["schemas"]["UserUpdate"];
export type LoginEvent = components["schemas"]["LoginEvent"];

const USERS_KEY = ["users"] as const;

export function useUsers() {
  return useQuery({
    queryKey: [...USERS_KEY, "list"],
    queryFn: async ({ signal }) => (await send(api.GET("/api/v1/users", { signal }))).data,
  });
}

export function useLoginEvents() {
  return useQuery({
    queryKey: [...USERS_KEY, "logins"],
    queryFn: async ({ signal }) =>
      (await send(api.GET("/api/v1/users/logins", { params: { query: { limit: 100 } }, signal })))
        .data,
  });
}

export function useUpdateUser() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, body }: { id: string; body: UserUpdate }) =>
      (
        await send(
          api.PATCH("/api/v1/users/{user_id}", { params: { path: { user_id: id } }, body }),
        )
      ).data,
    onSettled: () => void client.invalidateQueries({ queryKey: USERS_KEY }),
  });
}

/** Authentik ontkoppelen voor een ander lokaal account (R16-5, Admin). */
export function useSsoUnlinkUser() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) =>
      (
        await send(
          api.POST("/api/v1/users/{user_id}/sso-unlink", { params: { path: { user_id: id } } }),
        )
      ).data,
    onSettled: () => void client.invalidateQueries({ queryKey: USERS_KEY }),
  });
}

export type NewAccount = components["schemas"]["NewAccount"];
export type OneTimePassword = components["schemas"]["OneTimePassword"];

/** Nieuw lokaal account met een eenmalig wachtwoord (Admin, alleen vanuit het dashboard). */
export function useCreateUser() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (body: NewAccount) => (await send(api.POST("/api/v1/users", { body }))).data,
    onSettled: () => void client.invalidateQueries({ queryKey: USERS_KEY }),
  });
}

/** Eenmalig wachtwoord voor een ander lokaal account; MFA blijft (Admin). */
export function useNewPassword() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) =>
      (
        await send(
          api.POST("/api/v1/users/{user_id}/password", { params: { path: { user_id: id } } }),
        )
      ).data,
    onSettled: () => void client.invalidateQueries({ queryKey: USERS_KEY }),
  });
}

/** MFA wissen voor een ander lokaal account; het wachtwoord blijft (Admin). */
export function useResetMfa() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) =>
      (
        await send(
          api.POST("/api/v1/users/{user_id}/mfa-reset", { params: { path: { user_id: id } } }),
        )
      ).data,
    onSettled: () => void client.invalidateQueries({ queryKey: USERS_KEY }),
  });
}
