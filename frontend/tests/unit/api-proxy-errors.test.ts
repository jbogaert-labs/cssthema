import { afterEach, describe, expect, it } from "vitest";
import { setLocale } from "@/lib/i18n";
import { apiErrorFrom } from "@/api/client";

describe("errors from the proxy (no Problem body)", () => {
  afterEach(() => setLocale("nl"));

  it("gives a 413 of nginx a title in the user's language", () => {
    const response = new Response("<html>413 Request Entity Too Large</html>", {
      status: 413,
      statusText: "Request Entity Too Large",
      headers: { "Content-Type": "text/html" },
    });
    setLocale("nl");
    expect(apiErrorFrom(response, null).title).toBe("Het bestand is te groot.");
    setLocale("en");
    expect(apiErrorFrom(response, null).title).toBe("The file is too large.");
  });

  it("names the status of any other proxy error", () => {
    setLocale("en");
    const response = new Response("", { status: 429, statusText: "Too Many Requests" });
    expect(apiErrorFrom(response, null).title).toBe("The server refused the request (HTTP 429).");
  });
});
