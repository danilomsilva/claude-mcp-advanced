# MCP advanced topics: learn by building

Hands-on route through the Claude Academy course [Model Context Protocol: Advanced topics](https://academy.claude.com/courses/model-context-protocol-advanced-topics) (11 lessons plus a quiz).

**What we build:** a notes helper. Its MCP server summarises the text files in a folder you allow, and asks the app to call Claude for it. We write both sides from scratch, plus a simple stand-in for Claude, so no API key is needed.

```
You  →  client.py (app + MCP client)  ⇄  server.py (MCP server)  →  notes
              ↕
        fake_claude.py
```

**How each step works:** explain a small piece, build it, run it, then tick the box and push.

**Good to know:** the [July 2026 update](https://modelcontextprotocol.io/specification/2026-07-28) to MCP deprecates sampling, logging and roots, and drops the handshake and session IDs. This project uses version 1 of the Python SDK, like the course, where they all still work.

## Core MCP features

**1. [Sampling](https://academy.claude.com/courses/model-context-protocol-advanced-topics/sampling)** and **2. [Sampling walkthrough](https://academy.claude.com/courses/model-context-protocol-advanced-topics/sampling-walkthrough)**

- [x] Set up the project: Python environment, `"mcp[cli]<2"` and `.gitignore`
- [x] Create `server.py` with a `summarise` tool that asks the client to call Claude
- [x] Create `client.py` and `fake_claude.py` to answer that request, after you allow it

**3. [Log and progress notifications](https://academy.claude.com/courses/model-context-protocol-advanced-topics/log-and-progress-notifications)** and **4. [Notifications walkthrough](https://academy.claude.com/courses/model-context-protocol-advanced-topics/notifications-walkthrough)**

- [x] Add a `summarise_all` tool that sends a log message and progress for each file
- [ ] Show the messages and a progress bar in the client

**5. [Roots](https://academy.claude.com/courses/model-context-protocol-advanced-topics/roots)** and **6. [Roots walkthrough](https://academy.claude.com/courses/model-context-protocol-advanced-topics/roots-walkthrough)**

- [ ] Let the client share an allowed folder, and add `list_roots` and `read_dir` tools
- [ ] Refuse any file outside that folder, and test it by trying one
- [ ] Mini-quiz 1

## Transports and communication

- [ ] **7. [JSON message types](https://academy.claude.com/courses/model-context-protocol-advanced-topics/json-message-types)** Print the real messages, and sort them into requests, results and notifications
- [ ] **8. [The STDIO transport](https://academy.claude.com/courses/model-context-protocol-advanced-topics/the-stdio-transport)** Do the three-message handshake by hand in the terminal
- [ ] **9. [The StreamableHTTP transport](https://academy.claude.com/courses/model-context-protocol-advanced-topics/the-streamablehttp-transport)** Run the same server at a URL
- [ ] **10. [StreamableHTTP in depth](https://academy.claude.com/courses/model-context-protocol-advanced-topics/streamablehttp-in-depth)** Find the session ID, and watch the server's messages arrive over SSE
- [ ] **11. [State and the StreamableHTTP transport](https://academy.claude.com/courses/model-context-protocol-advanced-topics/state-and-the-streamablehttp-transport)** Turn on `stateless_http` and `json_response`, and see what stops working
- [ ] Mini-quiz 2

## Finish

- [ ] Full practice quiz covering all 11 lessons
- [ ] Review the weak spots
- [ ] Pass the [course quiz](https://academy.claude.com/courses/model-context-protocol-advanced-topics/assessment-on-mcp-concepts)
- [ ] Rewrite this README for visitors, with Mermaid diagrams
