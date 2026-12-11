"""P1887: build the one-file trial and serve it. python3 -I trial.py <dir that holds node_modules/three> [port]
/host.html frames the view in a sandbox under the MCP Apps default CSP (so does /min.html?app);
/min.html alone is the web page (meta CSP only)."""
import base64, hashlib, html, http.server, json, pathlib, shutil, struct, subprocess, sys, zlib

here, work = pathlib.Path(__file__).parent, pathlib.Path(sys.argv[1]).resolve()
HOST_CSP = ("default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; media-src 'self' data:; connect-src 'none'")

def png():
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    rows = b"\0\xff\0\0\xff\xff\0" + b"\0\xff\xff\0\xff\0\0"
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")

def glb(textured):  # one square; own-made
    parts = [struct.pack("<12f", -.5, -.5, 0, .5, -.5, 0, .5, .5, 0, -.5, .5, 0), struct.pack("<8f", 0, 1, 1, 1, 1, 0, 0, 0),
             struct.pack("<6H", 0, 1, 2, 0, 2, 3)] + ([png()] if textured else [])
    views, blob = [], b""
    for p in parts:
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(p)}); blob += p + b"\0" * (-len(p) % 4)
    material = {"doubleSided": True, "pbrMetallicRoughness": {"metallicFactor": 0, "baseColorFactor": [1, .5, 0, 1]}}
    doc = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0}],
           "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "TEXCOORD_0": 1}, "indices": 2, "material": 0}]}],
           "materials": [material], "buffers": [{"byteLength": len(blob)}], "bufferViews": views,
           "accessors": [{"bufferView": 0, "componentType": 5126, "count": 4, "type": "VEC3", "min": [-.5, -.5, 0], "max": [.5, .5, 0]},
                         {"bufferView": 1, "componentType": 5126, "count": 4, "type": "VEC2"},
                         {"bufferView": 2, "componentType": 5123, "count": 6, "type": "SCALAR"}]}
    if textured:
        material["pbrMetallicRoughness"] = {"metallicFactor": 0, "baseColorTexture": {"index": 0}}
        doc |= {"textures": [{"source": 0}], "images": [{"bufferView": 3, "mimeType": "image/png"}]}
    text = json.dumps(doc).encode(); text += b" " * (-len(text) % 4)
    body = struct.pack("<II", len(text), 0x4E4F534A) + text + struct.pack("<II", len(blob), 0x004E4942) + blob
    return struct.pack("<III", 0x46546C67, 2, 12 + len(body)) + body

shutil.copy(here / "trial.js", work / "trial.js")
for name, extra in (("min", ["--minify"]), ("full", [])):
    subprocess.run(["bun", "build", "trial.js", "--target", "browser", *extra, "--outfile", f"{name}.js"], cwd=work, check=True)
    code = (work / f"{name}.js").read_text().replace("</script", "<\\/script")
    consts = "".join(f'const {n}="{base64.b64encode(glb(t)).decode()}";' for n, t in (("GLB_PLAIN", False), ("GLB_TEXTURED", True)))
    script = "\n" + consts + "\n(()=>{\n" + code + "\n})()\n"
    digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    meta = (f"default-src 'none'; script-src 'sha256-{digest}'; style-src 'unsafe-inline'; img-src data:; connect-src 'self'; "
            "frame-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'")  # screens/build_app.ts
    page = (f'<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="{meta}">'
            f'<body style="margin:0;font:12px monospace"><div id="turns">camera changes: 0</div><pre id="log">{name}</pre><script>{script}</script>')
    (work / f"{name}.html").write_text(page)
    print(name, "html bytes", len(page.encode()), "gzip", len(zlib.compress(page.encode(), 9)))
def framed(n):  # the host's CSP as a meta before the view's own: both hold
    page = (work / f"{n}.html").read_text().replace("<meta http-equiv", f'<meta http-equiv="Content-Security-Policy" content="{HOST_CSP}"><meta http-equiv', 1)
    return f'<h4 style="margin:2px">{n}</h4><iframe data-n="{n}" sandbox="allow-scripts" srcdoc="{html.escape(page)}" width="580" height="500"></iframe>'
(work / "host.html").write_text('<!doctype html><meta charset="utf-8"><body>' + framed("min") + framed("full") + '<script>window.logs={};onmessage=e=>{logs[[...document.querySelectorAll("iframe")].find(f=>f.contentWindow===e.source).dataset.n]=e.data}</script>')

class Handler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        if self.path.endswith("?app"):
            self.send_header("Content-Security-Policy", HOST_CSP)
        self.send_header("Cache-Control", "no-store"); super().end_headers()

if len(sys.argv) > 2:
    http.server.ThreadingHTTPServer(("127.0.0.1", int(sys.argv[2])), lambda *a: Handler(*a, directory=str(work))).serve_forever()
