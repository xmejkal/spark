// The App shell: the host's tool-result carries the whole show-layout, edit-layout (or its undo or redo) or edit-layout-preview envelope as structuredContent. The
// App draws it with the one walk of screen.ts (a move's preview, P1504, opens on the last step with its marks; an unkept one says Preview and keeps its strip on every step, P1594), or shows the envelope's finding when the call is an error. It calls no tool but show-layout, to ask
// whether a scene it drew is still current (SceneRevalidator, P1579, with `seen`, while the view shows). Its runner (McpHostRunner, P1575) is
// also for the kept-board toggle (P1592) and Keep this move (P1577), which runs edit-layout, available only when the host announced serverTools. It tells
// Claude a pick of a part (ui/update-model-context, through a ContextSink), and nothing else unless the person presses
// Tell Claude; Claude reads the text of the answer.
import { HostContextSink } from "./context_sink";
import { AppDrawer, connectApp } from "./app_draw";
import { notesIn } from "./board_notes";
import { TOLD_META } from "./changes";
import type { HistoryLine } from "./app_draw";
import { applyPageWords } from "./host_bridge";
import { McpHostRunner } from "./operation_runner";
import { SceneRevalidator } from "./revalidator";
import { open, partAt3d, redraw3d, refuse } from "./screen";
import { pictureOfPage } from "./page_picture";
import { BuildView } from "./build_view";
import { CheckView, firmwareBody } from "./check_view";
import { designBody } from "./design_check_view";
import { ImageView } from "./image_view";
import { ScenarioView } from "./scenario_view";
import { DeployView } from "./deploy_view";
import { LookView } from "./look_view";
import { NeedsView } from "./needs_view";
import { DrawerView } from "./drawer_view";
import { ShoppingView } from "./shopping_view";
import { AddSurfaceView } from "./add_surface_view";
import { RequirementsView } from "./requirements_view";
import { FlowView } from "./flow_view";
import { isDeveloper, ToolScreen, type ScreenState, type ToolView } from "./tool_screen";
import { HOME_TOOL, MAKER_MODE, setView } from "./maker_mode";
import { LIST_TOOL, OPEN_TOOL, ProjectsView, readOnChange } from "./projects_view";
import { chooseSparkBridge } from "./spark_web_bridge";
import { isRefusedMove } from "./move_envelope";
import { ADD_OP, NoteMode } from "./note_mode";

// The envelope's findings, in its own order, are what an error shows (AppDrawer, app_draw.ts). The sentences there and below are fallbacks
// only, for a frame that would otherwise be blank: an error result with no finding in it, and a host that never connected.
// The History line (P1629): null in a page that has none (the dev page).
function historyLine(doc: Document): HistoryLine | null {
  const get = <T extends HTMLElement>(id: string) => doc.getElementById(id) as T | null;
  const [line, words, undo, redo, undoWhy, redoWhy] = [get("history"), get("history-words"), get<HTMLButtonElement>("undo"), get<HTMLButtonElement>("redo"), get("undo-why"), get("redo-why")];
  return line && words && undo && redo && undoWhy && redoWhy ? { line, words, undo, redo, undoWhy, redoWhy } : null;
}

// The host (P1687): Claude Desktop's frame, or a browser's page of `python -m spark_mcp --web`. Only a host with Claude has `sendMessage`, so Tell Claude shows only there.
const bridge = chooseSparkBridge(window);
applyPageWords(document); // P1730: the page's words on the `--web` page, the App's words elsewhere
bridge.onError = (e) => console.warn("spark-viewer:", e.message);
let sized = false;
const sink = new HostContextSink(bridge);
let journey: ToolScreen | null = null; // the journey's screen, set by openJourney; a page with no journey has none

// What the App may run: the two reads, the kept model of a part (P2037 PR 2b-2: only the `--web` page serves it; Claude Desktop's host has no such tool and refuses it, so the part lies flat) and the writes the server lists for an App (`APP_WRITES` in servers/mcp/spark_mcp/spark_calls.py; a test keeps both in step). Each of
// them is run only by a press that is the person's yes (Keep, P1577; Undo and Redo, P1629; Save on a note, P2135).
const APP_RUNS = ["edit-layout-preview", "show-layout", "edit-layout", "undo-layout-edit", "redo-layout-edit", "show-model-base64", "add-feedback"];
const runner = new McpHostRunner(bridge, APP_RUNS); // reads the bridge's capabilities when asked: false until connect has the host's answer
// A show-layout App asks again whether its layout is current (P1579): focus, visible and every 30 s. A new scene is drawn on the step the person is at.
const revalidator = new SceneRevalidator(runner, (envelope) => drawer.draw({ structuredContent: envelope }, true), (words, envelope) => drawer.refusal(words, envelope), (envelope) => drawer.still(envelope));
const drawer = new AppDrawer({
  doc: document,
  host: { sink, send: bridge.sendMessage?.bind(bridge), runner },
  revalidator,
  open,
  refuse,
  kept: document.getElementById("kept"),
  keep: document.getElementById("keep") as HTMLButtonElement | null,
  keepNote: document.getElementById("keepnote"),
  history: historyLine(document),
  notes: notesIn(document, bridge),
  onWritten: (envelope) => journey?.took(envelope), // P1980: a write from the board tells the journey's screen its notes and steps
  tell: (text) => sink.tell(text),
  afterDraw: () => {
    // The frame's size: told once after the first render, and again whenever the content changes size.
    if (!sized) {
      sized = true;
      bridge.reportSize(document, () => window.innerWidth);
    }
  },
});
connectApp(bridge, drawer, revalidator);
document.getElementById("keep")?.addEventListener("click", () => void drawer.keep());
document.getElementById("kept")?.addEventListener("click", () => void drawer.switchBoard());
document.getElementById("undo")?.addEventListener("click", () => void drawer.historyStep("undo")); // no Command Z: a keystroke is no press on a button
document.getElementById("redo")?.addEventListener("click", () => void drawer.historyStep("redo"));
const note = new NoteMode({ doc: document, runner, board: () => drawer.shown(), tool: () => journey?.state?.tool.name ?? null, partAt3d, picture: () => pictureOfPage(document, document.getElementById("note-layer")!, redraw3d) }); // P2135: over the board and the journey alike
new MutationObserver(() => note.moved()).observe(document.body, { subtree: true, childList: true, attributeFilter: ["data-view", "data-view3d"] }); // a new step's words, or another screen
revalidator.watch(window, (fn, ms) => void setInterval(fn, ms), document);
// The journey (P1688): a browser's page with no `?surface` opens on show-flow, every served tool a screen drawn from the server's own
// list. Its runner runs only what that list holds; a tool an App draws hands its answer to the drawer, under the journey.
async function openJourney(said: unknown): Promise<void> {
  const root = document.getElementById("journey");
  if (!root || !bridge.listTools || (said as { board?: boolean } | null)?.board !== false) return;
  const tools = await bridge.listTools();
  note.ready(tools.some((tool) => tool.name === ADD_OP)); // spark's own window serves none before a project is open
  const views: Record<string, ToolView> = {};
  const developer = isDeveloper(window.location.search); // the mode is chosen once (P1732): the maker's bar, fallback and home, or the developer's menu and generic form
  root.dataset.mode = developer ? "developer" : "maker";
  const home = tools.some((tool) => tool.name === HOME_TOOL) ? HOME_TOOL : LIST_TOOL; // spark's own window starts with no project
  // The one factory of a ToolScreen (P1689): the journey's screen and any screen a view runs beside it (the needs page's `pickFlow`) are made alike.
  const screenFor = (render: (state: ScreenState) => void): ToolScreen =>
    new ToolScreen({
      runner: new McpHostRunner(bridge, tools.map((tool) => tool.name)),
      tools,
      render,
      views,
      mode: developer ? undefined : MAKER_MODE,
      clear: () => setView(document.body as unknown as Parameters<typeof setView>[0], "journey"),
      draw: (result, values) => {
        setView(document.body as unknown as Parameters<typeof setView>[0], "board");
        const args = { ...values, project: "" }; // P1761: the re-read asks the surface the screen ran (a perfboard stays a perfboard); the server fills in its one project
        revalidator.use(args);
        drawer.use(args);
        drawer.draw(result);
      },
      refused: root.dataset.refused ?? "",
      home,
      isRefused: isRefusedMove,
    });
  if (!developer) views[HOME_TOOL] = new FlowView();
  if (tools.some((tool) => tool.name === OPEN_TOOL)) views[LIST_TOOL] = new ProjectsView();
  views.needs = new NeedsView(screenFor);
  views.drawer = new DrawerView(screenFor); // P1769: the store screen, which the home's "Your drawer" opens
  views["shopping-list"] = new ShoppingView(); // P1901: the parts to get, to print, which the needs page's Shopping list opens
  const build = new BuildView(undefined, bridge.progress ? () => bridge.progress!() : null); // P1700: only a browser's page has /progress
  views["build-board"] = build;
  views.requirements = new RequirementsView();
  views["add-surface"] = new AddSurfaceView(); // P1791: the Perfboard station's press
  views["check-firmware"] = new CheckView("check-firmware", "check", firmwareBody, true); // P1854: the step after an ok check is its green button
  views["check-design"] = new CheckView("check-design", "design", designBody, true); // P1790: the design's rows, and the firmware step beside "again"
  views["run-scenario"] = new ScenarioView();
  views["flash-image"] = new ImageView();
  views.deploy = new DeployView();
  views.look = new LookView();
  let quiet = false; // a read that a change asked for: what is shown stays until the answer is there
  const screen: ToolScreen = screenFor((state) => {
    if (quiet && state.tool.name === home && state.stage !== "answer") return;
    quiet = false;
    screen.viewFor(state.tool.name).paint(document, root, state, screen, tools);
  });
  root.hidden = false;
  journey = screen;
  if (bridge.changes && tools.some((tool) => tool._meta?.[TOLD_META])) void readOnChange(screen, home, bridge.changes, () => (quiet = true));
  const opened = (said as { open?: { tool: string; values: Record<string, unknown> } }).open;
  if (opened) return screen.open(opened.tool, true, opened.values); // P1980: `?surface=` opens the board through the journey, as the Home button does
  // P1700 PR 3: a reload goes back to a build that runs or has ended (the server holds it in memory); with none, or no /progress, the home
  const before = await bridge.progress?.().catch(() => null);
  screen.resume("build-board", build.resume(before ?? null));
}
bridge.connect().then((said) => {
  note.ready();
  return openJourney(said);
}).catch((e: Error) => {
  refuse(document, "Not connected: " + e.message);
  if (!sized) {
    sized = true;
    bridge.reportSize(document, () => window.innerWidth);
  }
});
