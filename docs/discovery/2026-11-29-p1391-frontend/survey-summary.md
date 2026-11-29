# P1391 #1995: the modern ways of FE for AI tools, in short (2026-11-29)

> **The short version.** Current AI tools use six patterns for the screen beside the conversation. They meet in one
> place. The truth is a file or a state that both the person and the AI can change. The screen draws that truth.
> The AI changes it through typed actions, and a checker refuses a bad one. spark already has all three: the
> project's files, the Operations, and the core's Findings. So spark's screens are fixed, typed components. Claude
> picks which screen to show and with which data. It never draws the breadboard itself.

This page sums up the survey seat's file, the store's councils/frontend-2026-11-29/survey.md. Every source and its
date is there. You asked for this at 09:06 CET: "Basically I want to explore the modern ways of FE for AI tools".
The synthesis checked two of its claims again. They are marked.

## The six patterns

| Pattern | What it is | Examples | What spark learns |
| --- | --- | --- | --- |
| 1. An app inside the chat | A tool call returns a small live screen, drawn in the conversation | MCP Apps (stable spec of 2026-01-26), the OpenAI Apps SDK (now on the MCP Apps bridge), Claude's Artifacts | One tool, one screen. The viewer fits inline. The editor wants fullscreen. The tool's text answer carries the same facts, because Claude Code does not draw Apps. Two costs: a second install of spark's server in Claude Desktop, and a public address for claude.ai. |
| 2. A chat with a side canvas | The chat on one side, a lasting work object on the other. Both sides edit it. | ChatGPT canvas, Bolt.new, Windsurf previews | This is the standalone editor's layout. Copy Windsurf's "send element": a click on a part or a hole gives a short typed reference, such as `part LED1` or `hole J12`, for the conversation. |
| 3. Generative UI | The model's answer is a screen. Level 1: it picks a fixed component. Level 2: it composes from a catalogue (Google's A2UI 1.0). Level 3: it writes the code (Artifacts, v0). | The AI SDK's tool parts, CopilotKit, assistant-ui, A2UI | spark is level 1. The model picks `show-layout`. The screen is spark's and the data is the core's. Level 3 breaks "never freehand" and "spark exports facts". |
| 4. An agent that shares an app with the person | One shared state. Each sees the other's changes. | tldraw's agent kit, CopilotKit's shared state, Miro's agents | The editor's real model. A person's drag and Claude's request are the same typed action, and the core checks it. The agent reads the scene as data. A far part comes as a summary, not as every hole. |
| 5. Local-first tools | A process on the person's machine does the work. Each window is a client. | Ollama, LM Studio, Zed with the Agent Client Protocol, Claude Desktop | Ollama is P1298's decision in practice: the server is the product. LM Studio shows the cost of a server that lives inside a window. spark's server runs with no editor open. |
| 6. AI in electronics and CAD | Family A: the AI lives in the vendor's editor (Flux, Zoo). Family B: the design is files that any AI writes and a checker grades (tscircuit, the KiCad MCP servers). | Flux, tscircuit, KiCad MCP servers, Zoo's Zookeeper, Wokwi | spark is family B, which keeps it free. Zoo is the best model for the editor: code is the truth, and the agent sees the person's selection and a snapshot. |

## The one picture

```
            person                         agent (Claude)
              | drags LED1 to J13            | "move LED1 to J13"
              v                              v
        [ one typed action: an Operation with its values ]
                          |
                 spark's core checks it ---- refused: a Finding, "J13 is taken"
                          |
                 the project's files change
                          |
            the scene is made again, and both see it
```

## A seventh fact: a normal web app can host an MCP App

The survey found it, and the synthesis and the refuter checked it. Since June 2026 a web app can itself draw
MCP Apps. The AI SDK has `experimental_MCPAppRenderer` in `@ai-sdk/react`. Its page marks it as experimental and
open to change (https://vercel.com/kb/guide/ai-sdk-mcp-apps, 2026-06-25, read today). CopilotKit has a
middleware for the same job. The ext-apps repository has the `basic-host` example. It is a React host too, and
its sandbox is two nested iframes. So every known web host is React.

What spark learns: one option is a screen that speaks only the MCP Apps messages, in Claude and in spark's own
page. That is one dialect instead of two adapters. It costs a host layer written for spark's page, with the
sandbox of two iframes. It is an option, not a finding against the bridge. One question in P1302's spike decides
it: does the same single file run unchanged in `basic-host`?

## Zed's Agent Client Protocol: open

The survey asked one thing: does the protocol give the standalone editor a way to reach the person's own Claude
Code? The answer is open. Four facts are checked:

- Zed's post of 2025-09-03 says its adapter "wraps Claude Code's SDK". The adapter's README says "ACP adapter for
  the Claude Agent SDK". So the protocol is a wire format, and the Agent SDK sits under it.
- The post says nothing on payment. Zed's docs let a person sign in "with an API key or with Claude Code where
  supported".
- Claude Code's page on `claude -p` says that only bare mode does not use the subscription login.
- Anthropic's Agent SDK page says a third-party product does not offer claude.ai login "unless previously
  approved".

So a fourth Claude route exists: spark's local server starts the person's own Claude Code, and their plan pays.
Nobody checked whether Anthropic allows that for a local tool. Ask Anthropic before any build on it. It is
choice (d) of question 9 in the README.

## What spark takes, and when

| Take | From | When |
| --- | --- | --- |
| The AI picks a typed spark screen and its data. It never writes a drawing. | Generative UI, level 1 | Now, as a rule. No new code. |
| One typed action for the person and the agent, checked by the core | tldraw | The editor (P1397) |
| The scene as data for the model, with far parts as a summary | tldraw | With the MCP server (P1394) |
| "Send to Claude" on a part or a hole | Windsurf, Zoo | The first viewer slice (P1395) |
| What the person looks at goes to the model | Zoo, MCP Apps `ui/update-model-context` | The MCP App (P1302) |
| A server that runs with no window open | Ollama | The local server |
| An MCP server over files, with no heavy install | the KiCad servers | P1394 |
| A stream of events to the screen, in the AG-UI form | AG-UI, CopilotKit | After the MVP, with a chat in the editor |
| Sourcing with live prices, steered by stages | Flux | Later store epics |

## What nobody checked

v0's and Lovable's previews, Cursor's panes, Figma's and Onshape's AI. The dates marked "my knowledge" in the
survey. Ollama's and LM Studio's own docs: the survey read review sites. No code was run and nothing was built.
