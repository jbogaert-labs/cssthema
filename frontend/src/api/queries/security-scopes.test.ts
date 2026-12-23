import { describe, expect, it } from "vitest";
import { API_KEY_SCOPES, READ_ONLY_SCOPES, scopesForRole } from "./security";

describe("scopesForRole", () => {
  it("follows the backend: a key never gets more than the role of its owner", () => {
    expect(scopesForRole("admin")).toEqual(API_KEY_SCOPES);
    expect(scopesForRole("editor")).not.toContain("audit:read");
    expect(scopesForRole("editor")).toContain("themes:publish");
    expect(scopesForRole("viewer")).toEqual(READ_ONLY_SCOPES);
  });
});
