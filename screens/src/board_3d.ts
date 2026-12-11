// The numbers of the 3D view (P1889): a breadboard scene in mm, with no DOM and no three. Python keeps every position; this only turns
// the scene's px into mm. Nothing that a check, a case or a record reads comes from here.
import { type Scene, SceneError } from "./scene";

// The scene's unit, 96 px to the inch (scripts/spark/breadboard/part_shape.py PX_PER_MM; tests/test_screens_contract.py keeps them equal).
export const PX_PER_MM = 96 / 25.4;
// temporary: P1892 #2709 (the breadboard's true size): Pololu's 400 point board, research/f-realism.md.
export const BOARD_THICKNESS_MM = 8.3;
// temporary: P1891 #2708 (the wire routes): the scene holds no route in 3D, so each jumper arches this high over the board.
export const WIRE_RISE_MM = 6;
// temporary: P1891 #2708: assumed, 1.4 mm insulation (research/f-realism.md).
export const WIRE_RADIUS_MM = 0.7;

export interface Wire3d {
  step: number;
  from: [number, number]; // mm from the board's corner, along the sheet's x and y
  to: [number, number];
  colour: string | null;
}
export interface Board3d {
  size: [number, number]; // temporary: P1891 #2708 (the outline): the scene's view_box, with the picture's white margin
  origin: [number, number]; // px, the view_box's corner
  wires: Wire3d[];
}

// shortcut: a wire's colour is read from its end dot on the sheet (svg_diagram.py `_jumper`); upgrade when #2708 adds joins[].color.
const coloursOf = (svg: string): Map<number, string> =>
  new Map([...svg.matchAll(/<g class="wire" data-step="(\d+)">.*?<circle [^>]*fill="([^"]+)"/g)].map((m) => [Number(m[1]), m[2]]));

// The board that the 3D view draws, or null for a scene that it does not draw: not a breadboard, or no view_box, holes or picture.
export function board3dOf(scene: Scene): Board3d | null {
  if (scene.surface.kind !== "breadboard" || !scene.view_box || !scene.holes || !scene.svg) return null;
  const [x, y, w, h] = scene.view_box;
  const at = new Map(scene.holes.map((hole) => [hole.name, hole.at]));
  const mm = (name: string): [number, number] => {
    const place = at.get(name);
    if (!place) throw new SceneError(`The scene's join names hole ${name}, which its holes do not hold.`);
    return [(place[0] - x) / PX_PER_MM, (place[1] - y) / PX_PER_MM];
  };
  const colours = coloursOf(scene.svg);
  const wires = (scene.joins ?? []).map((join) => ({
    step: join.step,
    from: mm(join.holes[0]),
    to: mm(join.holes[1]),
    colour: colours.get(join.step) ?? null,
  }));
  return { size: [w / PX_PER_MM, h / PX_PER_MM], origin: [x, y], wires };
}
