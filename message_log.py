"""Prints every JSON message that passes between the client and the server (client.py --messages)."""

from mcp.shared.message import SessionMessage


def describe(message: dict) -> str:
    """The three kinds of message are told apart by which fields they have."""
    if "method" in message:
        # A request has an id, so its reply can be matched to it. A notification gets no reply.
        return "request" if "id" in message else "notification"
    return "error" if "error" in message else "result"


def show(direction: str, item: SessionMessage) -> None:
    message = item.message.model_dump(by_alias=True, exclude_none=True)
    print(f"  {direction} {describe(message)}: {item.message.model_dump_json(by_alias=True, exclude_none=True)}")


class LoggedReader:
    """Wraps the stream of messages coming from the server."""

    def __init__(self, stream):
        self.stream = stream

    async def __aenter__(self):
        await self.stream.__aenter__()
        return self

    async def __aexit__(self, *error):
        return await self.stream.__aexit__(*error)

    def __aiter__(self):
        return self

    async def __anext__(self):
        item = await self.stream.__anext__()
        if isinstance(item, SessionMessage):  # It can also be an exception, which the session handles.
            show("[server -> client]", item)
        return item


class LoggedWriter:
    """Wraps the stream of messages going to the server."""

    def __init__(self, stream):
        self.stream = stream

    async def __aenter__(self):
        await self.stream.__aenter__()
        return self

    async def __aexit__(self, *error):
        return await self.stream.__aexit__(*error)

    async def send(self, item: SessionMessage) -> None:
        show("[client -> server]", item)
        await self.stream.send(item)
