import { cleanup, render } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { UserNameCell } from "./UserNameCell";

afterEach(cleanup);

describe("UserNameCell", () => {
  it("separates the name and the 'you' label with a space in the text", () => {
    const { container } = render(
      <UserNameCell name="jonas" email="jonas@example.com" isMe meLabel="you" />,
    );
    expect(container.textContent).toBe("jonas youjonas@example.com");
    expect(container.textContent).not.toContain("jonasyou");
  });

  it("shows no label for other accounts", () => {
    const { container } = render(
      <UserNameCell name="editor" email={null} isMe={false} meLabel="you" />,
    );
    expect(container.textContent).toBe("editor");
  });
});
