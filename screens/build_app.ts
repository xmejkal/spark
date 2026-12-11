// bun screens/build_app.ts [outdir]: bundle src/app.ts into ONE file, app/viewer.html, with the script inline, and write
// app/viewer.sources.json: the bun version, the sha256 of each source and of the bundle, so a check can tell a stale bundle without bun.
// With an outdir, both files go there (the test that rebuilds into a temp folder).
import { createHash } from "node:crypto";
import { mkdirSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";

const here = dirname(new URL(import.meta.url).pathname);
const out = resolve(process.argv[2] ?? join(here, "app"));
process.chdir(here); // the bundle names each source by its path from the cwd, so the bytes must not depend on it
const sha = (path: string): string => createHash("sha256").update(readFileSync(join(here, path))).digest("hex");

const built = await Bun.build({ entrypoints: [join(here, "src/app.ts")], target: "browser", minify: true }); // minified: three fits P1887's 1.5 MB
if (!built.success) {
  console.error(built.logs.join("\n"));
  process.exit(1);
}
// The notice of each bundled package (MIT asks for it in every copy), written here so it does not depend on what the minifier keeps.
const installed = (name: string) => JSON.parse(readFileSync(join(here, "node_modules", name, "package.json"), "utf8"));
const pins: Record<string, string> = JSON.parse(readFileSync(join(here, "package.json"), "utf8")).dependencies;
const names = Object.keys(pins).sort();
const notices = names.map((name) => `/*! ${name} ${installed(name).version}, ${installed(name).license} License:\n${readFileSync(join(here, "node_modules", name, "LICENSE"), "utf8").replace(/\*\//g, "* /")}*/\n`);
// A "</script" inside the code would end the tag.
const code = (notices.join("") + (await built.outputs[0].text())).replace(/<\/script/gi, "<\\/script");
const shell = readFileSync(join(here, "shells/app.html"), "utf8");
// The one stylesheet of both shells (the dev page links it), and the published page's station line (P1732), the one file that both draw it from.
const css = readFileSync(join(here, "shells/viewer.css"), "utf8") + readFileSync(join(here, "../scripts/spark/flow/stations.css"), "utf8");
mkdirSync(out, { recursive: true });
// The second layer under the viewer's SVG allow-list (P1575): a CSP in the page itself. The host's own default (MCP Apps 2026-01-26) is
// default-src 'none', script-src 'self' 'unsafe-inline' and frame-src 'none'; a meta adds to it (the strictest of both holds), and its
// script-src admits this one inline script by its hash, so no inline handler and no javascript: URL runs, whatever a picture holds.
// connect-src 'self' lets the page of `python -m spark_mcp --web` (P1687) fetch its own /mcp; in Claude Desktop the host's CSP still holds.
const script = "\n" + code + "\n";
const hash = createHash("sha256").update(script).digest("base64");
const csp = `default-src 'none'; script-src 'sha256-${hash}'; style-src 'unsafe-inline'; img-src data:; connect-src 'self'; frame-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'`;
writeFileSync(
  join(out, "viewer.html"),
  shell
    .replace("<!--APP_CSP-->", () => `<meta http-equiv="Content-Security-Policy" content="${csp}">`)
    .replace("<!--APP_STYLE-->", () => "<style>\n" + css + "</style>")
    .replace("<!--APP_SCRIPT-->", () => "<script>" + script + "</script>"),
);

const sources = [...readdirSync(join(here, "src")).sort().map((name) => "src/" + name), "shells/app.html", "shells/viewer.css", "../scripts/spark/flow/stations.css", "build_app.ts", "package.json", "bun.lock"];
const bundle = createHash("sha256").update(readFileSync(join(out, "viewer.html"))).digest("hex");
// Each dependency the bundle holds, at the version installed in node_modules (bun install --frozen-lockfile).
const packages = names.map((name) => ({ name, version: installed(name).version, license: installed(name).license }));
const manifest = { bun: Bun.version, bundle, sources: Object.fromEntries(sources.map((path) => [path, sha(path)])), packages };
writeFileSync(join(out, "viewer.sources.json"), JSON.stringify(manifest, null, 2) + "\n");
