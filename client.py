"""The app: runs the server's tools, and calls Claude when the server asks for it."""

import asyncio

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import CreateMessageRequestParams, CreateMessageResult, ErrorData, TextContent

from fake_claude import FakeClaude

MODEL = "fake-claude"

claude = FakeClaude()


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


async def main():
    server = StdioServerParameters(command="uv", args=["run", "server.py"])
    async with stdio_client(server) as (read, write):
        # Passing the callback also tells the server that we support sampling.
        async with ClientSession(read, write, sampling_callback=sampling_callback) as session:
            await session.initialize()
            print("Type some text to summarise, or 'quit' to stop.")
            while True:
                try:
                    text = input("\n> ").strip()
                    if text.lower() == "quit":
                        break
                    if not text:
                        continue
                    print("  [client -> server] run summarise")
                    result = await session.call_tool("summarise", {"text": text})
                except EOFError:
                    break
                print(f"  [server -> client] {'error' if result.isError else 'result'}")
                print("\n" + result.content[0].text)


if __name__ == "__main__":
    asyncio.run(main())
