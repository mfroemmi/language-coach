from .base import AIProvider, T


class MockProvider(AIProvider):
    async def reply(self, system: str, messages: list[dict[str, str]]) -> str:
        last_user = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
        return ("This is the local demo provider. Configure a real AI provider to enable "
                "conversation analysis.\n\nYou wrote: “" + last_user + "”")

    async def structured(self, system: str, messages: list[dict[str, str]], output: type[T]) -> T:
        # An empty result: the demo provider must not invent corrections.
        empty = {name: "" if field.annotation is str else [] for name, field in output.model_fields.items()}
        return output.model_validate(empty)
