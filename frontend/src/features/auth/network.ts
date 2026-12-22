import { isApiError } from "@/api/client";

/** Alleen een IP-adres (v4 of v6) mag in de getoonde commando's terechtkomen. */
const IP_ADDRESS = /^[0-9A-Fa-f:.]{2,45}$/;

/** Het adres dat nginx zag, uit de fout `proxy_required` (veld `seen_address`). */
export function seenAddress(error: unknown): string | null {
  if (!isApiError(error) || error.code !== "proxy_required") return null;
  const value = (error.problem as { seen_address?: unknown } | null)?.seen_address;
  return typeof value === "string" && IP_ADDRESS.test(value) ? value : null;
}
