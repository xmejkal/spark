export interface Mounted {
  svg: SVGSVGElement;
  parts: Map<string, SVGGElement>;
  steps: Map<number, SVGGElement[]>;
}

// Parse the SVG text (never innerHTML), put it in root, return its groups.
export function mount(root: HTMLElement, svgText: string): Mounted {
  const doc = new DOMParser().parseFromString(svgText, "image/svg+xml");
  const svg = document.importNode(doc.documentElement, true) as unknown as SVGSVGElement;
  root.replaceChildren(svg);
  const parts = new Map<string, SVGGElement>();
  const steps = new Map<number, SVGGElement[]>();
  for (const g of svg.querySelectorAll<SVGGElement>("g[data-part]")) {
    parts.set(g.dataset.part as string, g);
  }
  for (const g of svg.querySelectorAll<SVGGElement>("g[data-step]")) {
    const n = Number(g.dataset.step);
    steps.set(n, [...(steps.get(n) ?? []), g]);
  }
  return { svg, parts, steps };
}
