import { describe, expect, test } from "bun:test";
import { Box3, BoxGeometry, Mesh, MeshStandardMaterial, type Object3D, Vector3 } from "three";
import type { Board3d, Part3d } from "../src/board_3d";
import { arrived, MM_PER_M, modelOf, placeModel } from "../src/model_3d";
import type { OperationRunner, RunResult } from "../src/operation_runner";

// A made-up model, never the PO's: one triangle in metres, as the made-up GLB of tests/made_up_glb.py has its box (17.78 x 4.84 x 22.31 mm). Its origin is the pins' middle, so its z is not centred.
const GLB_BOX = { x: [-0.00889, 0.00889], y: [0, 0.00484], z: [-0.0119, 0.01041] };
function madeUpGlb(): ArrayBuffer {
  const positions = new Float32Array([GLB_BOX.x[0], 0, GLB_BOX.z[0], GLB_BOX.x[1], GLB_BOX.y[1], GLB_BOX.z[0], GLB_BOX.x[1], 0, GLB_BOX.z[1]]);
  const json = JSON.stringify({
    asset: { version: "2.0" }, scene: 0, scenes: [{ nodes: [0] }], nodes: [{ mesh: 0 }], meshes: [{ primitives: [{ attributes: { POSITION: 0 } }] }],
    buffers: [{ byteLength: 36 }], bufferViews: [{ buffer: 0, byteLength: 36 }],
    accessors: [{ bufferView: 0, componentType: 5126, count: 3, type: "VEC3", min: [GLB_BOX.x[0], 0, GLB_BOX.z[0]], max: [GLB_BOX.x[1], GLB_BOX.y[1], GLB_BOX.z[1]] }],
  });
  const text = new TextEncoder().encode(json + " ".repeat((4 - (json.length % 4)) % 4));
  const out = new Uint8Array(12 + 8 + text.length + 8 + 36);
  const view = new DataView(out.buffer);
  view.setUint32(0, 0x46546c67, true); // "glTF"
  view.setUint32(4, 2, true);
  view.setUint32(8, out.length, true);
  view.setUint32(12, text.length, true);
  view.setUint32(16, 0x4e4f534a, true); // "JSON"
  out.set(text, 20);
  view.setUint32(20 + text.length, 36, true);
  view.setUint32(24 + text.length, 0x004e4942, true); // "BIN"
  out.set(new Uint8Array(positions.buffer), 28 + text.length);
  return out.buffer;
}
const base64Of = (bytes: ArrayBuffer): string => btoa(String.fromCharCode(...new Uint8Array(bytes)));

const mmBox = (object: Object3D): Box3 => new Box3().setFromObject(object);
const part = (id: string, sha256 = "a".repeat(64)): Part3d => ({
  id, name: id, pins: [[10, 20], [14, 24]], assumed: false, made: true,
  look: { kind: "stored", partId: "record-" + id, sha256, seat: { turn_deg: 90, lift_mm: 1.5 } },
});
// a runner that answers show-model-base64 with the made-up file and counts its calls
const runnerOf = (answer: () => Promise<RunResult>) => {
  const calls: Record<string, unknown>[] = [];
  return { calls, runner: { run: async (op: string, values: Record<string, unknown>) => (calls.push({ op, ...values }), answer()) } as Pick<OperationRunner, "run"> };
};
const ok = (base64: string): RunResult => ({ ok: true, structured: { data: { base64 } }, text: "" });

describe("placeModel (P2037 PR 2b-2)", () => {
  // a mesh in metres with the made-up file's box: placed in mm, 17.78 wide and 4.84 high
  const mesh = () => new Mesh(new BoxGeometry(0.01778, 0.00484, 0.02231).translate(0, 0.00242, (-0.0119 + 0.01041) / 2));
  const pins: [number, number][] = [[10, 20], [14, 24]]; // the pins' middle is (12, 22)

  test("R1: the model in metres is scaled by 1000: 17.78 mm wide and 4.84 mm high", () => {
    expect(MM_PER_M).toBe(1000);
    const size = mmBox(placeModel(mesh(), pins, { turn_deg: 0, lift_mm: 0 })).getSize(new Vector3());
    expect(size.toArray().map((n) => Number(n.toFixed(2)))).toEqual([17.78, 4.84, 22.31]);
  });

  test("its origin is the pins' middle, and its underside is lifted by the seat's lift", () => {
    const placed = mmBox(placeModel(mesh(), pins, { turn_deg: 0, lift_mm: 1.5 }));
    expect(placed.min.y).toBeCloseTo(1.5, 4);
    expect(placed.min.x + 8.89).toBeCloseTo(12, 4);
    expect(placed.min.z + 11.9).toBeCloseTo(22, 4);
  });

  test("at turn_deg 90 the long side lies along x, and the USB end (the model's -z) goes to +x", () => {
    const placed = mmBox(placeModel(mesh(), pins, { turn_deg: 90, lift_mm: 0 }));
    expect(placed.max.x - placed.min.x).toBeCloseTo(22.31, 4);
    expect(placed.max.z - placed.min.z).toBeCloseTo(17.78, 4);
    // the model's z runs -11.9 to 10.41 from its origin; turned by -90 degrees about y, its x runs -10.41 to 11.9
    expect(placed.min.x).toBeCloseTo(12 - 10.41, 4);
    expect(placed.max.x).toBeCloseTo(12 + 11.9, 4);
  });
});

describe("modelOf (P2037 PR 2b-2)", () => {
  test("it asks the runner once for the two parts of one file, and each part gets a copy with its own materials", async () => {
    const { calls, runner } = runnerOf(async () => ok(base64Of(madeUpGlb())));
    const load = modelOf(runner, "/p");
    const [a, b] = await Promise.all([load(part("one")), load(part("two"))]);
    expect(calls).toEqual([{ op: "show-model-base64", project: "/p", part_id: "record-one" }]); // the look's record id, never the scene's part id
    expect(a).not.toBe(b);
    const materialOf = (object: Object3D): unknown => { let found: unknown; object.traverse((o) => { if (o instanceof Mesh) found = o.material; }); return found; };
    expect(materialOf(a!)).toBeInstanceOf(MeshStandardMaterial);
    expect(materialOf(a!)).not.toBe(materialOf(b!));
    const box = mmBox(a!); // the parsed file, placed: 17.78 mm wide and 4.84 mm high, 1.5 above the face, the long side along x at 90 degrees
    expect([box.max.y - box.min.y, box.min.y].map((n) => Number(n.toFixed(2)))).toEqual([4.84, 1.5]);
    expect(Number((box.max.x - box.min.x).toFixed(2))).toBe(22.31);
  });

  test("a refused run, a run with no base64, a file that does not parse and a runner that throws give null, never a throw", async () => {
    for (const answer of [
      async (): Promise<RunResult> => ({ ok: false, refused: true, finding: null }),
      async (): Promise<RunResult> => ({ ok: true, structured: {}, text: "" }),
      async (): Promise<RunResult> => ok(btoa("not a glb at all")),
      async (): Promise<RunResult> => { throw new Error("bridge gone"); },
    ]) {
      expect(await modelOf(runnerOf(answer).runner, "/p")(part("one"))).toBeNull();
    }
  });

  test("a part with no stored look gives null, and a failed ask is asked again at the next ask", async () => {
    let good = false;
    const { calls, runner } = runnerOf(async () => (good ? ok(base64Of(madeUpGlb())) : { ok: false, refused: true, finding: null }));
    const load = modelOf(runner, "/p");
    expect(await load({ ...part("one"), look: null })).toBeNull();
    expect(calls.length).toBe(0);
    expect(await load(part("one"))).toBeNull();
    good = true;
    expect(await load(part("one"))).not.toBeNull();
    expect(calls.length).toBe(2);
  });
});

describe("arrived (P2037 PR 2b-2): what a late model changes", () => {
  const built = {};
  const board = (): Board3d => ({ size: [1, 1], origin: [0, 0], thickness: null, outline: null, notes: [], flatNote: null, parts: [{ ...part("one"), look: null }, { ...part("two"), look: null }] });

  test("a board that was rebuilt or cleared meanwhile drops the model", () => {
    expect(arrived({ board: {}, shaped: [], board3d: board() }, built, part("one"))).toBeNull();
    expect(arrived({ board: null, shaped: [], board3d: null }, built, part("one"))).toBeNull();
  });

  test("on the shown board the part leaves the plate's picture (joins shaped, once) and gets its look in the pick's board; the others stay", () => {
    const now = { board: built, shaped: ["R1"], board3d: board() };
    const next = arrived(now, built, part("one"))!;
    expect(next.shaped).toEqual(["R1", "one"]);
    expect(next.board3d!.parts.map((one) => one.look?.kind ?? null)).toEqual(["stored", null]);
    expect(arrived({ ...now, shaped: next.shaped }, built, part("one"))!.shaped).toEqual(["R1", "one"]);
    expect(now.shaped).toEqual(["R1"]); // nothing is changed in place
  });
});
