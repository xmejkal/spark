# servers/desktop: Spark as one program with its own window

The program opens a window that shows your projects. You press one, and the window shows its journey: the home, the needs, the parts, the board and the build. It is the page
of [`--web`](../mcp/README.md#the-board-in-a-browser-p1687), with no terminal and no browser. The AI is not in the program. It stays in your Claude app, and both work on the
same projects: when Claude changes a file of the shown project, the window reads the home again.

```mermaid
flowchart LR
    you["you"] --> W["Spark's window"]
    you --> C["the Claude app"]
    W --> S["spark in the program"]
    C --> M["spark for a chat"]
    S --> P["your projects and spark's store"]
    M --> P
    P -- "a file changed" --> S
```

## Make the program

You need Python 3.12 or a later 3.x, Bun, the Rust tools and a checkout of platform-base, which is private. Python 3.10.0 fails, because its `dis` module has a bug that PyInstaller meets.
Commit your change first: the program holds committed code alone.

```
cd <a platform-base checkout>
python3.12 -m platform_base.desktop <this checkout> --name spark-window --out <a folder>
```

The first run takes about five minutes, and later runs take about one. On a Mac it makes `Spark.app` of about 80 MB. The program is not signed by Apple. It opens on the
computer that made it, and another Mac stops it at the first start.

| File | What it says |
| --- | --- |
| `spark_program.py` | the start, which the platform packs with its Python |
| [`../mcp/spark_mcp/window.py`](../mcp/spark_mcp/window.py) | the tools of a window that starts with no project, and what counts as a change |
| [`../../desktop.json`](../../desktop.json) | the title, the size of the window and the folders of spark that go in |
| [`../../requirements.txt`](../../requirements.txt) | the packages that go in, with platform-base at the commit of [`tools/platform_copy.json`](../../tools/platform_copy.json) |

When you move the platform's pin, move it in `requirements.txt` too. When a script of spark imports a new module, name it in `packed_too()`: PyInstaller does not read files that go in as data.
`tests/test_spark_program.py` fails on both.

## What the program finds on your computer

The board build, the simulation and the flash image use programs that are not inside: Node, tscircuit, `wokwi-cli`, esptool and mpremote. The window asks your terminal's shell for its PATH, so it finds what your
terminal finds. The real deploy stays in the terminal, as on the page of `--web`.

The program can also be the spark of a chat, with no other Python: `Spark.app/Contents/Resources/server/server -m spark_program` speaks MCP over stdio.

## What it does not do yet

- It starts no new project. Ask Claude, and the project shows in the list.
- A chat that uses the program as its server sees `read_script`, and each call answers that the sandbox is not installed: the sandbox is a separate program that the pack does not take.
- It has no icon of its own and no update of itself.
- `bench.py register` writes a launcher that names a Python, and the program has none that runs a file by its path. Register from a checkout.
