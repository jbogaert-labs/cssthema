/**
 * Eigen Monaco-thema's (donker, en licht voor het lichte dashboard) in de stijl van de cssthema-UI (aiverslag): donkergrijs vlak, witte
 * selectors, lichtblauwe properties (`--ui-code`), groene strings/kleuren, oranje getallen en
 * de statuskleuren voor fouten en waarschuwingen. Puur data, zodat het zonder Monaco te testen is.
 */

export const MONACO_THEME_NAME = "cssthema-terminal";
export const MONACO_LIGHT_THEME_NAME = "cssthema-light";

/** Minimale vorm van `monaco.editor.IStandaloneThemeData` (zonder Monaco te importeren). */
export interface MonacoThemeData {
  base: "vs" | "vs-dark" | "hc-black" | "hc-light";
  inherit: boolean;
  rules: { token: string; foreground?: string; background?: string; fontStyle?: string }[];
  colors: Record<string, string>;
}

interface EditorColors {
  bg: string;
  widget: string;
  input: string;
  text: string;
  heading: string;
  muted: string;
  bracket: string;
  dim: string;
  line: string;
  ok: string;
  err: string;
  mid: string;
  code: string;
  term: string;
  /** Kleur van doorschijnende lijnen en vlakken: wit op donker, zwart op licht. */
  ink: string;
  shadow: string;
  /** Doorschijnendheid (hex) achter gewijzigde tekst in de diff; op wit lichter, voor het contrast. */
  diffAlpha: string;
}

const dark: EditorColors = {
  input: "#000000",
  bracket: "#bbbbbb",
  line: "#555555",
  ink: "#ffffff",
  shadow: "#00000099",
  diffAlpha: "2e",
  bg: "#101010",
  widget: "#181818",
  text: "#dddddd",
  heading: "#ffffff",
  muted: "#999999",
  dim: "#777777",
  ok: "#8fd6a4",
  err: "#e58b8b",
  mid: "#e6b56b",
  code: "#d6e6ff",
  term: "#9cffb0",
};

/** Zelfde rollen op wit; elke tekstkleur haalt minstens 4,5:1. */
const light: EditorColors = {
  bg: "#ffffff",
  widget: "#f6f6f6",
  input: "#ffffff",
  text: "#24292f",
  heading: "#000000",
  muted: "#5c5c5c",
  bracket: "#4a4a4a",
  dim: "#6a6a6a",
  line: "#767676",
  ok: "#1a7034",
  err: "#b3261e",
  mid: "#8a5200",
  code: "#0b5394",
  term: "#6f3fb8",
  ink: "#000000",
  shadow: "#00000029",
  diffAlpha: "17",
};

/** Kleur zonder `#` (Monaco-tokenregels willen hex zonder hekje). */
function bare(color: string): string {
  return color.replace(/^#/, "");
}

function buildTheme(base: "vs" | "vs-dark", ui: EditorColors): MonacoThemeData {
  return {
    base,
    inherit: true,
    rules: [
      { token: "", foreground: bare(ui.text) },
      { token: "comment", foreground: bare(ui.dim), fontStyle: "italic" },
      { token: "tag", foreground: bare(ui.heading), fontStyle: "bold" },
      { token: "attribute.name", foreground: bare(ui.code) },
      { token: "attribute.value", foreground: bare(ui.text) },
      { token: "attribute.value.number", foreground: bare(ui.mid) },
      { token: "attribute.value.unit", foreground: bare(ui.mid) },
      { token: "attribute.value.hex", foreground: bare(ui.ok) },
      { token: "string", foreground: bare(ui.ok) },
      { token: "keyword", foreground: bare(ui.term) },
      { token: "delimiter", foreground: bare(ui.muted) },
      { token: "delimiter.bracket", foreground: bare(ui.bracket) },
      { token: "delimiter.parenthesis", foreground: bare(ui.bracket) },
    ],
    colors: {
      focusBorder: `${ui.ink}80`,
      foreground: ui.text,
      "editor.background": ui.bg,
      "editor.foreground": ui.text,
      "editorGutter.background": ui.bg,
      "editorLineNumber.foreground": ui.line,
      "editorLineNumber.activeForeground": ui.bracket,
      "editorCursor.foreground": ui.heading,
      "editor.selectionBackground": `${ui.ink}2e`,
      "editor.inactiveSelectionBackground": `${ui.ink}18`,
      "editor.selectionHighlightBackground": `${ui.ink}14`,
      "editor.lineHighlightBackground": `${ui.ink}08`,
      "editor.lineHighlightBorder": "#00000000",
      "editor.wordHighlightBackground": `${ui.ink}14`,
      "editor.wordHighlightStrongBackground": `${ui.ink}1f`,
      "editor.findMatchBackground": `${ui.mid}55`,
      "editor.findMatchHighlightBackground": `${ui.mid}26`,
      "editorIndentGuide.background1": `${ui.ink}10`,
      "editorIndentGuide.activeBackground1": `${ui.ink}30`,
      "editorWhitespace.foreground": `${ui.ink}1a`,
      "editorBracketMatch.background": `${ui.ink}14`,
      "editorBracketMatch.border": `${ui.ink}55`,
      "editorLink.activeForeground": ui.code,
      "editorError.foreground": ui.err,
      "editorWarning.foreground": ui.mid,
      "editorInfo.foreground": ui.code,
      "editorOverviewRuler.border": "#00000000",
      "editorOverviewRuler.errorForeground": ui.err,
      "editorOverviewRuler.warningForeground": ui.mid,
      "editorWidget.background": ui.widget,
      "editorWidget.foreground": ui.text,
      "editorWidget.border": `${ui.ink}24`,
      "editorSuggestWidget.background": ui.widget,
      "editorSuggestWidget.border": `${ui.ink}24`,
      "editorSuggestWidget.foreground": ui.text,
      "editorSuggestWidget.selectedBackground": `${ui.ink}1f`,
      "editorSuggestWidget.highlightForeground": ui.heading,
      "editorHoverWidget.background": ui.widget,
      "editorHoverWidget.border": `${ui.ink}24`,
      "editorMarkerNavigation.background": ui.widget,
      "editorMarkerNavigationError.background": ui.err,
      "editorMarkerNavigationWarning.background": ui.mid,
      "editorStickyScroll.background": ui.bg,
      "editorStickyScrollHover.background": `${ui.ink}10`,
      "input.background": ui.input,
      "input.border": `${ui.ink}24`,
      "input.foreground": ui.text,
      "inputOption.activeBorder": `${ui.ink}80`,
      "list.hoverBackground": `${ui.ink}10`,
      "list.activeSelectionBackground": `${ui.ink}1f`,
      "list.activeSelectionForeground": ui.heading,
      "list.focusBackground": `${ui.ink}1f`,
      "list.highlightForeground": ui.heading,
      "minimap.background": ui.bg,
      "scrollbar.shadow": "#00000000",
      "scrollbarSlider.background": `${ui.ink}1a`,
      "scrollbarSlider.hoverBackground": `${ui.ink}2e`,
      "scrollbarSlider.activeBackground": `${ui.ink}40`,
      "widget.shadow": ui.shadow,
      "diffEditor.insertedTextBackground": `${ui.ok}${ui.diffAlpha}`,
      "diffEditor.removedTextBackground": `${ui.err}${ui.diffAlpha}`,
      "diffEditor.insertedLineBackground": `${ui.ok}14`,
      "diffEditor.removedLineBackground": `${ui.err}14`,
      "diffEditor.diagonalFill": `${ui.ink}10`,
      "diffEditorGutter.insertedLineBackground": `${ui.ok}1f`,
      "diffEditorGutter.removedLineBackground": `${ui.err}1f`,
    },
  };
}

export const monacoTheme = buildTheme("vs-dark", dark);
export const monacoLightTheme = buildTheme("vs", light);

/** Lettertype en maat zoals de rest van de UI (alles monospace). */
export const MONACO_FONT_FAMILY =
  'ui-monospace, "Cascadia Code", "SF Mono", Consolas, "Liberation Mono", monospace';
export const MONACO_FONT_SIZE = 13.5;
export const MONACO_LINE_HEIGHT = 21;
