import { useState, useEffect, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import {
  QueryClient,
  QueryClientProvider,
  useMutation,
  useQuery,
} from "@tanstack/react-query";
import { motion, MotionConfig } from "framer-motion";
import * as Dialog from "@radix-ui/react-dialog";
import {
  Layers3,
  PanelLeft,
  ChevronDown,
  ChevronRight,
  ChevronsUpDown,
  Folder,
  FolderOpen,
  Sun,
  Moon,
  Settings,
  LayoutDashboard,
  Search,
  Workflow,
  CircleDot,
  SquareCode,
  FileCode2,
  Braces,
  FileText,
  Database,
  GitBranch,
  Plus,
  X,
  Github,
  BookOpen,
  RefreshCw,
  Trash2,
  MessagesSquare,
  LogOut,
  ArrowUpRight,
  PanelRight,
  Check,
} from "lucide-react";
import {
  api,
  type Repo,
  type Detail,
  type Job,
  type Profile,
  type Issue,
  active,
} from "./lib/api";
import { useUI, openFile, type View } from "./lib/store";
import { Button } from "./components/ui/button";
import { Chat } from "./components/Chat";
import {
  Loading,
  Overview,
  Findings,
  Source,
  SearchView,
  Runs,
} from "./components/Workspace";
import "@fontsource-variable/inter/index.css";
import "@fontsource-variable/jetbrains-mono/index.css";
import "./styles.css";

const client = new QueryClient({
  defaultOptions: {
    queries: { retry: 1, refetchOnWindowFocus: false, staleTime: 10000 },
  },
});
const nav = [
  ["Overview", LayoutDashboard],
  ["Code", SquareCode],
  ["Search", Search],
  ["Issues", CircleDot],
  ["Agent runs", Workflow],
] as const;
function Tree({ paths, dir = "" }: { paths: string[]; dir?: string }) {
  const { path } = useUI();
  const items = Array.from(
    new Set(paths.map((p) => p.slice(dir.length).split("/")[0])),
  )
    .map((n) => ({
      n,
      p: dir + n,
      folder: paths.some((p) => p.startsWith(dir + n + "/")),
    }))
    .sort(
      (a, b) => Number(b.folder) - Number(a.folder) || a.n.localeCompare(b.n),
    );
  return (
    <>
      {items.map(({ n, p, folder }) => {
        if (folder)
          return (
            <details key={p} open={p === "ledger" || path.startsWith(p + "/")}>
              <summary>
                <ChevronRight className="chev" />
                <Folder className="closed" />
                <FolderOpen className="opened" />
                {n}
              </summary>
              <div className="nest">
                <Tree
                  paths={paths.filter((x) => x.startsWith(p + "/"))}
                  dir={p + "/"}
                />
              </div>
            </details>
          );
        const ext = n.split(".").pop(),
          Icon =
            ext === "md"
              ? FileText
              : ext === "sql"
                ? Database
                : ext === "json"
                  ? Braces
                  : FileCode2;
        return (
          <button
            key={p}
            className={"file " + (p === path ? "selected" : "")}
            onClick={() => openFile(p)}
            title={p}
          >
            <Icon className={"ext-" + ext} />
            <span className="truncate">{n}</span>
          </button>
        );
      })}
    </>
  );
}
function Side({
  repo: r,
  profile,
  go,
}: {
  repo: Detail;
  profile: Profile;
  go: (v: View) => void;
}) {
  const { view, collapsed, set, drawer } = useUI();
  return (
    <>
      {drawer && (
        <button
          aria-label="Dismiss menu"
          className="shade"
          onClick={() => set({ drawer: false })}
        />
      )}
      <aside
        className={
          "side " + (drawer ? "drawer " : "") + (collapsed ? "mini" : "")
        }
      >
        <header className="brand">
          <img src="/mark.svg" width="31" height="31" alt="" />
          <strong>DevPilot</strong>
          <div className="flex-1" />
          <Button
            size="icon"
            title="Toggle sidebar"
            variant="ghost"
            onClick={() =>
              set(drawer ? { drawer: false } : { collapsed: !collapsed })
            }
          >
            <PanelLeft />
          </Button>
        </header>
        <button
          className="repoPicker"
          title="Switch repository"
          onClick={() => set({ modal: "Repositories", drawer: false })}
        >
          <span className="repoIcon">
            <Github />
          </span>
          <div>
            <b>{r.name.split("/")[1]}</b>
            <small>
              <GitBranch />
              {r.branch}
            </small>
          </div>
          <ChevronsUpDown />
        </button>
        <nav>
          {nav.map(([v, I]) => (
            <button
              key={v}
              title={v}
              className={view === v ? "selected" : ""}
              onClick={() => go(v)}
            >
              <I />
              <span>{v}</span>
              {v === "Issues" && !!r.issues.length && (
                <span className="count">{r.issues.length}</span>
              )}
              {v === "Search" && <kbd>⌘ K</kbd>}
            </button>
          ))}
        </nav>
        <details open className="explore">
          <summary>
            <ChevronDown />
            Explorer
          </summary>
          <div className="tree scroll">
            <Tree paths={r.files.map((f) => f.path)} />
          </div>
        </details>
        <button
          className="account"
          title="Account and settings"
          onClick={() => set({ modal: "Settings", drawer: false })}
        >
          <div className="avatar">
            {profile.name
              .split(" ")
              .map((x) => x[0])
              .join("")
              .slice(0, 2)
              .toUpperCase()}
          </div>
          <div>
            <b>{profile.name}</b>
            <small>
              {profile.github
                ? "GitHub connected"
                : profile.local
                  ? "Local workspace"
                  : "Demo workspace"}
            </small>
          </div>
          <Settings />
        </button>
      </aside>
    </>
  );
}
function Modal({ children }: { children: ReactNode }) {
  const { modal, set } = useUI();
  return (
    <Dialog.Root
      open={!!modal}
      onOpenChange={(v) => {
        if (!v) set({ modal: "" });
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="overlay" />
        <Dialog.Content className="dialog" aria-describedby={undefined}>
          <div className="row">
            <Dialog.Title>{modal}</Dialog.Title>
            <div className="flex-1" />
            <Dialog.Close asChild>
              <Button variant="ghost" size="icon" title="Close">
                <X />
              </Button>
            </Dialog.Close>
          </div>
          {children}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
function App() {
  const { view, set, drawer, chat, dark, modal, error, collapsed } = useUI();
  const [id, pick] = useState(sessionStorage.lastRepo || "");
  const [name, change] = useState("");
  const session = useQuery({
    queryKey: ["session"],
    queryFn: () => api<Profile>("/session", {}),
    staleTime: Infinity,
  });
  const repos = useQuery({
    queryKey: ["repos"],
    queryFn: () => api<Repo[]>("/repos"),
    enabled: !!session.data,
  });
  const current = repos.data?.find((x) => x.id === id) || repos.data?.[0];
  const path = "/repos/" + current?.id;
  const query = useQuery({
    queryKey: ["detail", current?.id],
    queryFn: () => api<Detail>(path),
    enabled: !!current,
    refetchInterval: (q) =>
      q.state.data?.status === "indexing"
        ? 1800
        : q.state.data?.jobs.some((j) => active(j.status))
          ? 2400
          : false,
  });
  const refresh = () =>
    client.invalidateQueries({ queryKey: ["detail", current?.id] });
  const selectRepo = async (key: string) => {
    sessionStorage.lastRepo = key;
    await repos.refetch();
    pick(key);
    set({
      modal: "",
      drawer: false,
      view: "Overview",
      path: "",
      issue: "",
      job: "",
      error: "",
    });
  };
  const mutation = useMutation({
    mutationFn: async (fn: () => Promise<unknown>) => fn(),
    onError: (e) => set({ error: e.message }),
  });
  const act = mutation.mutate;
  const go = (v: View) =>
    set({
      view: v,
      drawer: false,
      job: "",
      issue: "",
      ...(innerWidth < 1080 ? { chat: false } : {}),
    });
  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    localStorage.theme = dark ? "dark" : "light";
  }, [dark]);
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        go("Search");
      }
      if (e.key === "Escape" && !modal)
        set({ drawer: false, ...(innerWidth < 1080 ? { chat: false } : {}) });
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [drawer, modal]);
  const err = session.error || repos.error || query.error;
  if (err)
    return (
      <div className="loading screen">
        <p>{err.message}</p>
        <Button onClick={() => location.reload()}>Retry</Button>
      </div>
    );
  const r = query.data,
    profile = session.data;
  if (!r || !profile)
    return (
      <div className="screen">
        <Loading message="Opening your workspace…" />
      </div>
    );
  const start = (i?: Issue) =>
    act(async () => {
      const j = await api<Job>(path + "/jobs", {
        action: i ? "fix" : "test",
        issue: i?.id || "",
      });
      set({ view: "Agent runs", job: j.id });
      await refresh();
    });
  const sync = () =>
    act(async () => {
      await api(path + "/refresh", {});
      set({ modal: "", view: "Overview", issue: "", job: "", path: "" });
      await refresh();
    });
  const props = { repo: r, profile, start, busy: mutation.isPending, refresh };
  const toggleChat = () => set({ chat: !chat, drawer: false });
  const busy = mutation.isPending;
  return (
    <div
      className={
        "shell " + (collapsed ? "collapsed " : "") + (chat ? "withChat" : "")
      }
    >
      <Side repo={r} profile={profile} go={go} />
      <main>
        <header className="bar top">
          <Button
            className="openMenu"
            size="icon"
            variant="ghost"
            title="Open sidebar"
            onClick={() => set({ drawer: true })}
          >
            <PanelLeft />
          </Button>
          <Layers3 />
          <button
            className="crumb"
            onClick={() => set({ modal: "Repositories" })}
          >
            {r.name.split("/").pop()}
          </button>
          {r.is_demo && <span className="demo">Demo</span>}
          <ChevronRight />
          <b>{view}</b>
          <div className="flex-1" />
          <Button
            size="icon"
            variant="ghost"
            title={r.is_demo ? "Reset demo" : "Refresh index"}
            disabled={r.status === "indexing"}
            onClick={() => (r.is_demo ? set({ modal: "Reset demo" }) : sync())}
          >
            <RefreshCw
              className={r.status === "indexing" ? "animate-spin" : ""}
            />
          </Button>
          <Button
            size="icon"
            variant="ghost"
            title="Toggle theme"
            onClick={() => set({ dark: !dark })}
          >
            {dark ? <Sun /> : <Moon />}
          </Button>
          <Button
            size="icon"
            variant="ghost"
            title="Toggle assistant"
            onClick={toggleChat}
          >
            {chat ? <PanelRight /> : <MessagesSquare />}
          </Button>
        </header>
        <section className="body scroll" key={r.id + view}>
          {r.status === "indexing" ? (
            <Loading message="Parsing source and indexing symbols…" />
          ) : r.status === "error" ? (
            <div className="loading">
              <p>{r.error}</p>
              <Button onClick={sync}>Retry indexing</Button>
              <Button
                variant="ghost"
                onClick={() => set({ modal: "Repositories" })}
              >
                Switch repository
              </Button>
            </div>
          ) : (
            <motion.div
              className="view"
              initial={{ opacity: 0, y: 4 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.18 }}
            >
              {view === "Overview" ? (
                <Overview {...props} />
              ) : view === "Code" ? (
                <Source repo={r} />
              ) : view === "Search" ? (
                <SearchView repo={r} />
              ) : view === "Issues" ? (
                <Findings {...props} />
              ) : (
                <Runs {...props} />
              )}
            </motion.div>
          )}
        </section>
      </main>
      {chat && r.status === "ready" && (
        <>
          <button
            className="chatShade"
            aria-label="Close chat overlay"
            onClick={toggleChat}
          />
          <Chat key={r.id} repo={r} profile={profile} refresh={refresh} />
        </>
      )}
      <Modal>
        {modal === "Repositories" && (
          <>
            <p>Choose a connected repository or import from GitHub.</p>
            {repos.data?.map((o) => (
              <button
                className="suggestion"
                key={o.id}
                onClick={() => selectRepo(o.id)}
              >
                <Github />
                {o.name}
                {o.id === r.id && <Check />}
              </button>
            ))}
            {profile.local || profile.github ? (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  act(async () => {
                    const next = await api<Repo>("/repos", { name });
                    change("");
                    await selectRepo(next.id);
                  });
                }}
              >
                <label>GitHub repository</label>
                <input
                  autoFocus
                  value={name}
                  onChange={(e) => change(e.target.value)}
                  placeholder="owner/repository"
                  required
                />
                <Button disabled={busy || !name.trim()}>
                  <Plus />
                  Import repository
                </Button>
              </form>
            ) : (
              <Button onClick={() => set({ modal: "Settings" })}>
                GitHub access
              </Button>
            )}
            {!r.is_demo && (
              <Button
                variant="ghost"
                onClick={() => set({ modal: "Remove repository" })}
              >
                <Trash2 />
                Remove current index
              </Button>
            )}
          </>
        )}
        {modal === "Settings" && (
          <>
            <p>
              {profile.name} ·{" "}
              {profile.github ? "Signed in with GitHub" : "Guest session"}
            </p>
            <div className="settings">
              <span>
                Answer mode<b>{profile.model}</b>
              </span>
              <span>
                Embeddings
                <b>
                  {profile.encoder === "hash" ? "Feature hashing" : "MiniLM"}
                </b>
              </span>
              <span>
                Index revision<code>{r.head.slice(0, 8)}</code>
              </span>
            </div>
            {["openai", "gemini"].includes(profile.model) && (
              <p>
                Using this model sends relevant source snippets to{" "}
                {profile.model}.
              </p>
            )}
            {!profile.github &&
              (profile.oauth ? (
                <Button asChild>
                  <a href="/api/auth/github">
                    <Github />
                    Connect GitHub
                  </a>
                </Button>
              ) : (
                <p>
                  GitHub sign-in requires OAuth credentials in the server
                  environment.
                </p>
              ))}
            <div className="actions">
              <Button variant="outline" asChild>
                <a href="/api/docs" target="_blank" rel="noreferrer">
                  <BookOpen />
                  API docs
                  <ArrowUpRight />
                </a>
              </Button>
              <Button
                variant="outline"
                onClick={() =>
                  act(async () => {
                    await api("/logout", {});
                    location.reload();
                  })
                }
              >
                <LogOut />
                Sign out
              </Button>
            </div>
            <Button
              variant="ghost"
              onClick={() => set({ modal: "Delete workspace" })}
            >
              Delete workspace data
            </Button>
          </>
        )}
        {modal === "Reset demo" && (
          <>
            <p>
              This restores the original demo files and clears demo chat and
              agent history.
            </p>
            <Button disabled={busy} onClick={sync}>
              Reset demo
            </Button>
          </>
        )}
        {modal === "Remove repository" && (
          <>
            <p>
              Remove the index, chats and runs for {r.name}? The GitHub
              repository is unaffected.
            </p>
            <Button
              variant="danger"
              disabled={busy}
              onClick={() =>
                act(async () => {
                  await api(path, undefined, "DELETE");
                  await selectRepo("");
                })
              }
            >
              Remove index
            </Button>
          </>
        )}
        {modal === "Delete workspace" && (
          <>
            <p>
              This deletes all your DevPilot indexes, history and stored GitHub
              access. Your GitHub repositories are unaffected.
            </p>
            <Button
              variant="danger"
              disabled={busy}
              onClick={() =>
                act(async () => {
                  await api("/account", undefined, "DELETE");
                  location.reload();
                })
              }
            >
              Delete all workspace data
            </Button>
          </>
        )}
      </Modal>
      {error && (
        <div role="alert" className="toast">
          {error}
          <button title="Dismiss" onClick={() => set({ error: "" })}>
            <X />
          </button>
        </div>
      )}
    </div>
  );
}
createRoot(document.getElementById("root")!).render(
  <QueryClientProvider client={client}>
    <MotionConfig reducedMotion="user">
      <App />
    </MotionConfig>
  </QueryClientProvider>,
);
