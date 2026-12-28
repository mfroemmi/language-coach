from abc import ABC, abstractmethod

class AIProvider(ABC):
    @abstractmethod
    async def reply(self, messages: list[dict[str, str]]) -> str:
        raise NotImplementedError
