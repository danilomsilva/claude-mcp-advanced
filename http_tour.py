"""Talks to the server over HTTP with no MCP library, to show what each request and stream carries.

Start the server first with: uv run server.py --http
"""

import asyncio
import json
import sys
from pathlib import Path

import httpx

URL = "http://127.0.0.1:8000/mcp"
VERSION = "2025-06-18"
NOTES = Path(__file__).parent / "notes"

INITIALIZE = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": VERSION,
        "capabilities": {"roots": {}, "sampling": {}},
        "clientInfo": {"name": "http-tour", "version": "1.0"},
    },
}
INITIALIZED = {"jsonrpc": "2.0", "method": "notifications/initialized"}
SUMMARISE_ALL = {
    "jsonrpc": "2.0",
    "id": 2,
    "method": "tools/call",
    "params": {"name": "summarise_all", "arguments": {}, "_meta": {"progressToken": "tour"}},
}
LIST_TOOLS = {"jsonrpc": "2.0", "id": 3, "method": "tools/list"}

# What we answer when the server asks us something. The summary is always the same here.
ANSWERS = {
    "roots/list": {"roots": [{"uri": NOTES.resolve().as_uri(), "name": "notes"}]},
    "sampling/createMessage": {
        "role": "assistant",
        "model": "http-tour",
        "content": {"type": "text", "text": "A made-up summary."},
    },
}


def shorten(message: dict) -> str:
    text = json.dumps(message)
    return text if len(text) <= 150 else text[:147] + "..."


async def read_messages(response: httpx.Response, label: str):
    """A reply is either one JSON message, or an SSE stream that can carry many."""
    if response.headers.get("content-type", "").startswith("text/event-stream"):
        async for line in response.aiter_lines():
            data = line.removeprefix("data:").strip()
            if line.startswith("data:") and data:
                message = json.loads(data)
                print(f"   [{label}] {shorten(message)}")
                yield message
    elif body := await response.aread():
        message = json.loads(body)
        print(f"   [{label}] {shorten(message)}")
        yield message


async def post(client: httpx.AsyncClient, message: dict, label: str = "POST reply") -> httpx.Response:
    async with client.stream("POST", URL, json=message) as response:
        print(f"   {response.status_code}, content type: {response.headers.get('content-type', 'none')}")
        async for _ in read_messages(response, label):
            pass
        return response


async def listen(client: httpx.AsyncClient, opened: asyncio.Event) -> None:
    """The GET stream: a server can't call us, so it sends its own requests here. We answer with a POST."""
    async with client.stream("GET", URL) as response:
        print(f"   {response.status_code}, content type: {response.headers.get('content-type', 'none')}")
        opened.set()
        async for message in read_messages(response, "GET stream"):
            if message.get("method") in ANSWERS:
                answer = {"jsonrpc": "2.0", "id": message["id"], "result": ANSWERS[message["method"]]}
                await client.post(URL, json=answer)


async def main():
    headers = {"Accept": "application/json, text/event-stream"}
    async with httpx.AsyncClient(headers=headers, timeout=20) as client:
        print("1. POST initialize")
        response = await post(client, INITIALIZE)
        session_id = response.headers.get("mcp-session-id")
        print(f"   session ID: {session_id or 'none, so the server will not remember us'}")
        client.headers["mcp-protocol-version"] = VERSION
        if session_id:
            client.headers["mcp-session-id"] = session_id

        print("\n2. POST the initialized notification: accepted, with nothing to reply")
        await post(client, INITIALIZED)

        print("\n3. GET opens a stream for the server's own requests, and stays open")
        opened = asyncio.Event()
        listener = asyncio.create_task(listen(client, opened))
        await asyncio.wait({listener, asyncio.create_task(opened.wait())}, return_when=asyncio.FIRST_COMPLETED)

        print("\n4. POST a call to summarise_all, and watch which stream each message uses")
        await post(client, SUMMARISE_ALL)

        print("\n5. POST a request without the session ID")
        client.headers.pop("mcp-session-id", None)
        await post(client, LIST_TOOLS)

        listener.cancel()
        await asyncio.wait({listener})
        if session_id:
            print("\n6. DELETE ends the session")
            response = await client.delete(URL, headers={"mcp-session-id": session_id})
            print(f"   {response.status_code}")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except httpx.ConnectError:
        sys.exit(f"Nothing is running at {URL}. Start it with: uv run server.py --http")
