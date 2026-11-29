# P1391 #1995: the PO's decisions, 2026-11-29

Asked one at a time in the question dialog in spark-main, from the synthesis's ten questions, between 09:51 and 09:57 CET (the LangGraph question at 09:57). Each answer is the PO's own choice. "(the lean)" marks an answer that matches the council's lean.

1. His CV date changes the order: "Within a few weeks". The MCP App, then LangGraph, move up ahead of the MVP walk.
2. The first screen: the breadboard of his button-and-LED walk, whose scene exists today (the lean).
3. The first host: both, a local page on 127.0.0.1 and an MCP App in Claude Desktop, from one bundle, after a free half-day check that Claude Desktop draws an MCP App on his Mac (the lean).
4. spark's MCP server: the official mcp SDK (not the lean). It needs Python 3.10 or newer and 14 direct requirements, 28 packages with their dependencies on a Mac, so options.md then puts it in the server's own folder with its own requirements, and spark's core stays on Python 3.9 with the standard library.
5. The first viewer's look: today's sheet picture, drawn by spark's Python as SVG, with a step player on top. The canvas look comes when the editor needs the diff look (the lean).
6. A framework: none now, then Svelte when the editor needs one (the lean). The drawing stays a plain function.
7. A built bundle in the repository: committed with a sha256 of its sources and each package's licence notice (the lean). The Wokwi converter's missing notices are P414 #541.
8. A screen may run a dry run by itself for Operations that only read. A write still needs Claude or the yes card (the lean).
9. A chat inside the standalone editor: no new cost. Text with Copy to his Claude, his plan pays, until after the MVP (the lean).
10. Rust and WebAssembly: none now. After the first viewer, one small Pyodide spike of the read-only viewer, under P1304 #1875 (the lean).

The conflict between 1 and 9, asked as its own question: the LangGraph spike runs in Python with his API key and a hard spending limit that he sets in Anthropic's console. Only the spike uses the key; the editor's chat stays at no new cost. The limit's amount is his to set. Every run that spends names its cost first.

Later the same morning, in spark-main:

11. Platforms. His words: "For the front-end framework, it would be great to use something that can then work on multiple platforms. And I think I've heard there's some new framework that can then compile to, like, I think it's in Rust, and it can generate, like, for Windows, Mac, phone, and everything." Asked between Tauri 2 around the web screens, Dioxus 0.7 with the screens in Rust, and a spike first, he chose "A spike first": P1399 #2005, after the breadboard viewer of P1395 #1999. Decisions 5 and 6 stand until that spike reports.
12. The API key. His words: "But remember, it's important not to expose the API key anywhere." The key lives only in the local server's process, read from the macOS Keychain or an environment variable at run time. It never enters the frontend, a browser, an MCP App, a built bundle, the repository, a log, a test fixture, a card, a PR or an agent's prompt.
In the afternoon, in spark-fusion:

13. The PCB and 3D viewers ([P1408 #2020](https://github.com/xmejkal/spark/issues/2020)). Asked in spark-fusion: "Do you pick spark's own thin viewers, built from ready libraries?" His answer at 16:22 CET: "Yes, own viewers". spark owns each viewer and its wrapper. Inside, ready libraries do the drawing: spark's own code for the breadboard and perfboard, circuit-to-svg for the PCB view, three.js for 3D. tscircuit's viewers are not taken. The reason, from the store's finding: tscircuit removed its PCB edit controls in August 2026, and its viewers need React, which breaks decision 6. No PCB editor now.
