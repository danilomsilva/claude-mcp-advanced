"""The app: runs the server's tools, and calls Claude when the server asks for it."""

import argparse
import asyncio
import sys
from pathlib import Path

import httpx
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamable_http_client
from mcp.types import (
    CreateMessageRequestParams,
    CreateMessageResult,
    ErrorData,
    ListRootsResult,
    LoggingMessageNotificationParams,
    Root,
    TextContent,
)

from fake_claude import FakeClaude
from message_log import LoggedReader, LoggedWriter

MODEL = "fake-claude"
SERVER_URL = "http://127.0.0.1:8000/mcp"
BAR_WIDTH = 12
HELP = """Type some text to summarise it, or one of these:
  all         summarise every text file in the folders you shared
  roots       show the folders you shared
  dir <path>  list the files in a folder
  quit        stop"""

parser = argparse.ArgumentParser(description="Summarise text and notes through an MCP server.")
parser.add_argument("folders", nargs="*", default=["notes"], help="folders to share (default: notes)")
parser.add_argument("--messages", action="store_true", help="print the JSON messages")
parser.add_argument("--http", action="store_true", help="use a server already running at " + SERVER_URL)
options = parser.parse_args()

claude = FakeClaude()
shared_folders = [Path(folder).resolve() for folder in options.folders]


async def sampling_callback(context, params: CreateMessageRequestParams) -> CreateMessageResult | ErrorData:
    """Runs when the server asks us to call Claude. We'd pay for the call, so the user decides."""
    messages = [
        {"role": message.role, "content": message.content.text}
        for message in params.messages
        if message.content.type == "text"
    ]

    print("\n  [server -> client] please ask Claude this for me:")
    for message in messages:
        print("    | " + message["content"].replace("\n", "\n    | "))

    if input("  Allow this? (y/n) ").strip().lower() != "y":
        print("  [client -> server] refused")
        return ErrorData(code=-1, message="The user refused the request to call Claude")

    print("  [client -> Claude] the server's prompt")
    response = await claude.messages.create(
        model=MODEL, max_tokens=params.maxTokens, system=params.systemPrompt or "", messages=messages
    )
    print("  [client -> server] Claude's reply")
    return CreateMessageResult(
        role="assistant",
        model=response.model,
        content=TextContent(type="text", text=response.content[0].text),
    )


async def list_roots_callback(context) -> ListRootsResult:
    """Runs when the server asks which folders it can use. We send the ones you chose at the start."""
    print("\n  [server -> client] which folders can I use?")
    print(f"  [client -> server] {', '.join(folder.name for folder in shared_folders) or 'none'}")
    return ListRootsResult(roots=[Root(uri=folder.as_uri(), name=folder.name) for folder in shared_folders])


async def logging_callback(params: LoggingMessageNotificationParams) -> None:
    """Runs when the server sends a log message. There's nothing to send back."""
    print(f"\n  [server -> client] {params.level}: {params.data}")


async def progress_callback(progress: float, total: float | None, message: str | None) -> None:
    """Runs when the server reports progress on the tool call we passed this to."""
    if not total:  # The total is optional, and without it we can't draw a bar.
        print(f"  [server -> client] progress: {progress:g}")
        return
    filled = int(BAR_WIDTH * progress / total)
    bar = "#" * filled + "-" * (BAR_WIDTH - filled)
    print(f"  [server -> client] progress: [{bar}] {progress:g}/{total:g}")


def choose_tool(text: str) -> tuple[str, dict]:
    """Turns what you typed into a tool name and its inputs."""
    command, _, rest = text.partition(" ")
    if text.lower() == "all":
        return "summarise_all", {}
    if text.lower() == "roots":
        return "list_roots", {}
    if command.lower() == "dir" and rest:
        return "read_dir", {"path": rest.strip()}
    return "summarise", {"text": text}


def connect():
    """Only this part depends on the transport. The messages are the same either way."""
    if options.http:
        return streamable_http_client(SERVER_URL)
    return stdio_client(StdioServerParameters(command="uv", args=["run", "server.py"]))


async def main():
    for folder in shared_folders:
        if not folder.is_dir():
            sys.exit(f"{folder} is not a folder")

    async with connect() as (read, write, *_):  # HTTP also gives us a third item, which we don't need.
        if options.messages:
            read, write = LoggedReader(read), LoggedWriter(write)
        # Passing the first two also tells the server that we support sampling and roots.
        async with ClientSession(
            read,
            write,
            sampling_callback=sampling_callback,
            list_roots_callback=list_roots_callback,
            logging_callback=logging_callback,
        ) as session:
            await session.initialize()
            print(HELP)
            while True:
                try:
                    text = input("\n> ").strip()
                    if text.lower() == "quit":
                        break
                    if not text:
                        continue
                    tool, inputs = choose_tool(text)
                    print(f"  [client -> server] run {tool}")
                    # Progress belongs to one call, so its callback goes here, not on the session.
                    result = await session.call_tool(tool, inputs, progress_callback=progress_callback)
                except EOFError:
                    break
                print(f"  [server -> client] {'error' if result.isError else 'result'}")
                print("\n" + result.content[0].text)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except* httpx.ConnectError:
        sys.exit(f"Nothing is running at {SERVER_URL}. Start it with: uv run server.py --http")
