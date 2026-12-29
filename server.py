"""The notes MCP server: summarises text by asking the client to call Claude."""

from pathlib import Path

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


if __name__ == "__main__":
    mcp.run(transport="stdio")
