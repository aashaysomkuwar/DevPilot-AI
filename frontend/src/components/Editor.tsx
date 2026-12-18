import { useRef, useEffect, useLayoutEffect } from "react";
import { Editor, loader } from "@monaco-editor/react";
import * as monaco from "monaco-editor/esm/vs/editor/editor.api.js";
import "monaco-editor/esm/vs/editor/browser/widget/diffEditor/diffEditor.contribution.js";
import "monaco-editor/esm/vs/editor/contrib/find/browser/findController.js";
import "monaco-editor/esm/vs/editor/contrib/bracketMatching/browser/bracketMatching.js";
import "monaco-editor/esm/vs/basic-languages/python/python.contribution.js";
import "monaco-editor/esm/vs/basic-languages/javascript/javascript.contribution.js";
import "monaco-editor/esm/vs/basic-languages/typescript/typescript.contribution.js";
import "monaco-editor/esm/vs/basic-languages/markdown/markdown.contribution.js";
import "monaco-editor/esm/vs/basic-languages/java/java.contribution.js";
import "monaco-editor/esm/vs/basic-languages/go/go.contribution.js";
import "monaco-editor/esm/vs/basic-languages/cpp/cpp.contribution.js";
import "monaco-editor/esm/vs/basic-languages/sql/sql.contribution.js";
import "monaco-editor/esm/vs/basic-languages/html/html.contribution.js";
import "monaco-editor/esm/vs/basic-languages/ruby/ruby.contribution.js";
import "monaco-editor/esm/vs/basic-languages/rust/rust.contribution.js";
import "monaco-editor/esm/vs/basic-languages/css/css.contribution.js";
import "monaco-editor/esm/vs/basic-languages/yaml/yaml.contribution.js";
import "monaco-editor/esm/vs/basic-languages/shell/shell.contribution.js";
import "monaco-editor/esm/vs/basic-languages/kotlin/kotlin.contribution.js";
import "monaco-editor/esm/vs/basic-languages/swift/swift.contribution.js";
import "monaco-editor/esm/vs/basic-languages/php/php.contribution.js";
import "monaco-editor/esm/vs/basic-languages/csharp/csharp.contribution.js";
import Worker from "monaco-editor/esm/vs/editor/editor.worker?worker";
import { useUI } from "@/lib/store";
Object.assign(self, { MonacoEnvironment: { getWorker: () => new Worker() } });
loader.config({ monaco: monaco as typeof import("monaco-editor") });
type Props = {
  value: string;
  language: string;
  before?: string;
  line?: number;
  end?: number;
};
export default function CodeEditor({
  value,
  language,
  before,
  line = 1,
  end = line,
}: Props) {
  const dark = useUI((s) => s.dark);
  const editor = useRef<monaco.editor.IStandaloneCodeEditor | null>(null);
  const theme = dark ? "vs-dark" : "light";
  const options = {
    minimap: { enabled: false },
    automaticLayout: true,
    readOnly: true,
    scrollBeyondLastLine: false,
    fontSize: 13,
    lineHeight: 22,
    fontFamily: "JetBrains Mono Variable, monospace",
    padding: { top: 15 },
    renderLineHighlight: "none" as const,
    links: false,
    domReadOnly: true,
    bracketPairColorization: { enabled: true },
  };
  const focus = () => {
    const e = editor.current;
    if (!e) return;
    e.revealLineInCenter(line);
    e.createDecorationsCollection([
      {
        range: new monaco.Range(line, 1, end, 1),
        options: { isWholeLine: true, className: "citedLine" },
      },
    ]);
  };
  useEffect(focus, [line, end]);
  const host = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    if (before === undefined || !host.current) return;
    const widget = monaco.editor.createDiffEditor(host.current, {
      ...options,
      theme,
      renderSideBySide: window.innerWidth >= 730,
      wordWrap: "on",
      diffWordWrap: "on",
      lineNumbersMinChars: 2,
      renderOverviewRuler: false,
      useInlineViewWhenSpaceIsLimited: false,
      originalEditable: false,
    });
    const original = monaco.editor.createModel(before, language);
    const modified = monaco.editor.createModel(value, language);
    widget.setModel({ original, modified });
    return () => {
      widget.setModel(null);
      widget.dispose();
      original.dispose();
      modified.dispose();
    };
  }, [before, value, language, theme]);
  if (before !== undefined) return <div ref={host} className="h-full w-full" />;
  return (
    <Editor
      value={value}
      theme={theme}
      language={language}
      options={options}
      onMount={(e) => {
        editor.current = e;
        focus();
      }}
    />
  );
}
