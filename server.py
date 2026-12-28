"""The notes MCP server: summarises text by asking the client to call Claude."""

from mcp.server.fastmcp import Context, FastMCP
from mcp.types import SamplingMessage, TextContent
from pydantic import Field

mcp = FastMCP("NotesMCP", log_level="ERROR")


@mcp.tool(
    name="summarise",
    description="Summarise a piece of text in one or two sentences.",
)
async def summarise(
    text: str = Field(description="The text to summarise."),
    *,
    ctx: Context,  # Filled in by the SDK, so Claude never sees it as an input.
) -> str:
    prompt = f"Summarise this text in one or two sentences:\n\n<text>\n{text}\n</text>"

    # Sampling: this server has no API key, so it asks the client to call Claude and waits.
    result = await ctx.session.create_message(
        messages=[SamplingMessage(role="user", content=TextContent(type="text", text=prompt))],
        max_tokens=1000,
        system_prompt="You summarise notes clearly and briefly.",
    )

    if result.content.type != "text":
        raise ValueError(f"Expected text from the client, but got {result.content.type}")
    return result.content.text


if __name__ == "__main__":
    mcp.run(transport="stdio")
