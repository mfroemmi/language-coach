import json

from app.services.correction import Analysis


def make_analysis(**fields) -> Analysis:
    empty = {"corrected_text": "", "german_words": [], "errors": [], "style_suggestions": [], "alternatives": [],
             "positives": [], "vocabulary": []}
    return Analysis.model_validate_json(json.dumps(empty | fields))


class FakeProvider:
    """Records requests and returns a prepared analysis."""

    def __init__(self, **analysis):
        self.analysis = make_analysis(**analysis)
        self.requests = []

    async def reply(self, system, messages):
        self.requests.append((system, messages))
        return "Nice! What did you do next?"

    async def structured(self, system, messages, output):
        assert output is Analysis
        self.requests.append((system, messages))
        return self.analysis
