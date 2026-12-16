"""Runtime context: who is chatting. Tools read it; the model never sees it."""

from dataclasses import dataclass


@dataclass
class DeskContext:
    customer_id: int
    channel: str = "chat"  # "chat" or "web"
