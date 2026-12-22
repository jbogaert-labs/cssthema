import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ThemeColorsDialog } from "../components/ThemeColorsDialog";

const CSS =
  ":root { --accent: #ff0000; }\na { color: #ff0000; background: rgba(0, 0, 255, 0.5); }\n";

function setup(onSaveVariant?: (name: string, css: string) => Promise<boolean>) {
  vi.useFakeTimers();
  const onApply = vi.fn<(css: string) => void>();
  const onClose = vi.fn();
  render(
    <ThemeColorsDialog
      base={CSS}
      onClose={onClose}
      onPick={vi.fn()}
      onApply={onApply}
      onSaveVariant={onSaveVariant}
      variantName="Wolk (kleurvariant)"
    />,
  );
  const settle = () => act(() => vi.advanceTimersByTime(200));
  return { onApply, onClose, settle };
}

afterEach(() => vi.useRealTimers());

describe("ThemeColorsDialog (kleurpaneel)", () => {
  it("toont elke kleur met hex, RGB en de variabele, en past live aan", () => {
    const { onApply, settle } = setup();
    expect(screen.getByTestId("color-#ff0000")).toHaveTextContent("--accent");
    expect(screen.getByTestId("color-#ff0000")).toHaveTextContent("2×");
    fireEvent.change(screen.getByLabelText("G van #ff0000 (0 tot 255)"), {
      target: { value: "128" },
    });
    settle();
    expect(onApply).toHaveBeenLastCalledWith(
      ":root { --accent: #ff8000; }\na { color: #ff8000; background: rgba(0, 0, 255, 0.5); }\n",
    );
    // De doorzichtigheid blijft bij een nieuwe kleur.
    fireEvent.change(screen.getByLabelText("Kies een nieuwe kleur voor rgba(0,0,255,0.5)"), {
      target: { value: "#00ff00" },
    });
    settle();
    expect(onApply.mock.lastCall?.[0]).toContain("rgba(0, 255, 0, 0.5)");
    expect(screen.getByTestId("colors-changed")).toHaveTextContent("2 kleuren aangepast");

    fireEvent.click(screen.getByTestId("colors-reset"));
    settle();
    expect(onApply).toHaveBeenLastCalledWith(CSS);
    expect(screen.getByTestId("colors-reset")).toBeDisabled();
  });

  it("weigert een ongeldige waarde en neemt een geldige over met Enter", () => {
    const { onApply, settle } = setup();
    const field = screen.getByLabelText("Waarde van #ff0000 (hex, rgb of hsl)");
    fireEvent.change(field, { target: { value: "geen kleur" } });
    fireEvent.blur(field);
    settle();
    expect(onApply).not.toHaveBeenCalled();
    expect(field).toHaveValue("#ff0000");
    fireEvent.change(field, { target: { value: "#00F" } });
    fireEvent.keyDown(field, { key: "Enter" });
    settle();
    expect(onApply.mock.lastCall?.[0]).toContain("color: #00f;");
  });

  it("bewaart als variant en zet dit thema terug op het origineel", async () => {
    const save = vi.fn(async () => true);
    const { onApply, onClose, settle } = setup(save);
    expect(screen.getByTestId("colors-save-variant")).toBeDisabled();
    fireEvent.change(screen.getByLabelText("R van #ff0000 (0 tot 255)"), {
      target: { value: "0" },
    });
    settle();
    await act(async () => {
      fireEvent.click(screen.getByTestId("colors-save-variant"));
    });
    expect(save).toHaveBeenCalledWith(
      "Wolk (kleurvariant)",
      expect.stringContaining("--accent: #000000;"),
    );
    expect(onApply).toHaveBeenLastCalledWith(CSS);
    expect(onClose).toHaveBeenCalled();
  });
});
