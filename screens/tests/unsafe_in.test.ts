import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { SVG_NAMESPACE } from "../src/svg_vocabulary";
import { type Node_, unsafeIn } from "../src/safe_svg";

// The App holds the host's channel, so it draws only spark's own SVG vocabulary (D2 on #2139). bun has no DOM, so a small reader turns
// the picture's text into the nodes unsafeIn reads: element names, the default namespace that each xmlns sets, attributes, children.
function read(text: string): Node_ {
  const root: Node_ = { localName: "#root", namespaceURI: null, attributes: [], children: [] };
  const stack: Array<{ node: Node_; ns: string | null }> = [{ node: root, ns: null }];
  for (const m of text.matchAll(/<(\/?)([A-Za-z][\w:-]*)((?:\s+[^\s=>/]+\s*=\s*(?:"[^"]*"|'[^']*'))*)\s*(\/?)>/g)) {
    const [, closing, name, rest, selfClosing] = m;
    if (closing) {
      stack.pop();
      continue;
    }
    const attributes = [...rest.matchAll(/([^\s=>/]+)\s*=\s*(?:"([^"]*)"|'([^']*)')/g)].map((a) => ({ name: a[1], value: a[2] ?? a[3] }));
    const parent = stack[stack.length - 1];
    const ns = attributes.find((a) => a.name === "xmlns")?.value ?? parent.ns;
    const node: Node_ = { localName: name.includes(":") ? name.split(":")[1] : name, namespaceURI: ns, attributes, children: [] };
    (parent.node.children as Node_[]).push(node);
    if (!selfClosing) stack.push({ node, ns });
  }
  return root.children[0];
}
const svg = (inner: string, attrs = "") => read(`<svg xmlns="${SVG_NAMESPACE}" viewBox="0 0 1 1"${attrs}><g data-part="R1">${inner}</g></svg>`);

describe("spark's own pictures pass", () => {
  const fixtures: Array<[string, (d: any) => string]> = [
    ["button-light-xiao.scene.json", (d) => d.data.svg],
    ["button-light.scene.json", (d) => d.data.svg],
    ["button-light.perfboard.scene.json", (d) => d.data.svg],
    ["edit-layout-preview.answer.json", (d) => d.data.scene.svg],
  ];
  for (const [name, svgOf] of fixtures) {
    test(name, () => {
      const text = svgOf(JSON.parse(readFileSync(join(import.meta.dir, "fixtures", name), "utf8")));
      expect(text.startsWith("<svg ")).toBe(true);
      expect(unsafeIn(read(text))).toBe(false);
    });
  }
  test("a plain shape with spark's data keys, a gradient, a link inside the picture and an embedded photo", () => {
    expect(unsafeIn(svg('<rect class="part" data-step="2" x="1"/><text x="1">R1</text>'))).toBe(false);
    expect(unsafeIn(svg("<use/>"))).toBe(true); // spark draws no `use`
    expect(unsafeIn(svg('<defs><radialGradient id="g1" cx="0.4"><stop offset="0" stop-color="#fff"/></radialGradient></defs><circle fill="url(#g1)"/>'))).toBe(false);
    expect(unsafeIn(svg('<image href="data:image/jpeg;base64,/9j/4AAQ" x="0"/>'))).toBe(false);
    expect(unsafeIn(svg('<image href="#photo"/>'))).toBe(false);
  });
});

describe("what the refuter posted from the first guard is refused", () => {
  test("a script, a foreignObject, at any depth", () => {
    expect(unsafeIn(svg("<script>parent.postMessage(1,'*')</script>"))).toBe(true);
    expect(unsafeIn(svg("<foreignObject><div/></foreignObject>"))).toBe(true);
    expect(unsafeIn(svg("<g><g><SCRIPT/></g></g>"))).toBe(true);
  });
  test("an event attribute, on any element, in any case", () => {
    expect(unsafeIn(svg('<image onerror="parent.postMessage(1,\'*\')"/>'))).toBe(true);
    expect(unsafeIn(svg('<rect onClick="x"/>'))).toBe(true);
    expect(unsafeIn(read(`<svg xmlns="${SVG_NAMESPACE}" onload="x"></svg>`))).toBe(true);
  });
  test("a javascript: link, with its disguises, in an attribute of any name", () => {
    expect(unsafeIn(svg('<a href="javascript:alert(1)"/>'))).toBe(true);
    expect(unsafeIn(svg('<image xlink:href=" JaVa\tScript:alert(1)"/>'))).toBe(true);
    expect(unsafeIn(svg('<rect fill="javascript:x"/>'))).toBe(true);
  });
  test("an animation that sets an event attribute", () => {
    expect(unsafeIn(svg('<set attributeName="onmouseover" to="x"/>'))).toBe(true);
  });
});

describe("the two bypasses of the first guard are refused", () => {
  test("an XHTML iframe in the svg, with a srcdoc or a javascript: src, no foreignObject", () => {
    const srcdoc = read(`<svg xmlns="${SVG_NAMESPACE}"><iframe xmlns="http://www.w3.org/1999/xhtml" srcdoc="&lt;script&gt;x&lt;/script&gt;"/></svg>`);
    const src = read(`<svg xmlns="${SVG_NAMESPACE}"><iframe xmlns="http://www.w3.org/1999/xhtml" src="javascript:x"/></svg>`);
    expect(unsafeIn(srcdoc)).toBe(true);
    expect(unsafeIn(src)).toBe(true);
    expect(unsafeIn(svg('<iframe src="x"/>'))).toBe(true); // an iframe in the SVG namespace is not in the list either
  });
  test("a link whose animation sets its href to javascript:", () => {
    expect(unsafeIn(svg('<a href="#"><animate attributeName="href" values="javascript:x" fill="freeze"/></a>'))).toBe(true);
    expect(unsafeIn(svg('<g><animate attributeName="href" values="javascript:x"/></g>'))).toBe(true);
  });
  test("an element of another namespace, even with a name in the list", () => {
    expect(unsafeIn(read('<svg xmlns="http://www.w3.org/1999/xhtml"></svg>'))).toBe(true);
    expect(unsafeIn(read(`<svg xmlns="${SVG_NAMESPACE}"><rect xmlns="http://www.w3.org/1999/xhtml"/></svg>`))).toBe(true);
  });
});

test("the namespace is checked on its own, whatever the attributes say", () => {
  const rect = (namespaceURI: string | null): Node_ => ({ localName: "rect", namespaceURI, attributes: [], children: [] });
  expect(unsafeIn(rect(SVG_NAMESPACE))).toBe(false);
  expect(unsafeIn(rect("http://www.w3.org/1999/xhtml"))).toBe(true);
  expect(unsafeIn(rect(null))).toBe(true);
  expect(unsafeIn({ ...rect(SVG_NAMESPACE), children: [rect(null)] })).toBe(true);
});

describe("the allow-list refuses what spark never writes", () => {
  test("a style, a web address, an svg image, a url() that loads a file, an unknown attribute", () => {
    expect(unsafeIn(svg('<rect style="fill:url(http://x/a)"/>'))).toBe(true);
    expect(unsafeIn(svg('<image href="http://x/a.png"/>'))).toBe(true);
    expect(unsafeIn(svg('<image href="data:image/svg+xml;base64,PHN2Zz4="/>'))).toBe(true);
    expect(unsafeIn(svg('<rect fill="url(http://x/a)"/>'))).toBe(true);
    expect(unsafeIn(svg('<rect fill="url(data:x)"/>'))).toBe(true);
    expect(unsafeIn(svg('<rect fill="u\\72 l(http://x/a)"/>'))).toBe(true); // a CSS escape of url(
    expect(unsafeIn(svg('<rect fill="a\\b"/>'))).toBe(true); // any backslash
    expect(unsafeIn(svg('<rect srcdoc="x"/>'))).toBe(true);
    expect(unsafeIn(svg('<rect constructor="x"/>'))).toBe(true);
  });
  test("a namespace attribute only with its own address", () => {
    expect(unsafeIn(read(`<svg xmlns="${SVG_NAMESPACE}" xmlns:xlink="http://www.w3.org/1999/xlink"></svg>`))).toBe(false);
    expect(unsafeIn(read(`<svg xmlns="${SVG_NAMESPACE}" xmlns:xlink="http://evil/x"></svg>`))).toBe(true);
  });
});

describe("P1689: the pictures make-picture gave for the needs page pass", () => {
  const fixture = JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "p1689", "p934-epaper.json"), "utf8"));
  for (const name of ["picture-firebeetle", "picture-epaper"]) {
    test(name, () => {
      expect(fixture[name].data.svg.startsWith("<svg ")).toBe(true);
      expect(unsafeIn(read(fixture[name].data.svg))).toBe(false);
    });
  }
});
