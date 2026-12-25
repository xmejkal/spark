// bun screens/build_app.ts [outdir [entry]]: bundle src/app.ts, or an app's own entry, into ONE file, outdir/NAME.html (default
// platform_base/page/app.html), with the script inline, and write NAME.sources.json beside it: the bun version, the sha256 of each
// source and of the bundle, and each bundled package, so a check can tell a stale bundle without bun.
// With an outdir, both files go there (the test that rebuilds into a temp folder).
// An app that keeps this file in its own screens/ says the rest in package.json's "build" (package.json is a source already):
// "name" (default "app"), "out" (the default outdir, from here) and "styles" (the stylesheets joined in order, default
// ["shells/design.css", "shells/app.css"]). Each dependency of package.json is bundled with its licence notice, which MIT asks for in every copy.
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
import { dirname, join, relative, resolve } from "node:path";

const here = dirname(new URL(import.meta.url).pathname);
// an app's entry imports the platform's parts as "platform/card", wherever the two checkouts are
const platform: import("bun").BunPlugin = {
  name: "platform",
  setup(build) {
    build.onResolve({ filter: /^platform\// }, (args) => ({ path: join(here, "src", args.path.slice("platform/".length) + ".ts") }));
  },
};
const pins = JSON.parse(readFileSync(join(here, "package.json"), "utf8"));
const settings: { name?: string; out?: string; styles?: string[] } = pins.build ?? {};
const name = settings.name ?? "app";
const styles = settings.styles ?? ["shells/design.css", "shells/app.css"];
const out = resolve(process.argv[2] ?? join(here, settings.out ?? "../platform_base/page"));
const entry = process.argv[3] ? resolve(process.argv[3]) : join(here, "src/app.ts");
process.chdir(here); // the bundle names each source by its path from the cwd, so the bytes must not depend on it
const sha = (path: string): string => createHash("sha256").update(readFileSync(join(here, path))).digest("hex");

const built = await Bun.build({ entrypoints: [entry], plugins: [platform], target: "browser", minify: true });
if (!built.success) {
  console.error(built.logs.join("\n"));
  process.exit(1);
}
// The notice of each bundled package, written here so it does not depend on what the minifier keeps.
const installed = (pin: string) => JSON.parse(readFileSync(join(here, "node_modules", pin, "package.json"), "utf8"));
const names = Object.keys(pins.dependencies ?? {}).sort();
const notices = names.map((pin) => `/*! ${pin} ${installed(pin).version}, ${installed(pin).license} License:\n${readFileSync(join(here, "node_modules", pin, "LICENSE"), "utf8").replace(/\*\//g, "* /")}*/\n`);
// A "</script" inside the code would end the tag.
const code = (notices.join("") + (await built.outputs[0].text())).replace(/<\/script/gi, "<\\/script");
const shell = readFileSync(join(here, "shells/app.html"), "utf8");
const css = styles.map((path) => readFileSync(join(here, path), "utf8")).join("");
mkdirSync(out, { recursive: true });
// The second layer under what the page draws (P1575): a CSP in the page itself. The host's own default (MCP Apps 2026-01-26) is
// default-src 'none', script-src 'self' 'unsafe-inline' and frame-src 'none'; a meta adds to it (the strictest of both holds), and its
// script-src admits this one inline script by its hash, so no inline handler and no javascript: URL runs, whatever a picture holds.
// connect-src, img-src, manifest-src and worker-src 'self' let the page of `--web` (P1687) fetch its own /mcp and be installed; in an MCP host the host's CSP still holds.
const script = "\n" + code + "\n";
const hash = createHash("sha256").update(script).digest("base64");
const csp = `default-src 'none'; script-src 'sha256-${hash}'; style-src 'unsafe-inline'; img-src 'self' data:; media-src data:; connect-src 'self'; manifest-src 'self'; worker-src 'self'; frame-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'`;
writeFileSync(
  join(out, name + ".html"),
  shell
    .replace("<!--APP_CSP-->", () => `<meta http-equiv="Content-Security-Policy" content="${csp}">`)
    .replace("<!--APP_STYLE-->", () => "<style>\n" + css + "</style>")
    .replace("<!--APP_SCRIPT-->", () => "<script>" + script + "</script>"),
);

const sources = [...readdirSync(join(here, "src")).sort().map((file) => "src/" + file), "shells/app.html", ...styles, "build_app.ts", "package.json"];
if (existsSync(join(here, "bun.lock"))) sources.push("bun.lock");
// an app's own entry is a source too, so its check sees a stale bundle (its own imports are the app's to list)
if (process.argv[3]) sources.push(relative(here, entry));
const bundle = createHash("sha256").update(readFileSync(join(out, name + ".html"))).digest("hex");
// Each dependency the bundle holds, at the version installed in node_modules (bun install --frozen-lockfile).
const packages = names.map((pin) => ({ name: pin, version: installed(pin).version, license: installed(pin).license }));
const manifest = { bun: Bun.version, bundle, sources: Object.fromEntries(sources.map((path) => [path, sha(path)])), ...(names.length ? { packages } : {}) };
writeFileSync(join(out, name + ".sources.json"), JSON.stringify(manifest, null, 2) + "\n");
