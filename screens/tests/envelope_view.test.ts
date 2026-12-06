import { expect, test } from "bun:test";
import { viewOf } from "../src/envelope_view";

const envelope = {
  op: "show-flow",
  status: "problems",
  data: { stands_at: "build", name: "p", guide: { now: { phase: "build" } } },
  problems: [{ subject: "light", sentence: "`does` is one of sense, input", fix: "use one of them" }],
  unchecked: [],
  next: [
    { op: "build-board", argv: ["p/requirements.json", "--keep", "p"], why: "Build the board", effects: ["writes"], needs_yes: false },
    { op: "deploy", argv: ["--project", "p"], why: "Deploy it in your terminal", effects: ["board"], needs_yes: true },
  ],
};

test("the view holds the status, the findings in Python's words and each data key", () => {
  const view = viewOf(envelope, ["build-board", "show-flow"]);
  expect([view.op, view.status]).toEqual(["show-flow", "problems"]);
  expect(view.findings).toBe("`does` is one of sense, input. Use one of them");
  expect(view.data.map((row) => row.key)).toEqual(["stands_at", "name", "guide"]);
  expect(view.data[0].text).toBe("build");
  expect(JSON.parse(view.data[2].text)).toEqual({ now: { phase: "build" } });
});

test("a step whose op the server lists is a button; any other is its why and its line to copy", () => {
  const [build, deploy] = viewOf(envelope, ["build-board"]).steps;
  expect([build.button, build.op, build.why]).toEqual([true, "build-board", "Build the board"]);
  expect([deploy.button, deploy.why, deploy.line]).toEqual([false, "Deploy it in your terminal", "deploy --project p"]);
});

test("an answer with no data, no findings and no steps is an empty view, never a throw", () => {
  expect(viewOf({ op: "needs", status: "ok", data: null }, [])).toEqual({ op: "needs", status: "ok", findings: null, data: [], steps: [] });
  expect(viewOf(null, [])).toEqual({ op: "", status: "", findings: null, data: [], steps: [] });
});
