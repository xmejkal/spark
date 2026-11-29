// bun screens/build_app.ts: bundle src/app.ts and write ONE file, dist/app.html, with the script inline.
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";

const here = dirname(new URL(import.meta.url).pathname);
const built = await Bun.build({ entrypoints: [join(here, "src/app.ts")], target: "browser" });
if (!built.success) {
  console.error(built.logs.join("\n"));
  process.exit(1);
}
// A "</script" inside the code would end the tag.
const code = (await built.outputs[0].text()).replace(/<\/script/gi, "<\\/script");
const shell = readFileSync(join(here, "shells/app.html"), "utf8");
mkdirSync(join(here, "dist"), { recursive: true });
writeFileSync(join(here, "dist/app.html"), shell.replace("<!--APP_SCRIPT-->", () => "<script>\n" + code + "\n</script>"));
