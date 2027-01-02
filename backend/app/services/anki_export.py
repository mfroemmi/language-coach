"""Exports the vocabulary as an Anki deck that can be learned offline."""
import html
import io
from collections.abc import Iterable

import genanki

from ..models import Vocabulary

# Anki recognises the deck and the card layout by these numbers. Never change them:
# otherwise a new import would create duplicates instead of updating the existing cards.
DECK_ID = 1735689617
MODEL_ID = 1735689618

CSS = """
.card { font-family: sans-serif; font-size: 22px; line-height: 1.4; text-align: center; }
.term { font-size: 30px; font-weight: bold; }
.type, .description, .example { font-size: 18px; }
.type { opacity: .7; }
.example { font-style: italic; }
"""
DETAILS = """<p class="type">{{Type}}</p>
{{#Description}}<p class="description">{{Description}}</p>{{/Description}}
{{#Example}}<p class="example">{{Example}}</p>{{/Example}}"""


def _template(name: str, front: str, back: str) -> dict[str, str]:
    return {"name": name,
            "qfmt": f'<div class="term">{{{{{front}}}}}</div>',
            "afmt": f'{{{{FrontSide}}}}<hr id="answer"><div class="term">{{{{{back}}}}}</div>\n{DETAILS}'}


MODEL = genanki.Model(
    MODEL_ID, "Language Coach",
    fields=[{"name": name} for name in ("English", "German", "Type", "Description", "Example")],
    templates=[_template("English - German", "English", "German"), _template("German - English", "German", "English")],
    css=CSS)


def card_guid(word: Vocabulary) -> str:
    """Identify a word permanently, even after its text was edited.

    The id alone is not enough: SQLite may reuse it after the newest word was deleted.
    """
    return genanki.guid_for("language-coach", word.id, word.created_at.strftime("%Y-%m-%dT%H:%M:%S.%f"))


def card_fields(word: Vocabulary) -> list[str]:
    # Anki fields contain HTML, the vocabulary is plain text.
    return [html.escape(text, quote=False)
            for text in (word.english, word.german, word.word_type, word.description, word.example)]


def build_deck(words: Iterable[Vocabulary]) -> bytes:
    deck = genanki.Deck(DECK_ID, "Language Coach")
    for word in words:
        deck.add_note(genanki.Note(model=MODEL, fields=card_fields(word), guid=card_guid(word)))
    package = io.BytesIO()
    genanki.Package(deck).write_to_file(package)
    return package.getvalue()
