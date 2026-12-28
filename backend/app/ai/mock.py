from .base import AIProvider

class MockProvider(AIProvider):
    async def reply(self, messages: list[dict[str, str]]) -> str:
        last_user = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
        return ("This is the local demo provider. Configure a real AI provider to enable "
                "conversation analysis.\n\nYou wrote: “" + last_user + "”")
