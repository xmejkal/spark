import { expect, test } from "bun:test";
import { stepOf, viewOf } from "../src/envelope_view";

const envelope = {
  op: "show-flow",
  status: "problems",
  data: { stands_at: "build", name: "p", guide: { now: { phase: "build" } } },
  problems: [{ subject: "light", sentence: "`does` is one of sense, input", fix: "use one of them" }],
  unchecked: [],
  next: [
    { op: "build-board", argv: ["p/requirements.json", "--keep", "p"], why: "Build the board", effects: ["writes"], needs_yes: false, line: null, pressable: true, values: { keep: "p" } },
    { op: "deploy", argv: ["--project", "p"], why: "Deploy it in your terminal", effects: ["board"], needs_yes: true, line: '"$HOME"/spark/scripts/deploy.py --project "$HOME"/p' },
    { op: "pick", argv: ["--pick", "p", "light=x"], why: "Pick it", effects: ["writes"], needs_yes: false, needs_person: true },
  ],
};

test("the view holds the status, the findings in Python's words and each data key", () => {
  const view = viewOf(envelope, ["build-board", "show-flow"]);
  expect([view.op, view.status]).toEqual(["show-flow", "problems"]);
  expect(view.findings).toBe("`does` is one of sense, input. Use one of them.");
  expect(view.data.map((row) => row.key)).toEqual(["stands_at", "name", "guide"]);
  expect(view.data[2].value).toEqual({ now: { phase: "build" } });
  expect(view.data[0].text).toBe("build");
  expect(JSON.parse(view.data[2].text)).toEqual({ now: { phase: "build" } });
});

test("a step the server marks pressable and lists is a button with the server's values; any other is its why and the server's line to copy, never one built here", () => {
  const [build, deploy, pick] = viewOf(envelope, ["build-board", "deploy", "pick"]).steps;
  expect([build.button, build.op, build.why, build.line, build.values]).toEqual([true, "build-board", "Build the board", null, { keep: "p" }]);
  expect(viewOf(envelope, []).steps[0].button).toBe(false); // pressable but not listed: no tool to open
  // a step with no `pressable` is never a button, whatever it needs: the server decides, the page computes nothing (P1738)
  expect([deploy.button, deploy.why, deploy.line]).toEqual([false, "Deploy it in your terminal", '"$HOME"/spark/scripts/deploy.py --project "$HOME"/p']);
  expect([pick.button, pick.line]).toEqual([false, null]);
});

test("each data key keeps its raw value beside its text, and the mask's project placeholder shows as the project's name", () => {
  const view = viewOf({ op: "check-firmware", status: "ok", data: { project: "<project>", imports: { total: 3 } }, problems: [{ sentence: "<project>/firmware is empty" }] }, [], "walk");
  expect(view.data).toEqual([{ key: "project", text: "walk", value: "<project>" }, { key: "imports", text: '{\n  "total": 3\n}', value: { total: 3 } }]);
  expect(view.findings).toBe("walk/firmware is empty");
});

test("an answer with no data, no findings and no steps is an empty view, never a throw", () => {
  expect(viewOf({ op: "needs", status: "ok", data: null }, [])).toEqual({ op: "needs", status: "ok", findings: null, notes: [], truncated: null, data: [], steps: [] });
  expect(viewOf(null, [])).toEqual({ op: "", status: "", findings: null, notes: [], truncated: null, data: [], steps: [] });
});

test("P1689: each note is `subject: sentence` or the sentence alone, and the project placeholder shows as the project's name", () => {
  const view = viewOf({ op: "pick", status: "ok", notes: [{ subject: "stick", sentence: "kept in <project>" }, { subject: null, sentence: "no needs yet" }] }, [], "walk");
  expect(view.notes).toEqual(["stick: kept in walk", "no needs yet"]);
  expect(viewOf({ op: "x", status: "ok" }, []).notes).toEqual([]);
});

test("P1689: `truncated` is read from two numbers; anything else is null", () => {
  expect(viewOf({ op: "match", status: "ok", truncated: { shown: 1, total: 5 } }, []).truncated).toEqual({ shown: 1, total: 5 });
  expect(viewOf({ op: "match", status: "ok", truncated: { shown: "1", total: 5 } }, []).truncated).toBeNull();
  expect(viewOf({ op: "match", status: "ok", truncated: null }, []).truncated).toBeNull();
  expect(viewOf({ op: "match", status: "ok" }, []).truncated).toBeNull();
});

test("P1770: stepOf reads one step as a next step: a button only when pressable and listed, with its values, its label else its why", () => {
  const step = { op: "show-layout", why: "draw the board", pressable: true, values: { surface: "perfboard" } };
  expect(stepOf(step, ["show-layout"])).toEqual({ op: "show-layout", why: "draw the board", label: "draw the board", line: null, effects: [], values: { surface: "perfboard" }, button: true });
  expect(stepOf(step, []).button).toBe(false);
  expect(stepOf({ op: "show-layout" }, ["show-layout"]).button).toBe(false);
});
