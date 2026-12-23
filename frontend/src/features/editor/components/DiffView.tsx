import { DiffEditor, type DiffOnMount } from "@monaco-editor/react";
import { use, useEffect, useRef } from "react";
import { Loading } from "@/components/ui";
import { monacoModule } from "../monaco/load";
import { MONACO_FONT_FAMILY, MONACO_FONT_SIZE, MONACO_LINE_HEIGHT } from "../monaco/theme";
import { useMonacoThemeName } from "../monaco/use-theme-name";

type DiffEditorInstance = Parameters<DiffOnMount>[0];

export interface DiffViewProps {
  original: string;
  modified: string;
  /** Naast elkaar (standaard) of inline. */
  sideBySide?: boolean;
  /** Toegankelijke naam, bv. "Verschil v6 ⟷ v7". */
  ariaLabel: string;
  height?: number | string;
  /** Ongewijzigde stukken inklappen (standaard aan; met een balk om ze te openen). */
  collapseUnchanged?: boolean;
}

/**
 * `@monaco-editor/react` gooit bij het opruimen eerst de modellen weg en dan pas de editor
 * ("TextModel got disposed before DiffEditorWidget model got reset"). Daarom houdt de
 * bibliotheek de modellen (`keepCurrent…Model`) en ruimen wij ze op nadat de editor weg is.
 * (Het event `onDidDispose` van een DiffEditor vuurt nooit; daar kan het dus niet aan hangen.)
 *
 * Monaco houdt het element van een gesloten DiffEditor vast (een luisteraar op zijn menu's). Los
 * van de pagina blijft dan alleen dat ene element over, niet de hele pagina eromheen.
 */
function cleanUp(editor: DiffEditorInstance): void {
  const model = editor.getModel();
  const container = editor.getContainerDomNode();
  setTimeout(() => {
    // Nog op de pagina: alleen opnieuw gekoppeld (StrictMode), niet gesloten.
    if (container.isConnected) return;
    model?.original.dispose();
    model?.modified.dispose();
    container.remove();
  }, 0);
}

/**
 * Monaco-`DiffEditor` (alleen lezen) in het eigen thema, voor versies en conflicten.
 * Laadt Monaco zelf (Suspense-grens erboven).
 */
export function DiffView({
  original,
  modified,
  sideBySide = true,
  ariaLabel,
  height = "100%",
  collapseUnchanged = true,
}: DiffViewProps) {
  use(monacoModule());
  const themeName = useMonacoThemeName();
  const editorRef = useRef<DiffEditorInstance | null>(null);
  useEffect(
    () => () => {
      if (editorRef.current) cleanUp(editorRef.current);
    },
    [],
  );
  return (
    <DiffEditor
      original={original}
      modified={modified}
      language="css"
      theme={themeName}
      height={height}
      loading={<Loading />}
      keepCurrentOriginalModel
      keepCurrentModifiedModel
      onMount={(editor) => {
        editorRef.current = editor;
      }}
      options={{
        readOnly: true,
        originalEditable: false,
        renderSideBySide: sideBySide,
        // Monaco valt standaard al onder 900 px terug op inline; dan toont de versiepagina op
        // een gewoon laptopscherm (diffpaneel ~840 px) inline terwijl "Naast elkaar" aan staat.
        // Pas op echt smalle schermen (< 600 px, twee kolommen van 300 px) inline.
        useInlineViewWhenSpaceIsLimited: true,
        renderSideBySideInlineBreakpoint: 600,
        automaticLayout: true,
        fixedOverflowWidgets: true,
        fontFamily: MONACO_FONT_FAMILY,
        fontSize: MONACO_FONT_SIZE,
        lineHeight: MONACO_LINE_HEIGHT,
        minimap: { enabled: false },
        scrollBeyondLastLine: false,
        renderOverviewRuler: true,
        hideUnchangedRegions: {
          enabled: collapseUnchanged,
          contextLineCount: 3,
          minimumLineCount: 4,
          revealLineCount: 20,
        },
        ariaLabel,
        originalAriaLabel: `${ariaLabel} (A)`,
        modifiedAriaLabel: `${ariaLabel} (B)`,
      }}
    />
  );
}
