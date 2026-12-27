/**
 * circuit.json -> Netlist.
 *
 * The only place connectivity is derived. Circuit JSON already carries a precomputed net id on
 * every source port, and `circuit-json-to-connectivity-map` is the supported way to read it —
 * re-deriving nets by walking traces would be a second implementation that can disagree with the
 * first, which is exactly the class of bug this tool exists to prevent.
 */

import { getSourcePortConnectivityMapFromCircuitJson } from "circuit-json-to-connectivity-map";

import { ConversionFailed, type Component, type Net, type Netlist, type Pin, type Problem } from "./types";

export interface NetlistResult {
  netlist: Netlist;
  /** Non-fatal observations: a design warning, a port with no name, an isolated pin. */
  problems: Problem[];
}

export function buildNetlist(circuitJson: any[]): NetlistResult {
  const problems: Problem[] = [];

  const components = readComponents(circuitJson, problems);
  const portOwner = indexPortsByComponent(components);
  const nets = readNets(circuitJson, portOwner, problems);

  carryOverDesignWarnings(circuitJson, problems);

  return { netlist: { components, nets }, problems };
}

/**
 * A netlist already written as JSON (P484), in place of one read from a circuit.json: the spark spine writes one for a
 * board-only build, the board and its own LED and button, which has no circuit. Only its two lists are checked here;
 * the emitter and the validator judge the rest, as they do a netlist from a circuit.
 */
export function readNetlist(json: any): Netlist {
  if (!Array.isArray(json?.components) || !Array.isArray(json?.nets)) {
    throw new ConversionFailed([{ message: "the netlist file needs a components list and a nets list" }]);
  }
  return { components: json.components, nets: json.nets };
}

/**
 * `base` with `added`'s parts and nets (P792): the spark spine adds a stand-in board's own LED and button to a full
 * build's circuit. An added component of type "board" is the base component of the same name, so its nets reach the
 * circuit's board; any other added component must be new, because the emitter names a Wokwi part by the component's
 * name lowercased, and two of one name would wire one part as the other.
 */
export function addNetlist(base: Netlist, added: Netlist): Netlist {
  const problems: Problem[] = [];
  const idOf = new Map<string, string>();
  const components = [...base.components];
  for (const component of added.components) {
    if (component.type === "board") {
      const same = base.components.find((each) => each.name === component.name);
      if (same) idOf.set(component.id, same.id);
      else problems.push({ message: "the added netlist names a board that the design does not hold", context: { component: component.name } });
      continue;
    }
    const clash = base.components.find((each) => each.id === component.id || each.name.toLowerCase() === component.name.toLowerCase());
    if (clash) {
      problems.push({ message: "the added netlist names a component the design already holds", context: { component: component.name } });
      continue;
    }
    idOf.set(component.id, component.id);
    components.push(component);
  }
  if (problems.length) throw new ConversionFailed(problems);
  const nets = added.nets.map((net) => ({
    ...net,
    members: net.members.map((member) => ({ ...member, componentId: idOf.get(member.componentId) ?? member.componentId })),
  }));
  return { components, nets: [...base.nets, ...nets] };
}

const elementsOf = (circuitJson: any[], type: string) => circuitJson.filter((element) => element.type === type);

function readComponents(circuitJson: any[], problems: Problem[]): Component[] {
  const ports = elementsOf(circuitJson, "source_port");
  return elementsOf(circuitJson, "source_component").map((sourceComponent: any) => {
    const pins: Pin[] = ports
      .filter((port) => port.source_component_id === sourceComponent.source_component_id)
      .map((port: any) => ({
        name: pinNameOf(port),
        portId: port.source_port_id,
      }));

    if (pins.length === 0) {
      problems.push({
        message: "component has no pins in the design, so nothing can be wired to it",
        context: { component: sourceComponent.name },
      });
    }

    return {
      id: sourceComponent.source_component_id,
      name: sourceComponent.name,
      type: sourceComponent.ftype ?? "unknown",
      pins,
    };
  });
}

/**
 * The name a person would use for a pin.
 *
 * Circuit JSON gives a port a `name` plus `port_hints` — the aliases a designer used, such as
 * "D4" or "SDA" beside a bare "pin5". The most specific hint is the most useful label, and it is
 * what the mapping table will be written against.
 */
function pinNameOf(port: any): string {
  const hints: string[] = port.port_hints ?? [];
  const named = hints.filter((hint) => !/^(pin)?\d+$/.test(hint));
  return named[0] ?? port.name ?? hints[0] ?? port.source_port_id;
}

function indexPortsByComponent(components: Component[]) {
  const owner = new Map<string, { componentId: string; pinName: string }>();
  for (const component of components) {
    for (const pin of component.pins) {
      owner.set(pin.portId, { componentId: component.id, pinName: pin.name });
    }
  }
  return owner;
}

function readNets(
  circuitJson: any[],
  portOwner: Map<string, { componentId: string; pinName: string }>,
  problems: Problem[],
): Net[] {
  const connectivity = getSourcePortConnectivityMapFromCircuitJson(circuitJson);
  const nets: Net[] = [];

  for (const [netId, portIds] of Object.entries(connectivity.netMap ?? {})) {
    const members = (portIds as string[])
      .map((portId) => portOwner.get(portId))
      .filter(Boolean) as { componentId: string; pinName: string }[];

    if (members.length < 2) {
      // A net with one member is a pin connected to nothing: worth saying, not worth failing on,
      // because a spare pin is a legitimate design choice.
      continue;
    }

    nets.push({ id: netId, name: netNameOf(portIds as string[], circuitJson), members });
  }

  return nets.sort((a, b) => a.id.localeCompare(b.id));
}

/** Prefer the designer's own net name ("V33", "GND") over the generated connectivity key. */
function netNameOf(portIds: string[], circuitJson: any[]): string | undefined {
  for (const net of elementsOf(circuitJson, "source_net")) {
    const trace = elementsOf(circuitJson, "source_trace").find(
      (candidate) =>
        candidate.connected_source_net_ids?.includes(net.source_net_id) &&
        candidate.connected_source_port_ids?.some((portId: string) => portIds.includes(portId)),
    );
    if (trace) return net.name;
  }
  return undefined;
}

/**
 * The design's own warnings travel with the netlist.
 *
 * tscircuit reports things like "this trace has no name" or "these pins are underspecified" as
 * elements in circuit.json. They are the board's problems rather than the converter's, but a
 * person regenerating a diagram is exactly the person who should see them.
 */
function carryOverDesignWarnings(circuitJson: any[], problems: Problem[]) {
  const warnings = circuitJson.filter((element) => String(element.type).endsWith("_warning"));
  const counts = new Map<string, number>();
  for (const warning of warnings) {
    counts.set(warning.type, (counts.get(warning.type) ?? 0) + 1);
  }
  for (const [type, count] of counts) {
    problems.push({ message: `the board design reports ${count} x ${type}` });
  }
}
