// P1873 prototype: a 3D breadboard and perfboard from show-layout's scene. Heights are placeholders.
import * as THREE from "three"
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js"
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js"
const MM = 25.4 / 96
const HEIGHT = { board: 5, TactileButton: 4.3, LedRed5mm: 8.6, R1: 2.4 }
async function picture(svg, box, keep, k = 5) {
  const c = svg.cloneNode(true)
  keep(c)
  c.setAttribute("viewBox", box.join(" ")); c.setAttribute("width", box[2] * k); c.setAttribute("height", box[3] * k)
  c.setAttribute("xmlns", "http://www.w3.org/2000/svg")
  const img = new Image()
  img.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(new XMLSerializer().serializeToString(c))
  await img.decode()
  const cv = document.createElement("canvas"); cv.width = box[2] * k; cv.height = box[3] * k
  cv.getContext("2d").drawImage(img, 0, 0, cv.width, cv.height)
  const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8
  return t
}
const mat = (color, extra = {}) => new THREE.MeshStandardMaterial({ color, roughness: 0.7, ...extra })
function slab(box, top, bottom, side, tex) {
  const g = new THREE.BoxGeometry(box[2] * MM, top - bottom, box[3] * MM)
  const m = [mat(side), mat(side), tex ? mat(0xffffff, { map: tex, transparent: true }) : mat(side), mat(side), mat(side), mat(side)]
  const o = new THREE.Mesh(g, m)
  o.position.set((box[0] + box[2] / 2) * MM, (top + bottom) / 2, (box[1] + box[3] / 2) * MM)
  return o
}
async function build(data, kind, model, style = "staple") {
  const host = document.createElement("div"); host.style.cssText = "position:absolute;left:-9999px;top:0"
  host.innerHTML = data.svg; document.body.appendChild(host)
  const svg = host.querySelector("svg"), vb = data.view_box
  svg.setAttribute("viewBox", vb.join(" ")); svg.setAttribute("width", vb[2]); svg.setAttribute("height", vb[3])
  const root = svg.getBoundingClientRect()
  const group = new THREE.Group()
  const holes = new Map(data.holes.map(h => [h.name, h.at]))
  const xs = data.holes.map(h => h.at[0]), ys = data.holes.map(h => h.at[1])
  const plate = [Math.min(...xs) - 16, Math.min(...ys) - 16, Math.max(...xs) - Math.min(...xs) + 32, Math.max(...ys) - Math.min(...ys) + 32]
  const thick = kind === "breadboard" ? 8.5 : 1.6
  const face = await picture(svg, plate, c => c.querySelectorAll(".wire,.part,.trail,.pill,.part-link,.leader,.label,.caption").forEach(e => e.remove()))
  group.add(slab(plate, 0, -thick, kind === "breadboard" ? 0xe9e6dc : 0x2f6f45, face))
  const dot = new THREE.InstancedMesh(new THREE.CylinderGeometry(0.5, 0.5, 0.1, 10), mat(kind === "breadboard" ? 0x3a3a3a : 0xd9b34a), data.holes.length)
  data.holes.forEach((h, i) => dot.setMatrixAt(i, new THREE.Matrix4().makeTranslation(h.at[0] * MM, 0.04, h.at[1] * MM)))
  group.add(dot)
  for (const part of data.parts) {
    const el = svg.querySelector('.part[data-part="' + part.id + '"]')
    const pins = part.pins.map(p => holes.get(p.hole)).filter(Boolean)
    const r = el.getBoundingClientRect()
    const box = [r.x - root.x + vb[0], r.y - root.y + vb[1], r.width, r.height]
    const lift = part.id === "board" ? (kind === "breadboard" ? 2.5 : 8.5) : 0.8
    if (part.id === "board") {
      // one black strip under each pin row: a header on the breadboard, a female socket on the perfboard
      const dx = Math.max(...pins.map(p => p[0])) - Math.min(...pins.map(p => p[0])), along = dx > 10 ? 0 : 1
      const rows = new Map(); pins.forEach(p => { const k = Math.round(p[1 - along]); rows.set(k, [...(rows.get(k) || []), p]) })
      for (const row of rows.values()) {
        const a = row.map(p => p[along]), lo = Math.min(...a), len = (Math.max(...a) - lo) * MM + 2.54, mid = (lo + Math.max(...a)) / 2 * MM, k = row[0][1 - along] * MM
        const strip = new THREE.Mesh(new THREE.BoxGeometry(along ? 2.4 : len, lift - 0.05, along ? len : 2.4), mat(0x1b1b1b))
        strip.position.set(along ? k : mid, (lift - 0.05) / 2, along ? mid : k); group.add(strip)
      }
    }
    if (part.id === "board" && model) {
      const bytes = Uint8Array.from(atob(model), c => c.charCodeAt(0)).buffer
      const g = await new Promise((ok, no) => new GLTFLoader().parse(bytes, "", ok, no))
      const m = g.scene, size = new THREE.Box3().setFromObject(m).getSize(new THREE.Vector3())
      m.scale.setScalar(22.32 / size.x)
      const usbEnd = holes.get(part.pins.find(p => p.pin === "5V").hole), farEnd = holes.get(part.pins.find(p => p.pin === "D7").hole)
      const wrap = new THREE.Group(); wrap.add(m)
      const c = new THREE.Box3().setFromObject(m).getCenter(new THREE.Vector3()); m.position.sub(new THREE.Vector3(c.x, 0, c.z))
      wrap.rotation.y = -Math.atan2(usbEnd[1] - farEnd[1], usbEnd[0] - farEnd[0])
      const cx = pins.reduce((a, p) => a + p[0], 0) / pins.length, cy = pins.reduce((a, p) => a + p[1], 0) / pins.length
      wrap.position.set(cx * MM, lift, cy * MM); group.add(wrap)
    } else {
      const tex = await picture(svg, box, c => {
        c.querySelectorAll("g,rect,circle,path,line,text,image").forEach(e => {
          const mine = e.closest('.part[data-part="' + part.id + '"]'), holds = e.querySelector('.part[data-part="' + part.id + '"]')
          if (!mine && !holds && !e.closest("defs")) e.remove()
        })
      })
      group.add(slab(box, lift + (HEIGHT[part.id] || 3), lift, 0x8d8d8d, tex))
    }
    for (const p of pins) {
      const leg = new THREE.Mesh(new THREE.BoxGeometry(0.64, lift + 3, 0.64), mat(0xcfcfcf, { metalness: 0.6 }))
      leg.position.set(p[0] * MM, (lift - 3) / 2, p[1] * MM); group.add(leg)
    }
  }
  const colours = [0xd23b3b, 0x2f6fd0, 0x2fa04a, 0xe08a1e, 0x8a4bc0, 0x222222]
  data.joins.forEach((j, i) => {
    const el = svg.querySelectorAll(kind === "breadboard" ? ".wire" : ".trail")[i]
    const own = el && [el, ...el.querySelectorAll("*")].map(e => e.getAttribute("stroke")).find(s => s && s !== "none" && !/^#f|white/i.test(s))
    const colour = own || colours[i % colours.length]
    const at = j.holes.map(h => holes.get(h)).filter(Boolean).map(p => [p[0] * MM, p[1] * MM])
    const v = (x, y, z) => new THREE.Vector3(x, y, z)
    const tube = (pts, r, c, straight, extra) => {
      const path = new THREE.CurvePath()
      if (straight) for (let n = 1; n < pts.length; n++) path.add(new THREE.LineCurve3(pts[n - 1], pts[n]))
      else path.add(new THREE.CatmullRomCurve3(pts, false, "catmullrom", 0.4))
      group.add(new THREE.Mesh(new THREE.TubeGeometry(path, Math.max(120, pts.length * 12), r, 10), mat(c, extra)))
    }
    if (kind === "breadboard" && style === "staple") {
      // solid-core wire, bent to lie on the board: bare ends, insulated run
      const [a, b] = at, y = 0.9 + i * 0.9
      const run = [v(a[0], y, a[1]), v(a[0], y, (a[1] + b[1]) / 2), v(b[0], y, (a[1] + b[1]) / 2), v(b[0], y, b[1])]
      tube(run, 0.6, colour, true)
      for (const p of [a, b]) tube([v(p[0], -2, p[1]), v(p[0], y, p[1])], 0.35, 0xd8d8d8, true, { metalness: 0.7 })
      run.forEach(p => { const k = new THREE.Mesh(new THREE.SphereGeometry(0.6, 10, 10), mat(colour)); k.position.copy(p); group.add(k) })
    } else if (kind === "breadboard") {
      // Dupont jumper: a black housing on each end and a loose wire between them
      const [a, b] = at, top = 13
      for (const p of [a, b]) {
        const h = new THREE.Mesh(new THREE.BoxGeometry(2.4, top, 2.4), mat(0x151515)); h.position.set(p[0], top / 2 + 0.3, p[1]); group.add(h)
      }
      tube([v(a[0], top, a[1]), v(a[0], top + 5 + i * 2, a[1]), v((a[0] + b[0]) / 2, top + 9 + i * 2, (a[1] + b[1]) / 2 + 3), v(b[0], top + 5 + i * 2, b[1]), v(b[0], top, b[1])], 0.7, colour, false)
    } else {
      const y = -thick - 0.45, tin = { metalness: 0.75, roughness: 0.35 }
      const pts = at.map(p => v(p[0], y, p[1]))
      if (style === "bridge") {
        // a trail made of solder alone: one fat bead from pad to pad
        tube(pts, 0.55, 0xc9ccd0, true, tin)
        pts.forEach(p => { const k = new THREE.Mesh(new THREE.SphereGeometry(0.95, 14, 10), mat(0xc9ccd0, tin)); k.scale.y = 0.55; k.position.copy(p); group.add(k) })
      } else tube(pts, 0.3, colour, true)
    }
  })
  if (kind === "perfboard") {
    const used = new Set([...data.parts.flatMap(p => p.pins.map(q => q.hole)), ...data.joins.flatMap(j => [j.holes[0], j.holes[j.holes.length - 1]])])
    const under = new THREE.InstancedMesh(new THREE.CylinderGeometry(0.9, 0.9, 0.08, 16), mat(0xc9a24a, { metalness: 0.6 }), data.holes.length)
    data.holes.forEach((h, n) => under.setMatrixAt(n, new THREE.Matrix4().makeTranslation(h.at[0] * MM, -thick - 0.04, h.at[1] * MM)))
    group.add(under)
    for (const name of used) {
      const p = holes.get(name); if (!p) continue
      // a soldered joint: a concave cone from the pad up the leg
      const profile = [[1.0, 0], [0.62, 0.22], [0.42, 0.55], [0.34, 1.1]].map(([r, h]) => new THREE.Vector2(r, h))
      const joint = new THREE.Mesh(new THREE.LatheGeometry(profile, 18), mat(0xd5d8dc, { metalness: 0.75, roughness: 0.3, side: THREE.DoubleSide }))
      joint.rotation.x = Math.PI; joint.position.set(p[0] * MM, -thick - 0.05, p[1] * MM); group.add(joint)
      const leg = new THREE.Mesh(new THREE.BoxGeometry(0.6, 1.6, 0.6), mat(0xcfcfcf, { metalness: 0.7 })); leg.position.set(p[0] * MM, -thick - 0.9, p[1] * MM); group.add(leg)
    }
  }
  host.remove()
  return group
}
function view(id, group, dir, up, zoom) {
  const box = document.getElementById(id), w = box.clientWidth, h = box.clientHeight
  const r = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true }); r.setSize(w, h); r.setPixelRatio(2); box.appendChild(r.domElement)
  const scene = new THREE.Scene(); scene.background = new THREE.Color(0xf4f4f1)
  scene.add(new THREE.HemisphereLight(0xffffff, 0x777777, 2.3))
  const sun = new THREE.DirectionalLight(0xffffff, 1.3); sun.position.set(40, dir[1] < 0 ? -90 : 90, 60); scene.add(sun)
  scene.add(group.clone())
  const bb = new THREE.Box3().setFromObject(group), c = bb.getCenter(new THREE.Vector3()), size = bb.getSize(new THREE.Vector3()).length()
  const cam = new THREE.PerspectiveCamera(28, w / h, 1, size * 20); if (up) cam.up.set(...up)
  cam.position.copy(c).add(new THREE.Vector3(...dir).normalize().multiplyScalar(size * 1.55))
  if (zoom) { c.set(...zoom.at); cam.position.copy(c).add(new THREE.Vector3(...dir).normalize().multiplyScalar(zoom.far)) }
  const o = new OrbitControls(cam, r.domElement); o.target.copy(c); o.update()
  const draw = () => r.render(scene, cam); o.addEventListener("change", draw); draw()
}
window.ready = (async () => {
  const X = window.XIAO
  view("a", await build(window.BREAD, "breadboard", X, "staple"), [0.25, 0.85, 0.75])
  view("b", await build(window.BREAD, "breadboard", X, "dupont"), [-0.35, 0.65, 0.85])
  const perf = await build(window.PERF, "perfboard", X, "wire")
  view("c", perf, [-0.5, 0.45, 0.75])
  view("d", perf, [0.2, -0.95, 0.5])
  const bridged = await build(window.PERF, "perfboard", X, "bridge")
  view("e", bridged, [0.2, -0.95, 0.5])
  const h = window.PERF.holes.find(h => h.name === "a9").at
  view("f", bridged, [0.4, -0.75, 0.55], null, { at: [h[0] * MM + 3, -2, h[1] * MM + 5], far: 42 })
  return "ok"
})()
window.snap = async (ids, name) => {
  const w = 620, h = 400, cap = 30
  const out = document.createElement("canvas"); out.width = w * 2; out.height = (h + cap) * Math.ceil(ids.length / 2)
  const g = out.getContext("2d"); g.fillStyle = "#fff"; g.fillRect(0, 0, out.width, out.height); g.font = "15px system-ui"
  ids.forEach((id, i) => {
    const x = (i % 2) * w, y = Math.floor(i / 2) * (h + cap)
    g.drawImage(document.querySelector("#" + id + " canvas"), x + 3, y + 3, w - 6, h - 6)
    g.fillStyle = "#111"; g.fillText(document.querySelector("#" + id + " + figcaption").textContent, x + 8, y + h + 18)
  })
  await fetch("/save/" + name, { method: "POST", body: out.toDataURL("image/png") })
  return name
}
