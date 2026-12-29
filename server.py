"""The notes MCP server: summarises text by asking the client to call Claude, and lists files."""

from pathlib import Path
from urllib.request import url2pathname

from mcp.server.fastmcp import Context, FastMCP
from mcp.types import SamplingMessage, TextContent
from pydantic import Field

NOTES_DIR = Path(__file__).parent / "notes"

mcp = FastMCP("NotesMCP", log_level="ERROR")


async def ask_claude(text: str, ctx: Context) -> str:
    """Sampling: this server has no API key, so it asks the client to call Claude and waits."""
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
    result = await ctx.session.list_roots()
    return [Path(url2pathname(root.uri.path)) for root in result.roots]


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
    description="Summarise every text file in the notes folder.",
)
async def summarise_all(*, ctx: Context) -> str:
    files = sorted(NOTES_DIR.glob("*.txt"))
    summaries = []

    # Both notifications are one-way: the server sends them and carries on without a reply.
    for done, file in enumerate(files):
        await ctx.info(f"Summarising {file.name}")
        await ctx.report_progress(done, len(files))
        summary = await ask_claude(file.read_text(encoding="utf-8"), ctx)
        summaries.append(f"{file.name}: {summary}")

    await ctx.report_progress(len(files), len(files))
    return "\n".join(summaries) or "There are no notes to summarise."


@mcp.tool(
    name="list_roots",
    description="List the folders the user has shared. Use this first to find out where to look.",
)
async def list_roots(*, ctx: Context) -> str:
    folders = await shared_folders(ctx)
    return "\n".join(str(folder) for folder in folders) or "The user hasn't shared any folders."


@mcp.tool(
    name="read_dir",
    description="List the files and folders inside a folder.",
)
async def read_dir(path: str = Field(description="The path of the folder to list.")) -> str:
    # Not safe yet: nothing checks that this folder is one the user shared.
    folder = Path(path).resolve()
    if not folder.is_dir():
        raise ValueError(f"{folder} is not a folder")
    names = sorted(item.name + ("/" if item.is_dir() else "") for item in folder.iterdir())
    return "\n".join(names) or "This folder is empty."


if __name__ == "__main__":
    mcp.run(transport="stdio")
