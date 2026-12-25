// The form of one tool (P1688), from its listed `inputSchema` alone, with no DOM: what `fieldsOf` gives a screen to draw, and what
// `valuesOf` sends. The label is the argument's own `description` (the Operation's help, Python's words). A `const` is sent, never
// shown. The page checks nothing that the server checks: a missing value goes as missing, and Python's answer says what is wrong.

export type Prop = {
  type?: string | string[];
  description?: string;
  enum?: string[];
  const?: unknown;
  default?: unknown;
  items?: Prop;
  contentMediaType?: string; // a whole text (`About(long=True)`), not one line
  prefixItems?: Prop[];
  metavar?: string | string[];
};
export type InputSchema = { properties?: Record<string, Prop>; required?: string[] };

// select: an enum; checkbox: a boolean; number: an integer; long: a whole text, sent as the person wrote it; lines: a list of strings, one per line; json: an object, a list of
// several kinds or `prefixItems` (`wrap`: the one item of a list, so the text is the item and the list is built here). `item` names what a
// list's line holds, by its schema alone, the same rule for every list: a string item's `metavar` (such as ID=VALUE); a payload item
// (an object or a list) is JSON, never its CLI metavar FILE, and gets null (the screen says JSON).
export type FieldKind = "text" | "long" | "number" | "checkbox" | "select" | "lines" | "json";
export interface Field {
  name: string;
  label: string;
  kind: FieldKind;
  options: string[];
  required: boolean;
  wrap: boolean;
  item: string | null;
}

// A value the form cannot send: text that is no JSON. Its words name the field.
export class FormError extends Error {}

const typesOf = (prop: Prop): string[] => (Array.isArray(prop.type) ? prop.type : prop.type === undefined ? [] : [prop.type]);

function itemOf(prop: Prop, kind: FieldKind): string | null {
  const names = Array.isArray(prop.metavar) ? prop.metavar : prop.metavar === undefined ? [] : [prop.metavar];
  const first = prop.prefixItems?.[0] ?? prop.items;
  return kind === "lines" || (kind === "json" && first !== undefined && typesOf(first).join() === "string") ? names[0] ?? null : null;
}

function kindOf(prop: Prop): { kind: FieldKind; wrap: boolean } {
  const types = typesOf(prop);
  if (prop.enum) return { kind: "select", wrap: false };
  if (types.length === 1 && types[0] === "boolean") return { kind: "checkbox", wrap: false };
  if (types.length === 1 && (types[0] === "integer" || types[0] === "number")) return { kind: "number", wrap: false };
  if (types.length === 1 && types[0] === "array" && prop.prefixItems) return { kind: "json", wrap: prop.prefixItems.length === 1 };
  if (types.length === 1 && types[0] === "array" && typesOf(prop.items ?? {}).join() === "string") return { kind: "lines", wrap: false };
  if (types.length === 1 && types[0] === "string") return { kind: prop.contentMediaType === "text/plain" ? "long" : "text", wrap: false };
  return { kind: "json", wrap: false };
}

export function fieldsOf(schema: InputSchema): Field[] {
  const required = schema.required ?? [];
  return Object.entries(schema.properties ?? {})
    .filter(([, prop]) => !("const" in prop))
    .map(([name, prop]) => {
      const { kind, wrap } = kindOf(prop);
      return { name, label: prop.description ?? name, options: prop.enum ?? [], required: required.includes(name), kind, wrap, item: itemOf(prop, kind) };
    });
}

// What the person put in each field (a checkbox's boolean, any other's text), as the call's values: every `const`, then each field
// that holds something. An empty field is left out, so the Operation's own default holds.
export function valuesOf(schema: InputSchema, raw: Record<string, string | boolean>): Record<string, unknown> {
  const values: Record<string, unknown> = {};
  for (const [name, prop] of Object.entries(schema.properties ?? {})) if ("const" in prop) values[name] = prop.const;
  for (const field of fieldsOf(schema)) {
    const given = raw[field.name];
    if (field.kind === "checkbox") {
      if (given === true) values[field.name] = true;
      continue;
    }
    const text = typeof given === "string" ? given.trim() : "";
    if (text === "") continue;
    if (field.kind === "long") values[field.name] = given;
    else if (field.kind === "number") values[field.name] = Number.isFinite(Number(text)) ? Number(text) : text; // not a number: Python refuses it
    else if (field.kind === "lines") values[field.name] = text.split("\n").map((line) => line.trim()).filter((line) => line !== "");
    else if (field.kind === "json") {
      let parsed: unknown;
      try {
        parsed = JSON.parse(text);
      } catch {
        throw new FormError(`${field.name}: the text is not JSON`);
      }
      values[field.name] = field.wrap ? [parsed] : parsed;
    } else values[field.name] = text;
  }
  return values;
}
