# P1887: three.js under the MCP App's rules

Card: [P1887](https://github.com/xmejkal/spark/issues/2701). 2026-12-11.

## Answer

Yes, in a simulated host. A textured GLB loses its texture.

Size limit (our budget, not a host rule): `viewer.html` stays at or under **1.5 MB**. Minify it.

## Seen in the Browser pane

| What | Sandboxed frame, host + spark CSP | Web page, spark CSP only |
| --- | --- | --- |
| Boxes render, drag turns them | yes | yes |
| SVG texture from a `data:` URI | yes | yes |
| Plain GLB parsed from bytes | yes | yes |
| GLB with an embedded PNG | mesh only, no texture | same |

Minified and unminified behave the same.

The one CSP error: `connect-src` blocks the `blob:` URL that `GLTFLoader` fetches for an embedded texture. So use untextured GLB, and put pictures on as `data:` textures.

## The rules

- The spec's default CSP, used when a resource declares no `ui.csp`: `default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; media-src 'self' data:; connect-src 'none'`. Source: [MCP Apps 2026-01-26](https://github.com/modelcontextprotocol/ext-apps/blob/main/specification/2026-01-26/apps.mdx), "UI Resource Format", "Host Behavior".
- spark declares none (`servers/mcp/spark_mcp/calls.py`, `APP_META`). Its own meta CSP is in `screens/build_app.ts`. Both held in the trial.

## Size

| Trial page (three 0.179.1, OrbitControls, GLTFLoader) | Bytes | gzip |
| --- | --- | --- |
| Minified | 596,915 | 150,115 |
| Unminified | 1,032,417 | 189,549 |

Today's `viewer.html` is 259 KB. With minified three it is about 0.86 MB. The spec gives no size limit. I found none for Claude Desktop.

## Only Claude Desktop can show

- Whether its frame gives WebGL.
- Whether its CSP is stricter than the spec's default.
- Whether it loads a page of this size.

No short step exists today: the trial has no App handshake. The shortest is a first 3D button in `viewer.html`, then "show my layout" in Claude Desktop.

## Not checked

The real `--web` server, Safari, frame rate, memory. The Browser pane did not load a framed URL, so the frame used `srcdoc`.

## Run it

`python3 -I trial.py <empty folder with node_modules/three> 8787`, then open `http://127.0.0.1:8787/host.html`.
