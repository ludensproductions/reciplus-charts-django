"""Minimal Discord webhook client for operational alerts."""

from dataclasses import dataclass
from time import sleep

import requests

GREEN_COLOR = 0x00FF00
RED_COLOR = 0xFF0000

# Discord accepts at most 10 embeds per message.
EMBEDS_PER_MESSAGE = 10
REQUEST_TIMEOUT = (5, 15)


@dataclass(frozen=True)
class Embed:
    """Immutable Discord embed.

    Attributes:
        title: Embed title.
        description: Embed body text. Defaults to an empty string.
        color: Sidebar color as an integer (e.g. ``0x00FF00``). Defaults to green.
    """

    title: str
    description: str = ""
    color: int = GREEN_COLOR


def send_message_to_webhook(url: str, content: str = "", embeds: list[Embed] | None = None) -> None:
    """Send a message to a Discord webhook (blocking).

    Embeds are sent in batches of 10, with a 1-second pause after each request
    to stay under Discord's rate limit. With no embeds, only ``content`` is sent.

    Args:
        url: Discord webhook URL.
        content: Plain-text message content, repeated in every batch.
        embeds: Embeds to attach.

    Raises:
        requests.RequestException: If Discord cannot be reached or rejects the message.
    """
    embeds = embeds or []
    batches = [embeds[i : i + EMBEDS_PER_MESSAGE] for i in range(0, len(embeds), EMBEDS_PER_MESSAGE)] or [[]]
    for batch in batches:
        payload = {
            "content": content,
            "embeds": [
                {"title": embed.title, "description": embed.description, "color": embed.color} for embed in batch
            ],
        }
        response = requests.post(url, json=payload, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        sleep(1)
