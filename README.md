# Notes helper: advanced MCP in Python

A small command-line app that summarises your notes through [MCP](https://modelcontextprotocol.io). It has both sides of the protocol, and shows what happens when the **server** needs something from the **client**: a call to Claude, a list of folders, or a way to report progress.

It runs **without an API key**. A simple stand-in plays the part of Claude, so you can follow every message for free.

```mermaid
flowchart LR
    you([You]) <--> client
    subgraph program [The app]
        client["client.py<br/>(app and MCP client)"]
    end
    client <--> claude["fake_claude.py<br/>(stand-in for Claude)"]
    client <-->|"MCP over stdio or HTTP"| server["server.py<br/>(MCP server)"]
    server <--> notes[("The folders<br/>you share")]
```

It's a learning project, so the three notes in `notes/` are made up.

## Run it

You need [uv](https://docs.astral.sh/uv/), which installs everything else on the first run.

```
git clone https://github.com/danilomsilva/claude-mcp-advanced.git
cd claude-mcp-advanced
uv run client.py
```

The app starts the MCP server for you, and shares the `notes` folder with it. To share other folders, name them: `uv run client.py path/to/folder`.

## Try it

- `all` summarises every text file in the shared folders
- `roots` shows the folders you shared
- `dir notes` lists the files in a folder
- `dir ..` is refused, because you didn't share that folder
- Any other text gets summarised

The app prints each step, and asks before it calls Claude for the server:

```
> all
  [client -> server] run summarise_all

  [server -> client] which folders can I use?
  [client -> server] notes

  [server -> client] info: Summarising ideas.txt
  [server -> client] progress: [------------] 0/3

  [server -> client] please ask Claude this for me:
    | Summarise this text in one or two sentences:
    ...
  Allow this? (y/n) y
  [client -> Claude] the server's prompt
  [client -> server] Claude's reply
```

The stand-in isn't an AI: its summary is just the first sentence. It's called like the real Claude API, so it could be swapped for the real one.

## How `all` works

The server has no API key and never talks to Claude. It asks the client, which decides whether to help.

```mermaid
sequenceDiagram
    actor You
    participant Client as client.py
    participant Claude as fake_claude.py
    participant Server as server.py

    You->>Client: all
    Client->>Server: Call summarise_all
    Server->>Client: Which folders can I use? (roots)
    Client-->>Server: notes
    loop Each text file
        Server-)Client: Log: Summarising ideas.txt
        Server-)Client: Progress: 0 of 3
        Server->>Client: Please ask Claude this (sampling)
        Client->>You: Allow this?
        alt You say yes
            You-->>Client: y
            Client->>Claude: The server's prompt
            Claude-->>Client: Summary
            Client-->>Server: Summary
        else You say no
            You-->>Client: n
            Client-->>Server: Refused, so the tool stops with an error
        end
    end
    Server-->>Client: All the summaries
    Client-->>You: All the summaries
```

| Feature | What it's for | Does the server wait for an answer? |
|---|---|---|
| Sampling | Asks the client to call Claude, so whoever runs the app pays and stays in control | Yes |
| Roots | Asks the client which folders it may use | Yes |
| Log messages | Say what the server is doing | No |
| Progress | Says how much is done | No |

**Roots are only information.** MCP doesn't block anything, so the server checks every path itself, including `..` and links that lead outside a shared folder.

## What the server offers

| Tool | What it does | What it asks the client for |
|---|---|---|
| `summarise` | Summarises a piece of text | Sampling |
| `summarise_all` | Summarises every text file in the shared folders | Roots and sampling |
| `list_roots` | Lists the shared folders | Roots |
| `read_dir` | Lists the files in a shared folder | Roots |

## See the messages

**Print every JSON message**, sorted into requests, results, errors and notifications:

```
uv run client.py --messages
```

**Connect with no MCP library.** This sends the three handshake messages as plain lines of JSON:

```
uv run handshake.py
```

```mermaid
sequenceDiagram
    participant Client
    participant Server
    Client->>Server: 1. initialize request: what I support
    Server-->>Client: 2. initialize result: what I support
    Client-)Server: 3. initialized notification: ready
    Note over Client,Server: Now the client can list and call tools
```

## Run the server at a URL

Start the server, and leave it running:

```
uv run server.py --http
```

Then, in a second terminal:

```
uv run client.py --http
uv run http_tour.py
```

`http_tour.py` uses plain HTTP requests to show the session ID, and which stream carries each message. Over HTTP a server can't contact the client first, so the client opens a stream with a GET request and the server sends its questions there.

```mermaid
sequenceDiagram
    participant Client
    participant Server

    Client->>Server: POST initialize
    Server-->>Client: Result and a session ID
    Client-)Server: POST initialized
    Client->>Server: GET
    Note over Client,Server: This stream stays open for the server's questions
    Client->>Server: POST call summarise_all
    Server->>Client: GET stream: which folders, and please ask Claude
    Client-->>Server: POST the answers
    Server-)Client: POST reply stream: log messages and progress
    Server-->>Client: POST reply stream: the result
```

Two options make the server simpler to host, but take features away. Restart it with one or both, and run the tour again to compare:

| | `--http` | `--http --json` | `--http --stateless` |
|---|---|---|---|
| Replies with | A stream | One JSON message | A stream |
| Session ID | Yes | Yes | No |
| Sampling and roots | Work | Work | Don't work |
| Log messages and progress | Work | Lost | Work, in tools that don't need sampling or roots |

A stateless server remembers nothing between requests, so any copy of it can handle any request. It also can't match an answer to a question it asked earlier. Every tool here asks the client something, so in this mode they all return an error that says why.

The server has no sign-in and trusts the folders each client sends. It only accepts connections from your own computer, so keep it that way.

## The files

| File | What it does |
|---|---|
| `server.py` | The MCP server: the tools, the folder check and the transports |
| `client.py` | The app: runs the tools, and answers the server's requests |
| `fake_claude.py` | The stand-in for Claude |
| `message_log.py` | Prints the JSON messages for `--messages` |
| `handshake.py` | Connects over stdio with no MCP library |
| `http_tour.py` | Connects over HTTP with no MCP library |

## Good to know

The [July 2026 update](https://modelcontextprotocol.io/specification/2026-07-28) to MCP deprecates sampling, logging and roots, and drops the handshake and session IDs. This project uses version 1 of the MCP Python SDK, where they all still work.

Built while taking Claude Academy's [Model Context Protocol: Advanced topics](https://academy.claude.com/courses/model-context-protocol-advanced-topics) course.
