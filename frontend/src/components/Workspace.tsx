import { useState, lazy, Suspense } from "react";
import { useQuery, useMutation } from "@tanstack/react-query";
import {
  CircleCheck,
  FileCode2,
  ChevronRight,
  ArrowRight,
  Play,
  GitBranch,
  Braces,
  CircleAlert,
  ShieldCheck,
  GitPullRequest,
  Search,
  FlaskConical,
  ArrowUpRight,
  Workflow,
  LoaderCircle,
  Sparkles,
  Check,
  Code2,
  Terminal,
  BookOpen,
} from "lucide-react";
import {
  type Detail,
  type Job,
  type Issue,
  type Profile,
  type Hit,
  api,
  languageStats,
  pretty,
  active,
  clock,
  locationOf,
} from "@/lib/api";
import { useUI, openFile } from "@/lib/store";
import { Button } from "./ui/button";
import { Terrain } from "./Art";
const Editor = lazy(() => import("./Editor"));
export function Loading({
  message = "Loading workspace…",
}: {
  message?: string;
}) {
  return (
    <div className="loading">
      <LoaderCircle className="animate-spin" />
      {message}
    </div>
  );
}
export function Issues({
  repo,
  compact = false,
}: {
  repo: Detail;
  compact?: boolean;
}) {
  const { set } = useUI();
  return (
    <div className="panel issuePanel">
      <div className="panelHead">
        <h3>
          {compact ? "Open issues" : "All findings"}{" "}
          <span className="count">{repo.issues.length}</span>
        </h3>
        {compact && (
          <button
            className="link"
            onClick={() => set({ view: "Issues", issue: "" })}
          >
            View all <ArrowRight />
          </button>
        )}
      </div>
      {(compact ? repo.issues.slice(0, 3) : repo.issues).map((issue, n) => (
        <button
          key={issue.id + n}
          className="issueRow"
          onClick={() => set({ view: "Issues", issue: issue.id })}
        >
          <span className={"severity " + issue.severity}>
            <i />
            {issue.severity}
          </span>
          <span className="issueName">
            <b>{issue.title}</b>
            <code>
              {issue.path}:{issue.line}
            </code>
          </span>
          <ChevronRight />
        </button>
      ))}
      {!repo.issues.length && (
        <div className="empty">
          <ShieldCheck />
          No findings in the current scan.
        </div>
      )}
    </div>
  );
}
export interface WorkProps {
  repo: Detail;
  profile: Profile;
  start: (issue?: Issue) => void;
  busy: boolean;
  refresh: () => void;
}
export function Overview({ repo: r, start, busy }: WorkProps) {
  const { set } = useUI();
  const stats = languageStats(r.files);
  const lines = r.files.reduce((total, f) => total + f.lines, 0);
  const metrics = [
    { name: "Indexed files", value: r.files.length, icon: FileCode2 },
    {
      name: "Functions",
      value: r.files
        .flatMap((f) => f.symbols)
        .filter((s) => s.kind === "function").length,
      icon: Braces,
    },
    { name: "Open issues", value: r.issues.length, icon: CircleAlert },
    {
      name: "Resolved",
      value: r.jobs.filter((j) => j.status === "applied").length,
      icon: CircleCheck,
    },
  ];
  const test = r.jobs.find((j) => j.action === "test");
  return (
    <div className="overview">
      <div className="hero">
        <Terrain />
        <div className="relative">
          <div className="row">
            <div className="ready">
              <i />
              Indexed
            </div>
            <span className="divider">/</span>
            <span className="branch">
              <GitBranch />
              {r.branch}
            </span>
          </div>
          <h1>{r.name.split("/").pop()}</h1>
          <div className="actions">
            <Button onClick={() => start()} disabled={busy}>
              <Play fill="currentColor" />
              Run tests
            </Button>
            <Button
              variant="outline"
              onClick={() =>
                openFile(
                  r.files.find((f) => f.path.endsWith("checkout.py"))?.path ||
                    r.files[0]?.path,
                )
              }
            >
              <Code2 />
              Browse code
            </Button>
          </div>
        </div>
      </div>
      <div className="panel metrics">
        {metrics.map(({ name, value, icon: Icon }, i) => (
          <div className={"metric metric" + i} key={name}>
            <div className="row">
              <Icon />
              {name}
            </div>
            <strong>{value}</strong>
          </div>
        ))}
      </div>
      {r.skipped > 0 && (
        <p className="notice">
          {r.skipped} files skipped by source filters. See import limits in the
          guide.
        </p>
      )}
      <Issues repo={r} compact />
      <div className="bottomGrid">
        <div className="panel language">
          <h3>Languages</h3>
          <div className="chart">
            {stats.map(({ name, pct }, i) => (
              <i
                key={name}
                className={"swatch s" + (i % 6)}
                style={{ width: pct + "%" }}
              />
            ))}
          </div>
          <div className="langs">
            {stats.map(({ name, pct }, i) => (
              <span key={name}>
                <i className={"swatch s" + (i % 6)} />
                {name} <em>{pct}%</em>
              </span>
            ))}
          </div>
          <small>{lines.toLocaleString()} lines of code and text</small>
        </div>
        <div className="panel activity">
          <h3>Recent activity</h3>
          {r.jobs.slice(0, 2).map((j) => (
            <button
              key={j.id}
              onClick={() => set({ view: "Agent runs", job: j.id })}
            >
              <Workflow />
              <span>
                {j.action === "test" ? "Test run" : "Repair"} ·{" "}
                {pretty(j.status)}
              </span>
              <time>{clock(j.updated)}</time>
            </button>
          ))}
          <div>
            <CircleCheck />
            <span>Index updated</span>
            <time>{clock(r.updated)}</time>
          </div>
          {!r.jobs.length && (
            <div>
              <ShieldCheck />
              <span>Static analysis complete</span>
              <time>{clock(r.updated)}</time>
            </div>
          )}
          <button
            className="link"
            onClick={() => set({ view: "Agent runs", job: test?.id || "" })}
          >
            {test ? "View test results" : "Agent runs"}
            <ArrowRight />
          </button>
        </div>
      </div>
    </div>
  );
}
export function Findings({
  repo: r,
  profile,
  start,
  busy,
  refresh,
}: WorkProps) {
  const modules = r.files.filter((f) => f.path.endsWith(".py"));
  const [target, setTarget] = useState(
    modules.find((f) => !f.path.endsWith("__init__.py"))?.path,
  );
  const [problem, describe] = useState("");
  const inspect = useMutation({
    mutationFn: () =>
      api<{ findings: Issue[] }>("/repos/" + r.id + "/inspect", {
        path: target,
        ...(problem.trim() ? { question: problem } : {}),
      }),
    onSuccess: () => refresh(),
  });
  const { issue, set } = useUI();
  const i = r.issues.find((x) => x.id === issue);
  const canFix =
    i?.path.endsWith(".py") &&
    !i.path.startsWith("tests/") &&
    !i.path.split("/").pop()?.startsWith("test") &&
    (i.auto || profile.model !== "offline");
  return (
    <div className="page">
      <h2>Issues</h2>
      <p>
        Python AST checks and isolated Ruff analysis at{" "}
        <code>{r.head.slice(0, 8)}</code>
      </p>
      {i && (
        <div className="panel info">
          <div className="row">
            <span className={"severity " + i.severity}>
              <i />
              {i.severity}
            </span>
            <code>{i.rule}</code>
            <div className="flex-1" />
            <button className="link" onClick={() => set({ issue: "" })}>
              Close
            </button>
          </div>
          <h2>{i.title}</h2>
          <button className="link" onClick={() => openFile(i.path, i.line)}>
            {i.path}:{i.line} <ArrowUpRight />
          </button>
          <h4>Root cause</h4>
          <p>{i.reason}</p>
          <h4>Suggested fix</h4>
          <p>{i.solution}</p>
          {canFix ? (
            <Button disabled={busy} onClick={() => start(i)}>
              <Sparkles />
              Generate fix
            </Button>
          ) : (
            <small>
              Manual review recommended. Model-assisted repair requires a
              configured provider and Python source.
            </small>
          )}
        </div>
      )}
      <Issues repo={r} />
      {!!modules.length && (
        <div className="panel info">
          <h3>Inspect a Python module</h3>
          <select
            className="field"
            aria-label="Module"
            value={target}
            onChange={(e) => setTarget(e.target.value)}
          >
            {modules.map((f) => (
              <option key={f.path}>{f.path}</option>
            ))}
          </select>
          {profile.model !== "offline" && (
            <input
              className="field"
              maxLength={500}
              placeholder="Describe a suspected bug or expected behavior"
              value={problem}
              onChange={(e) => describe(e.target.value)}
            />
          )}
          <Button
            variant="outline"
            onClick={() => inspect.mutate()}
            disabled={inspect.isPending}
          >
            {inspect.isPending
              ? "Inspecting…"
              : profile.model === "offline"
                ? "Run static analysis"
                : "Review with " + profile.model}
          </Button>
          {inspect.data && (
            <p>
              {inspect.data.findings.length} findings in the last inspection.
            </p>
          )}
          {inspect.error && <p className="error">{inspect.error.message}</p>}
        </div>
      )}
    </div>
  );
}
export function Source({ repo: r }: { repo: Detail }) {
  const { path, line, end, set } = useUI();
  const f = r.files.find((f) => f.path === path) || r.files[0];
  const result = useQuery({
    queryKey: ["file", r.id, r.head, f?.path],
    queryFn: () =>
      api<{ content: string }>(
        "/repos/" + r.id + "/file?path=" + encodeURIComponent(f.path),
      ),
    enabled: !!f,
  });
  if (!f) return <div className="empty">No source available</div>;
  return (
    <div className="source">
      <div className="fileBar">
        <FileCode2 />
        <select
          aria-label="File"
          value={f.path}
          onChange={(e) => openFile(e.target.value)}
        >
          {r.files.map((f) => (
            <option key={f.path}>{f.path}</option>
          ))}
        </select>
        <div className="flex-1" />
        <button className="link" onClick={() => set({ chat: true })}>
          <Sparkles />
          Ask
        </button>
      </div>
      {result.error ? (
        <p className="error">{result.error.message}</p>
      ) : result.data ? (
        <div className="editor">
          <Suspense fallback={<Loading />}>
            <Editor
              key={f.path + line + end}
              line={line}
              end={end}
              value={result.data.content}
              language={f.language
                .toLowerCase()
                .replace("tsx", "typescript")
                .replace("c++", "cpp")}
            />
          </Suspense>
        </div>
      ) : (
        <Loading />
      )}
      <footer>
        <span>{f.language}</span>
        <span>{f.lines} lines</span>
        <span>{f.symbols.length} symbols</span>
      </footer>
    </div>
  );
}
export function SearchView({ repo: r }: { repo: Detail }) {
  const [q, setQ] = useState(""),
    [query, search] = useState("");
  const hits = useQuery({
    queryKey: ["search", r.id, r.head, query],
    queryFn: () =>
      api<Hit[]>("/repos/" + r.id + "/search?q=" + encodeURIComponent(query)),
    enabled: !!query,
  });
  return (
    <div className="page">
      <h2>Code search</h2>
      <p>Rank snippets using BM25 and vector similarity.</p>
      <form
        className="searchForm"
        onSubmit={(e) => {
          e.preventDefault();
          if (q.trim().length >= 2) search(q.trim());
        }}
      >
        <Search />
        <input
          value={q}
          maxLength={400}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Search files, symbols or behavior…"
          autoFocus
          aria-label="Search code"
        />
        <Button disabled={q.trim().length < 2}>Search</Button>
      </form>
      {hits.isFetching ? (
        <Loading message="Retrieving code…" />
      ) : hits.error ? (
        <p className="error">{hits.error.message}</p>
      ) : hits.data?.length ? (
        hits.data.map((h, i) => (
          <button
            className="panel result"
            onClick={() => openFile(h.path, h.start, h.end)}
            key={i}
          >
            <h4>
              <FileCode2 />
              {locationOf(h)}
            </h4>
            <pre>{h.body?.split("\n").slice(0, 6).join("\n")}</pre>
          </button>
        ))
      ) : (
        <div className="empty">
          <BookOpen />
          {query
            ? "No matching code"
            : "Enter a question or symbol to search this snapshot."}
        </div>
      )}
    </div>
  );
}
export function Runs({ repo: r, profile, refresh, start, busy }: WorkProps) {
  const { job, set } = useUI();
  const path = "/repos/" + r.id + "/jobs/" + job;
  const [tab, select] = useState(0);
  const [confirm, setConfirm] = useState(false);
  const query = useQuery({
    queryKey: ["run", r.id, job],
    queryFn: async () => {
      const j = await api<Job>(path);
      if (!active(j.status)) refresh();
      return j;
    },
    enabled: !!job,
    refetchInterval: (q) => (active(q.state.data?.status) ? 700 : false),
  });
  const decision = useMutation({
    mutationFn: (action: string) =>
      api<Job>(path + "/decision", { action, digest: query.data?.digest }),
    onSuccess: () => {
      query.refetch();
      refresh();
      setConfirm(false);
    },
    onError: (e) => {
      set({ error: e.message });
      query.refetch();
    },
  });
  const j = query.data;
  const entries = Object.entries(j?.patch || {});
  const current = entries[tab] || entries[0];
  const trigger = r.is_demo ? "Apply to demo" : "Create pull request";
  return (
    <div className="page">
      <div className="row">
        <h2>{job ? "Run details" : "Agent runs"}</h2>
        <div className="flex-1" />
        {job ? (
          <button className="link" onClick={() => set({ job: "" })}>
            All runs <ArrowRight />
          </button>
        ) : (
          <Button onClick={() => start()} disabled={busy}>
            <Play />
            Run tests
          </Button>
        )}
      </div>
      {!job ? (
        <div className="panel">
          {r.jobs.map((x) => (
            <button
              className="runRow"
              key={x.id}
              onClick={() => set({ job: x.id })}
            >
              <Workflow />
              <span>
                {x.issue?.title || "Repository tests"}
                <small>
                  {pretty(x.status)} · {clock(x.created)}
                </small>
              </span>
              <ChevronRight />
            </button>
          ))}
          {!r.jobs.length && (
            <div className="empty">
              <Workflow />
              Run tests or generate a fix to see agent activity.
            </div>
          )}
        </div>
      ) : query.error ? (
        <p className="error">{query.error.message}</p>
      ) : !j ? (
        <Loading />
      ) : (
        <>
          <div className="panel info">
            <h3>{j.issue?.title || "Repository tests"}</h3>
            <p className="row">
              {active(j.status) ? (
                <LoaderCircle className="animate-spin" />
              ) : (
                <Terminal />
              )}
              {pretty(j.status)} · {j.head.slice(0, 8)}
            </p>
            {j.events.map((item, i) => (
              <details key={i}>
                <summary>
                  {item.label} <small>{clock(item.at)}</small>
                </summary>
                <p>{item.detail}</p>
              </details>
            ))}
            {j.review && <p>{j.review}</p>}
          </div>
          {j.tests.map((t, i) => (
            <details className="panel test" key={i}>
              <summary>
                <FlaskConical />
                {t.label}
                <span className={t.passed ? "green" : "warn"}>
                  {t.passed
                    ? "Passed"
                    : t.label === "Before patch" && t.code === 1
                      ? "Failed before fix"
                      : "Failed"}{" "}
                  · {t.count} {t.count === 1 ? "test" : "tests"}
                </span>
              </summary>
              <pre>{t.output}</pre>
            </details>
          ))}
          {current && (
            <div className="panel diffs">
              <div className="tabs">
                {entries.map(([name], i) => (
                  <button
                    className={i === tab ? "selected" : ""}
                    key={name}
                    onClick={() => select(i)}
                  >
                    {i ? "Regression test" : name}
                  </button>
                ))}
              </div>
              <div className="diff">
                <Suspense fallback={<Loading />}>
                  <Editor
                    key={current[0]}
                    value={current[1].after}
                    before={current[1].before}
                    language="python"
                  />
                </Suspense>
              </div>
            </div>
          )}
          {j.status === "awaiting_review" && (
            <div className="panel info">
              <h3>Review both files before approval</h3>
              <p>
                {r.is_demo
                  ? "Applying changes only updates your demo snapshot."
                  : profile.github
                    ? "Approval will create a new branch and pull request against " +
                      r.branch +
                      ". No merge is performed."
                    : "Connect GitHub with write permission and import the repository to publish."}
              </p>
              {confirm ? (
                <div className="actions">
                  <Button
                    disabled={decision.isPending}
                    onClick={() =>
                      decision.mutate(r.is_demo ? "apply" : "publish")
                    }
                  >
                    <Check />
                    Confirm approval
                  </Button>
                  <Button variant="outline" onClick={() => setConfirm(false)}>
                    Cancel
                  </Button>
                </div>
              ) : (
                <div className="actions">
                  <Button
                    disabled={
                      decision.isPending ||
                      (!r.is_demo && !profile.github) ||
                      r.head !== j.head
                    }
                    onClick={() => setConfirm(true)}
                  >
                    <GitPullRequest />
                    {trigger}
                  </Button>
                  <Button
                    disabled={decision.isPending}
                    variant="outline"
                    onClick={() => decision.mutate("reject")}
                  >
                    Reject
                  </Button>
                </div>
              )}
            </div>
          )}
          {j.url && (
            <a className="link" href={j.url} rel="noreferrer" target="_blank">
              View pull request <ArrowUpRight />
            </a>
          )}
        </>
      )}
    </div>
  );
}
