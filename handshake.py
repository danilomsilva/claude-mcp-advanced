"""Talks to the server over stdio with no MCP library: just lines of JSON in and out."""

import json
import subprocess
import sys

INITIALIZE = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "handshake", "version": "1.0"},
    },
}
INITIALIZED = {"jsonrpc": "2.0", "method": "notifications/initialized"}
LIST_TOOLS = {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}


def main():
    # With stdio, the client starts the server and owns both of its pipes.
    server = subprocess.Popen(
        [sys.executable, "server.py"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8"
    )

    def send(message: dict) -> None:
        print(f"\n[client -> server] {json.dumps(message)}")
        server.stdin.write(json.dumps(message) + "\n")  # One message per line.
        server.stdin.flush()

    def receive() -> dict:
        line = server.stdout.readline()
        if not line:
            sys.exit("The server closed the connection.")
        print(f"\n[server -> client] {line.strip()}")
        return json.loads(line)

    try:
        print("1. The client says hello, and what it supports")
        send(INITIALIZE)
        print("\n2. The server replies with what it supports")
        receive()
        print("\n3. The client confirms. This is a notification, so there's no reply")
        send(INITIALIZED)

        print("\nThe handshake is done, so now the client can ask for things:")
        send(LIST_TOOLS)
        names = [tool["name"] for tool in receive()["result"]["tools"]]
        print(f"\nTools: {', '.join(names)}")
    finally:
        server.stdin.close()  # This is how a client tells a stdio server to stop.
        server.wait(timeout=10)


if __name__ == "__main__":
    main()
