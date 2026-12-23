import { onlineManager, QueryClientProvider, useMutation, useQuery } from "@tanstack/react-query";
import { act, renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "@/api/client";
import { createQueryClient } from "./query-client";

function wrapper({ children }: { children: ReactNode }) {
  return <QueryClientProvider client={createQueryClient()}>{children}</QueryClientProvider>;
}

describe("query client", () => {
  afterEach(() => onlineManager.setOnline(true));

  it("offline: an action fails at once and is not carried out later", async () => {
    onlineManager.setOnline(false);
    const remove = vi.fn().mockRejectedValue(new Error("offline"));
    const { result } = renderHook(() => useMutation({ mutationFn: remove }), { wrapper });
    act(() => result.current.mutate());
    await waitFor(() => expect(result.current.isError).toBe(true));
    act(() => onlineManager.setOnline(true));
    expect(remove).toHaveBeenCalledTimes(1);
  });

  it("offline: a page shows an error instead of loading forever", async () => {
    onlineManager.setOnline(false);
    const { result } = renderHook(
      () => useQuery({ queryKey: ["x"], queryFn: () => Promise.reject(new Error("offline")) }),
      { wrapper },
    );
    await waitFor(() => expect(result.current.isError).toBe(true));
  });

  it("does not ask again after a refusal", async () => {
    const load = vi
      .fn()
      .mockRejectedValue(new ApiError({ status: 404, code: "not_found", title: "Weg" }));
    const { result } = renderHook(() => useQuery({ queryKey: ["y"], queryFn: load }), { wrapper });
    await waitFor(() => expect(result.current.isError).toBe(true));
    expect(load).toHaveBeenCalledTimes(1);
  });
});
