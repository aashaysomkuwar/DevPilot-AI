import { create } from "zustand";
export type View = "Overview" | "Code" | "Search" | "Issues" | "Agent runs";
type Ui = {
  view: View;
  path: string;
  line: number;
  end: number;
  issue: string;
  job: string;
  dark: boolean;
  collapsed: boolean;
  chat: boolean;
  drawer: boolean;
  modal: string;
  error: string;
  set: (v: Partial<Ui>) => void;
};
export const useUI = create<Ui>((set) => ({
  view: "Overview",
  path: "",
  line: 1,
  end: 1,
  issue: "",
  job: "",
  dark: localStorage.theme !== "light",
  collapsed: false,
  chat: window.innerWidth >= 1080,
  drawer: false,
  modal: "",
  error: "",
  set,
}));
export const openFile = (path: string, line = 1, end = line) =>
  useUI
    .getState()
    .set({
      view: "Code",
      path,
      line,
      end,
      drawer: false,
      ...(window.innerWidth < 1080 ? { chat: false } : {}),
    });
