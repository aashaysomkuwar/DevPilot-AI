import { useEffect, useRef, useState } from "react";
import Markdown from "react-markdown";
import {
  ArrowUp,
  Square,
  CornerDownLeft,
  History,
  Plus,
  Sparkles,
  Box,
  ChevronRight,
  GitBranch,
  Bug,
  Workflow,
  FileCode2,
  X,
} from "lucide-react";
import {
  type Detail,
  type Profile,
  type Message,
  request,
  locationOf,
} from "@/lib/api";
import { useUI, openFile } from "@/lib/store";
import { Crystal } from "./Art";
import { Button } from "./ui/button";
export function Chat({
  repo,
  profile,
  refresh,
}: {
  repo: Detail;
  profile: Profile;
  refresh: () => void;
}) {
  const [text, setText] = useState(""),
    [pending, setPending] = useState<Message | null>(null),
    [history, setHistory] = useState(false),
    [start, setStart] = useState(0);
  const [error, setError] = useState("");
  const ctrl = useRef<AbortController | null>(null);
  const area = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const { set } = useUI();
  const messages = repo.history.slice(start).concat(pending ? [pending] : []);
  const last = messages.at(-1);
  useEffect(() => {
    if (area.current) area.current.scrollTop = area.current.scrollHeight;
  }, [last?.answer, history, start]);
  useEffect(() => () => ctrl.current?.abort(), []);
  async function send(question: string) {
    if (pending || !question.trim()) return;
    const msg = {
      id: "new",
      question,
      answer: "",
      sources: [],
      head: repo.head,
    };
    setError("");
    setText("");
    setHistory(false);
    setPending(msg);
    try {
      ctrl.current = new AbortController();
      const response = await request(
        "/repos/" + repo.id + "/chat",
        { question },
        "POST",
        ctrl.current.signal,
      );
      const reader = response
        .body!.pipeThrough(new TextDecoderStream())
        .getReader();
      let rest = "";
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        const lines = (rest + value).split("\n");
        rest = lines.pop() || "";
        for (const line of lines) {
          if (!line) continue;
          const data = JSON.parse(line);
          if (data.error) throw Error(data.error);
          if (data.sources) msg.sources = data.sources;
          if (data.delta) msg.answer += data.delta;
          setPending({ ...msg });
        }
      }
      await refresh();
    } catch (e) {
      if ((e as Error).name !== "AbortError") {
        setError((e as Error).message);
        setText(question);
      }
    } finally {
      setPending(null);
    }
  }
  const suggestions = repo.is_demo
    ? [
        "Explain the checkout flow",
        "Find potential bugs",
        "Map the dependencies",
      ]
    : [
        "Explain this repository’s architecture",
        "Find potential bugs",
        "Map the dependencies",
      ];
  return (
    <aside className="chat">
      <header className="bar">
        <Sparkles className="violet" />
        <strong>Assistant</strong>
        <div className="flex-1" />
        <Button
          size="icon"
          variant="ghost"
          title="History"
          onClick={() => setHistory(!history)}
        >
          <History />
        </Button>
        <Button
          disabled={!!pending}
          size="icon"
          variant="ghost"
          title="Clear chat view"
          onClick={() => {
            setHistory(false);
            setStart(repo.history.length);
            setError("");
            input.current?.focus();
          }}
        >
          <Plus />
        </Button>
        <Button
          variant="ghost"
          size="icon"
          title="Close assistant"
          onClick={() => set({ chat: false })}
        >
          <X />
        </Button>
      </header>
      <div className="messages scroll" ref={area}>
        {history ? (
          <>
            <h3>Recent conversations</h3>
            {repo.history.length === 0 && <p>No questions yet.</p>}
            {repo.history.map((m, i) => (
              <button
                className="suggestion"
                key={m.id}
                onClick={() => {
                  setStart(i);
                  setHistory(false);
                }}
              >
                {m.question}
                <ChevronRight />
              </button>
            ))}
          </>
        ) : messages.length === 0 ? (
          <div className="welcome">
            <Crystal />
            <h2>Ask DevPilot</h2>
            <p>
              Explore your code, trace dependencies,
              <br />
              or get help fixing an issue.
            </p>
            <div className="prompts">
              {[Workflow, Bug, GitBranch].map((Icon, i) => (
                <button
                  className="suggestion"
                  key={i}
                  onClick={() => send(suggestions[i])}
                >
                  <Icon />
                  {suggestions[i]}
                  <ChevronRight />
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((m, i) => (
            <div className="exchange" key={m.id + i}>
              <div className="question">{m.question}</div>
              <h4>
                <Sparkles className="violet" />
                DevPilot
              </h4>
              <div className="answer">
                {m.answer ? (
                  <Markdown
                    skipHtml
                    components={{
                      img: () => null,
                      a: ({ children }) => <span>{children}</span>,
                    }}
                  >
                    {m.answer}
                  </Markdown>
                ) : (
                  <span className="animate-pulse muted">
                    Searching the index…
                  </span>
                )}
              </div>
              {m.head !== repo.head ? (
                <small>Earlier snapshot · {m.head.slice(0, 7)}</small>
              ) : (
                <div className="citations">
                  {m.sources.map((source, n) => (
                    <button
                      key={n}
                      onClick={() =>
                        openFile(source.path, source.start, source.end)
                      }
                    >
                      <FileCode2 />[{n + 1}] {locationOf(source)}
                    </button>
                  ))}
                </div>
              )}
            </div>
          ))
        )}
      </div>
      <div className="composer">
        {error && (
          <p role="alert" className="error">
            {error}
          </p>
        )}
        <div className="box">
          <textarea
            aria-label="Ask DevPilot"
            ref={input}
            maxLength={2000}
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                send(text);
              }
            }}
            placeholder="Ask about your repository…"
          />
          <div className="row">
            <Box />
            <small>
              {profile.model === "offline"
                ? "Offline retrieval"
                : profile.model}
            </small>
            <div className="flex-1" />
            {pending ? (
              <Button
                variant="outline"
                size="icon"
                title="Stop"
                onClick={() => ctrl.current?.abort()}
              >
                <Square />
              </Button>
            ) : (
              <Button
                size="icon"
                title="Send"
                disabled={text.trim().length < 2}
                onClick={() => send(text)}
              >
                <ArrowUp />
              </Button>
            )}
          </div>
        </div>
        <small className="hint">
          <CornerDownLeft /> Send <span>·</span> Shift + Enter for new line
        </small>
      </div>
    </aside>
  );
}
