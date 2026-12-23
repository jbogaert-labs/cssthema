import { act, render } from "@testing-library/react";
import { Suspense, useEffect, useRef } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { DiffView } from "../components/DiffView";

const order: string[] = [];
const model = {
  original: { dispose: () => order.push("original") },
  modified: { dispose: () => order.push("modified") },
};
let container: HTMLElement | null = null;

vi.mock("../monaco/load", () => {
  const ready = Object.assign(Promise.resolve({}), { status: "fulfilled", value: {} });
  return { monacoModule: () => ready };
});
vi.mock("@monaco-editor/react", () => ({
  DiffEditor: ({ onMount }: { onMount: (editor: unknown) => void }) => {
    const ref = useRef<HTMLDivElement>(null);
    useEffect(() => {
      container = ref.current;
      onMount({ getModel: () => model, getContainerDomNode: () => container });
      return () => void order.push("editor");
      // eslint-disable-next-line react-hooks/exhaustive-deps
    }, []);
    return (
      <section>
        <div ref={ref} />
      </section>
    );
  },
}));

describe("DiffView", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  it("cleans up its texts after the editor, and lets go of the page around it", async () => {
    const view = render(
      <Suspense>
        <DiffView original="a{}" modified="b{}" ariaLabel="Difference" />
      </Suspense>,
    );
    await act(async () => {});
    expect(container?.parentElement?.tagName).toBe("SECTION");
    view.unmount();
    vi.runAllTimers();
    expect(order).toEqual(["editor", "original", "modified"]);
    expect(container?.parentElement).toBeNull();
  });
});
