import { expect, test } from "bun:test";
import { ACCEPT, TOKEN_KEY } from "../src/web_bridge";
import { applyPageWords } from "../src/host_bridge";
import { chooseSparkBridge, SparkWebBridge } from "../src/spark_web_bridge";
import { McpAppBridge } from "../src/mcp_app_bridge";

const TOKEN = "t".repeat(43);
const SHOWN = { content: [{ type: "text", text: "the envelope" }], structuredContent: { status: "ok" }, isError: false };

// A fake top-level window of `python -m spark_mcp --web`: its address, history, session storage and a fetch that answers from `answer`.
function fakeWindow(hash = "#" + TOKEN, search = "", answer: (body: any) => { status: number; json?: unknown } | Error = () => ({ status: 200, json: { jsonrpc: "2.0", id: 1, result: SHOWN } })) {
  const posts: Array<{ url: string; init: any; body: any }> = [];
  const replaced: string[] = [];
  const stored = new Map<string, string>();
  const win: any = {
    location: { hash, search, pathname: "/" },
    history: { replaceState: (_d: unknown, _u: string, url: string) => void replaced.push(url) },
    sessionStorage: { getItem: (key: string) => stored.get(key) ?? null, setItem: (key: string, value: string) => void stored.set(key, value) },
    fetch: async (url: string, init: any) => {
      const body = init.body ? JSON.parse(init.body) : null; // a GET has no body
      posts.push({ url, init, body });
      const said = answer(body);
      if (said instanceof Error) throw said;
      return { ok: said.status >= 200 && said.status < 300, status: said.status, json: async () => said.json };
    },
    addEventListener: () => {},
  };
  win.parent = win; // a top-level window is its own parent
  return { win, posts, replaced, stored };
}

async function connected(search = "") {
  const f = fakeWindow("#" + TOKEN, search);
  const bridge = new SparkWebBridge(f.win);
  const inputs: any[] = [];
  const results: any[] = [];
  bridge.onToolInput((args) => inputs.push(args));
  bridge.onToolResult((result) => results.push(result));
  await bridge.connect();
  return { ...f, bridge, inputs, results };
}

// P1980: `?surface=` runs nothing here. The page asks its journey to open show-layout on that surface, the way the Home button does, so a
// reload shows the sheet's note, the next steps and a refusal's words as the journey draws them.
test("connect keeps the fragment's token in session storage, clears the fragment and says that the journey opens show-layout on the surface", async () => {
  const f = fakeWindow("#" + TOKEN, "?surface=perfboard");
  const bridge = new SparkWebBridge(f.win);
  const inputs: any[] = [];
  const results: any[] = [];
  bridge.onToolInput((args) => inputs.push(args));
  bridge.onToolResult((result) => results.push(result));
  expect(await bridge.connect()).toEqual({ board: false, open: { tool: "show-layout", values: { surface: "perfboard" } } });
  expect(f.stored.get(TOKEN_KEY)).toBe(TOKEN);
  expect(f.replaced).toEqual(["/?surface=perfboard"]);
  expect([f.posts, inputs, results]).toEqual([[], [], []]);
});

test("with no surface in the query the bridge opens no board, so the page opens the journey (P1688)", async () => {
  const f = fakeWindow("#" + TOKEN, "");
  const bridge = new SparkWebBridge(f.win);
  const inputs: any[] = [];
  bridge.onToolInput((args) => inputs.push(args));
  expect(await bridge.connect()).toEqual({ board: false });
  expect([inputs, f.posts, f.replaced]).toEqual([[], [], ["/"]]);
  expect(bridge.hostCan("serverTools")).toBe(true);
});

test("listTools is one tools/list POST, and a refused one throws", async () => {
  const listed = [{ name: "show-flow" }];
  const f = fakeWindow("#" + TOKEN, "", (body) => (body.method === "tools/list" ? { status: 200, json: { result: { tools: listed } } } : { status: 401 }));
  const bridge = new SparkWebBridge(f.win);
  await bridge.connect();
  expect(await bridge.listTools()).toEqual(listed);
  expect(f.posts.map((post) => [post.body.method, post.init.headers.Authorization])).toEqual([["tools/list", "Bearer " + TOKEN]]);
  const refused = fakeWindow("#" + TOKEN, "", () => ({ status: 401 }));
  const other = new SparkWebBridge(refused.win);
  await other.connect();
  await expect(other.listTools()).rejects.toThrow("401");
});

test("progress is one GET of /progress with the bearer and no body, and a refused one throws (P1700)", async () => {
  const rows = { state: "running", stages: [{ name: "board", status: "ok" }] };
  const f = fakeWindow("#" + TOKEN, "", () => ({ status: 200, json: rows }));
  const bridge = new SparkWebBridge(f.win);
  await bridge.connect();
  expect(await bridge.progress()).toEqual(rows);
  expect(f.posts.map((post) => [post.url, post.init.method, post.init.headers.Authorization, post.init.body])).toEqual([["/progress", "GET", "Bearer " + TOKEN, undefined]]);
  const refused = new SparkWebBridge(fakeWindow("#" + TOKEN, "", () => ({ status: 401 })).win);
  await refused.connect();
  await expect(refused.progress()).rejects.toThrow("401");
});

test("each call is one POST with the bearer, the transport's Accept and no MCP-Protocol-Version header", async () => {
  const c = await connected("?surface=breadboard");
  await c.bridge.callTool("show-layout", { project: "", surface: "breadboard" });
  const headers = c.posts[0].init.headers;
  expect(c.posts[0].init.method).toBe("POST");
  expect(Object.keys(headers).sort()).toEqual(["Accept", "Authorization", "Content-Type"]);
  expect(headers.Accept).toBe("application/json, text/event-stream");
  expect(ACCEPT).toBe("application/json, text/event-stream");
  expect(headers.Authorization).toBe("Bearer " + TOKEN);
  expect(headers["Content-Type"]).toBe("application/json");
  expect(JSON.stringify(c.posts[0].init)).not.toContain("Protocol-Version");
});

test("a reload has no fragment and reads the token from session storage", async () => {
  const f = fakeWindow("", "?surface=breadboard");
  f.stored.set(TOKEN_KEY, TOKEN);
  const bridge = new SparkWebBridge(f.win);
  await bridge.connect();
  await bridge.callTool("show-layout", { project: "" });
  expect(f.replaced).toEqual([]);
  expect(f.posts[0].init.headers.Authorization).toBe("Bearer " + TOKEN);
});

test("with no token anywhere connect fails and nothing is fetched", async () => {
  const f = fakeWindow("");
  const bridge = new SparkWebBridge(f.win);
  expect(bridge.hostCan("serverTools")).toBe(false);
  await expect(bridge.connect()).rejects.toThrow();
  expect(f.posts).toEqual([]);
  expect(await bridge.callTool("show-layout", { project: "" })).toEqual({ answered: false, refusal: "not connected" });
});

test("server tools are there once connected, and only server tools", async () => {
  const c = await connected();
  expect(c.bridge.hostCan("serverTools")).toBe(true);
  expect(c.bridge.hostCan("message")).toBe(false);
});

test("a refused request, a JSON-RPC error and a fetch that throws are refusals; a tool's own error is an answer", async () => {
  const cases: Array<[(body: any) => { status: number; json?: unknown } | Error, boolean]> = [
    [() => ({ status: 401 }), false],
    [() => ({ status: 200, json: { jsonrpc: "2.0", id: 2, error: { code: -32602, message: "bad" } } }), false],
    [() => new Error("offline"), false],
    [() => ({ status: 200, json: { jsonrpc: "2.0", id: 2, result: { isError: true, structuredContent: { status: "could-not-run" } } } }), true],
  ];
  for (const [answer, answered] of cases) {
    const f = fakeWindow("#" + TOKEN, "", (body) => (body.params.name === "show-layout" ? { status: 200, json: { result: SHOWN } } : answer(body)));
    const bridge = new SparkWebBridge(f.win);
    const errors: Error[] = [];
    bridge.onError = (e) => errors.push(e);
    await bridge.connect();
    const call = await bridge.callTool("edit-layout", { project: "" });
    expect(call.answered).toBe(answered);
    if (call.answered) expect(call.result.isError).toBe(true);
    else expect(errors.length).toBe(1);
  }
});

test("a surface in the query asks nothing of the server, so a refusal is the journey's to show, not the connect's", async () => {
  const f = fakeWindow("#" + TOKEN, "?surface=breadboard", () => ({ status: 401 }));
  await new SparkWebBridge(f.win).connect();
  expect(f.posts).toEqual([]);
});

test("the context and the size go nowhere in a browser", async () => {
  const c = await connected("?surface=breadboard");
  expect(await c.bridge.updateContext("Picked: R1")).toBe(false);
  c.bridge.reportSize();
  expect(c.posts.length).toBe(0);
});

test("chooseBridge gives a top-level window the WebBridge and a frame the McpAppBridge", () => {
  const top = fakeWindow().win;
  expect(chooseSparkBridge(top)).toBeInstanceOf(SparkWebBridge);
  const frame = { ...fakeWindow().win, parent: { postMessage: () => {} } };
  expect(chooseSparkBridge(frame)).toBeInstanceOf(McpAppBridge);
});

test("only Claude Desktop's bridge has Tell Claude's sendMessage, so the browser's page hides the button", () => {
  expect(chooseSparkBridge(fakeWindow().win).sendMessage).toBeUndefined();
  const frame = { ...fakeWindow().win, parent: { postMessage: () => {} } };
  expect(typeof chooseSparkBridge(frame).sendMessage).toBe("function");
});

// P1730: the page's words are applied where Python's mark says the host is a page; the App keeps the text it has.
function fakeDocument(host?: string) {
  const note = { textContent: "the App's words", dataset: { onPage: "the page's words" } as Record<string, string> };
  const journey = { textContent: "", dataset: { scenarioNoneFound: "the App's row", scenarioNoneFoundOnPage: "the page's row", other: "x" } as Record<string, string> };
  const classes: string[] = [];
  return { note, journey, classes, doc: { body: { dataset: host ? { host } : {}, classList: { add: (name: string) => classes.push(name) } }, querySelectorAll: () => [note, journey] } as any };
}

test("a body marked as a page gets the page's words in each data-on-page element", () => {
  const { note, classes, doc } = fakeDocument("page");
  applyPageWords(doc);
  expect(note.textContent).toBe("the page's words");
  expect(classes).toEqual(["web-page"]); // P1967: the style rule of the page keys on it
});

test("a body marked as a page gets each data-<key>-on-page in the place of data-<key>, and no other key changes (P1791)", () => {
  const { journey, doc } = fakeDocument("page");
  applyPageWords(doc);
  expect(journey.dataset).toEqual({ scenarioNoneFound: "the page's row", scenarioNoneFoundOnPage: "the page's row", other: "x" });
  expect(journey.textContent).toBe("");
});

test("a body with no mark, the App's, keeps its words", () => {
  const { note, journey, doc } = fakeDocument();
  applyPageWords(doc);
  expect(note.textContent).toBe("the App's words");
  expect(journey.dataset.scenarioNoneFound).toBe("the App's row");
});
