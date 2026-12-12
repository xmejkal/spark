import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { fieldsOf, FormError, valuesOf } from "../src/operation_form";

// The real tool list of `python -m spark_mcp --web` (tests/test_screens_contract.py keeps it current).
const tools: any[] = JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "web-tools.json"), "utf8")).tools;
const schemaOf = (name: string) => tools.find((tool) => tool.name === name).inputSchema;

test("needs-set's form is its items as JSON text, labelled by the Operation's own help, with no project and no dry run", () => {
  const fields = fieldsOf(schemaOf("needs-set-preview"));
  expect(fields.map((field) => [field.name, field.kind, field.wrap, field.required])).toEqual([["project_and_items", "json", true, true]]);
  expect(fields[0].label).toBe(schemaOf("needs-set-preview").properties.project_and_items.description);
  const items = [{ id: "light", does: "indicate", what: "light" }];
  expect(valuesOf(schemaOf("needs-set-preview"), { project_and_items: JSON.stringify(items) })).toEqual({ project_and_items: [items] });
});

test("pick's form is one NEED=ID per line, and its passed-over list is JSON text", () => {
  const fields = fieldsOf(schemaOf("pick-preview"));
  expect(fields.map((field) => [field.name, field.kind])).toEqual([["project_and_picks", "lines"], ["passed_over", "json"], ["owned", "number"]]); // P1900: --owned N
  expect(valuesOf(schemaOf("pick-preview"), { project_and_picks: " light=led-red-5mm\n\nbutton=tactile \n", passed_over: "" })).toEqual({
    project_and_picks: ["light=led-red-5mm", "button=tactile"],
  });
});

test("a list place says what its line holds by its schema alone: pick's NEED=ID, needs-set's JSON and never its CLI FILE", () => {
  expect(fieldsOf(schemaOf("pick-preview"))[0].item).toBe("NEED=ID");
  expect(fieldsOf(schemaOf("needs-set-preview"))[0].item).toBeNull();
  expect(fieldsOf(schemaOf("show-flow")).length).toBe(0);
});

test("text that is no JSON is refused, naming its field", () => {
  expect(() => valuesOf(schemaOf("needs-set-preview"), { project_and_items: "[{" })).toThrow(FormError);
  expect(() => valuesOf(schemaOf("needs-set-preview"), { project_and_items: "[{" })).toThrow("project_and_items");
});

test("a const is sent and never shown; an enum is a select; a boolean a checkbox, sent only when ticked; an integer a number", () => {
  const scenario = schemaOf("run-scenario");
  expect(fieldsOf(scenario).map((field) => field.name)).not.toContain("dry_run");
  expect(valuesOf(scenario, {})).toEqual({ dry_run: true });
  expect(fieldsOf(scenario).find((field) => field.name === "timeout_ms")?.kind).toBe("number");
  expect(valuesOf(scenario, { timeout_ms: "5000" })).toEqual({ dry_run: true, timeout_ms: 5000 });
  const look = fieldsOf(schemaOf("look"));
  expect(look.find((field) => field.name === "no_simulation")?.kind).toBe("checkbox");
  expect(valuesOf(schemaOf("look"), { no_simulation: false, ignore_older_runs: true })).toEqual({ ignore_older_runs: true });
  const surface = fieldsOf(schemaOf("show-layout")).find((field) => field.options.length > 0);
  expect(surface?.kind).toBe("select");
});

test("an empty field is left out, so the Operation's own default holds; a tool with no argument has no field", () => {
  expect(valuesOf(schemaOf("requirements-preview"), { replies: "   " })).toEqual({});
  expect(fieldsOf(schemaOf("show-flow"))).toEqual([]);
  expect(fieldsOf(schemaOf("check-firmware"))).toEqual([]);
});
