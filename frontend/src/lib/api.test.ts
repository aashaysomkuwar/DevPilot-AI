import { expect, it } from "vitest";
import { active, languageStats, locationOf } from "./api";
it("keeps the full path in a line range", () => {
  expect(locationOf({ path: "src/lib/api.ts", start: 3, end: 5 })).toBe(
    "src/lib/api.ts:3–5",
  );
  expect(locationOf({ path: "x.py", start: 7, end: 7 })).toBe("x.py:7");
});
it("sorts language usage by line count", () => {
  const files = ["Python", "Go", "Python"].map((language, i) => ({
    path: String(i),
    language,
    lines: [3, 2, 5][i],
    symbols: [],
    dependencies: [],
  }));
  expect(languageStats(files)).toEqual([
    { name: "Python", pct: 80 },
    { name: "Go", pct: 20 },
  ]);
  expect(languageStats([])).toEqual([]);
});
it("stops polling for an approval", () => {
  expect(active("running")).toBe(true);
  expect(active("awaiting_review")).toBe(false);
});
