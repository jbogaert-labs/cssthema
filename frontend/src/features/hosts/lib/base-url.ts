const LOCAL_HOSTS = new Set(["localhost", "127.0.0.1", "::1", "[::1]", "0.0.0.0"]);

/** True when `PUBLIC_BASE_URL` points at this machine itself (the installer's default). */
export function isLocalBaseUrl(base: string | null | undefined): boolean {
  if (typeof base !== "string" || !base) return false;
  try {
    const host = new URL(base).hostname.toLowerCase();
    return LOCAL_HOSTS.has(host) || host.endsWith(".localhost");
  } catch {
    return false;
  }
}
