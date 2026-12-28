from abc import ABC, abstractmethod
from typing import TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class AIProvider(ABC):
    """Knows how to talk to one AI service. Prompts and learning logic live in app/services."""

    @abstractmethod
    async def reply(self, system: str, messages: list[dict[str, str]]) -> str:
        """Return a free text answer."""

    @abstractmethod
    async def structured(self, system: str, messages: list[dict[str, str]], output: type[T]) -> T:
        """Return an answer that follows the given Pydantic model."""
