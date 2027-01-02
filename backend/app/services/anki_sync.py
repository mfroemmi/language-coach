"""Keeps Anki on this computer up to date with the vocabulary, through its AnkiConnect add-on.

Anki then distributes the cards to the phones through AnkiWeb. The words are sent as the same
package as in the manual export, so both ways update the same cards.
"""
import asyncio
import hashlib
import json
import logging
from pathlib import Path

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Vocabulary
from .anki_export import build_deck, card_fields, card_guid

logger = logging.getLogger(__name__)
INTERVAL_SECONDS = 30
NOT_RUNNING = "Anki is not open on the computer, or its AnkiConnect add-on is missing."


class AnkiError(Exception):
    """Anki did not accept a request. The message is meant for the user."""


class AnkiSync:
    def __init__(self, url: str, folder: Path, client: httpx.Client | None = None):
        self.url = url
        # Remembers what Anki already has. Otherwise each transfer would undo changes made in Anki
        # and bring back cards that were deleted there.
        self.state_file = folder / "sent.json"
        self.package = folder / "language-coach.apkg"
        # Never through a proxy: AnkiConnect runs on this computer. A sync with AnkiWeb may take a while.
        self.client = client or httpx.Client(timeout=httpx.Timeout(60, connect=3), trust_env=False)
        self.problem = ""

    def _request(self, action: str, **params):
        try:
            response = self.client.post(self.url, json={"action": action, "version": 6, "params": params})
            reply = response.json()
            error, result = reply["error"], reply["result"]
        except httpx.ConnectError as exc:
            raise AnkiError(NOT_RUNNING) from exc
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            raise AnkiError("Anki did not answer correctly. Please check whether it is waiting for an input.") from exc
        if error:
            raise AnkiError(str(error))
        return result

    def _sent(self) -> dict[str, str]:
        try:
            return json.loads(self.state_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}  # Everything is sent again, which is harmless.

    def pending(self, db: Session) -> dict[str, tuple[str, Vocabulary]]:
        """Return new and changed words by their Anki id, together with a checksum of their text."""
        sent, words = self._sent(), {}
        for word in db.scalars(select(Vocabulary).order_by(Vocabulary.id)):
            guid = card_guid(word)
            checksum = hashlib.sha256(json.dumps(card_fields(word)).encode()).hexdigest()
            if sent.get(guid) != checksum:
                words[guid] = (checksum, word)
        return words

    def transfer(self, db: Session) -> int:
        """Send new and changed words to Anki and start its sync with AnkiWeb. Return their number."""
        words = self.pending(db)
        if not words:
            self.problem = ""
            return 0
        package = build_deck(word for _, word in words.values())
        db.rollback()  # Do not keep a transaction open while waiting for Anki.
        try:
            self._request("version")
            self.package.parent.mkdir(parents=True, exist_ok=True)
            self.package.write_bytes(package)
            if self._request("importPackage", path=str(self.package)) is not True:
                raise AnkiError("Anki could not import the words. Please check that a profile is open.")
        except AnkiError as exc:
            self.problem = str(exc)
            raise
        sent = self._sent() | {guid: checksum for guid, (checksum, _) in words.items()}
        self.state_file.write_text(json.dumps(sent), encoding="utf-8")
        logger.info("Sent %d words to Anki", len(words))
        self.problem = ""
        try:
            self._request("sync")
        except AnkiError as exc:
            # Not repeated: the cards are in Anki, which also syncs when it is opened or closed.
            self.problem = f"The words are in Anki, but the sync with AnkiWeb failed: {exc}"
            logger.warning(self.problem)
        return len(words)


async def keep_in_sync(anki: AnkiSync, open_session) -> None:
    """Look for changes regularly. This covers every way a word can be added or edited."""
    def transfer():
        with open_session() as db:
            anki.transfer(db)
    while True:
        try:
            await asyncio.to_thread(transfer)
        except AnkiError as exc:
            logger.debug("Anki transfer postponed: %s", exc)
        except Exception:
            logger.exception("Anki transfer failed")
        await asyncio.sleep(INTERVAL_SECONDS)
