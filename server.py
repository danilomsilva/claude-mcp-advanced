"""The notes MCP server: summarises text by asking the client to call Claude, and lists files."""

import argparse
import logging
from pathlib import Path
from urllib.request import url2pathname

from anyio import ClosedResourceError
from mcp.server.fastmcp import Context, FastMCP
from mcp.types import SamplingMessage, TextContent
from pydantic import Field

mcp = FastMCP("NotesMCP", log_level="ERROR")


def check_can_ask_client() -> None:
    """Without a session, the client's answer couldn't be matched to our question, and we'd wait forever."""
    if mcp.settings.stateless_http:
        raise ValueError("This tool needs to ask the client something, which a stateless server can't do.")


async def ask_claude(text: str, ctx: Context) -> str:
    """Sampling: this server has no API key, so it asks the client to call Claude and waits."""
    check_can_ask_client()
    prompt = f"Summarise this text in one or two sentences:\n\n<text>\n{text}\n</text>"
    result = await ctx.session.create_message(
        messages=[SamplingMessage(role="user", content=TextContent(type="text", text=prompt))],
        max_tokens=1000,
        system_prompt="You summarise notes clearly and briefly.",
    )

    if result.content.type != "text":
        raise ValueError(f"Expected text from the client, but got {result.content.type}")
    return result.content.text


async def shared_folders(ctx: Context) -> list[Path]:
    """Roots: asks the client which folders it shares, and waits for the list."""
    check_can_ask_client()
    result = await ctx.session.list_roots()
    return [Path(url2pathname(root.uri.path)).resolve() for root in result.roots]


def is_shared(path: Path, folders: list[Path]) -> bool:
    """MCP doesn't enforce roots, so every path goes through this check before we open it.

    resolve() follows ".." and links first, so neither can be used to get out of a shared folder.
    """
    return any(path.resolve().is_relative_to(folder) for folder in folders)


@mcp.tool(
    name="summarise",
    description="Summarise a piece of text in one or two sentences.",
)
async def summarise(
    text: str = Field(description="The text to summarise."),
    *,
    ctx: Context,  # Filled in by the SDK, so Claude never sees it as an input.
) -> str:
    return await ask_claude(text, ctx)


@mcp.tool(
    name="summarise_all",
    description="Summarise every text file in the folders the user has shared.",
)
async def summarise_all(*, ctx: Context) -> str:
    folders = await shared_folders(ctx)
    files = sorted(file for folder in folders for file in folder.glob("*.txt") if is_shared(file, folders))
    summaries = []

    # Both notifications are one-way: the server sends them and carries on without a reply.
    for done, file in enumerate(files):
        await ctx.info(f"Summarising {file.name}")
        await ctx.report_progress(done, len(files))
        summary = await ask_claude(file.read_text(encoding="utf-8"), ctx)
        summaries.append(f"{file.name}: {summary}")

    await ctx.report_progress(len(files), len(files))
    return "\n".join(summaries) or "There are no text files in the shared folders."


@mcp.tool(
    name="list_roots",
    description="List the folders the user has shared. Use this first to find out where to look.",
)
async def list_roots(*, ctx: Context) -> str:
    folders = await shared_folders(ctx)
    return "\n".join(str(folder) for folder in folders) or "The user hasn't shared any folders."


@mcp.tool(
    name="read_dir",
    description="List the files and folders inside a folder. It must be one the user has shared, or inside one.",
)
async def read_dir(
    path: str = Field(description="The full path of the folder to list."),
    *,
    ctx: Context,
) -> str:
    folder = Path(path).resolve()
    # This comes first, so an error can't reveal whether a folder outside the roots exists.
    if not is_shared(folder, await shared_folders(ctx)):
        raise ValueError(f"{folder} is outside the shared folders. Use list_roots to see which ones you can read.")
    if not folder.is_dir():
        raise ValueError(f"{folder} is not a folder")
    names = sorted(item.name + ("/" if item.is_dir() else "") for item in folder.iterdir())
    return "\n".join(names) or "This folder is empty."


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="The notes MCP server.")
    parser.add_argument("--http", action="store_true", help="serve at a URL instead of over stdio")
    parser.add_argument("--stateless", action="store_true", help="with --http: keep no sessions")
    parser.add_argument("--json", action="store_true", help="with --http: reply with plain JSON, not a stream")
    options = parser.parse_args()
    if (options.stateless or options.json) and not options.http:
        parser.error("--stateless and --json only work with --http")

    if options.http:
        mcp.settings.stateless_http = options.stateless
        mcp.settings.json_response = options.json
        # The SDK logs a long error each time a client disconnects, which is normal, so skip that one.
        logging.getLogger("mcp.server.streamable_http").addFilter(
            lambda record: not (record.exc_info and isinstance(record.exc_info[1], ClosedResourceError))
        )
        print(f"Serving at http://{mcp.settings.host}:{mcp.settings.port}/mcp (Ctrl+C to stop)")
        mcp.run(transport="streamable-http")
    else:
        mcp.run(transport="stdio")  # Never print here: stdout carries the messages.
