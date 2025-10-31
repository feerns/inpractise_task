from models import Toc, Counts, Qa


class DataQA:
    def __init__(self, toc_data: Toc, counts: Counts):
        self.toc_data = toc_data
        self.counts = counts

    def validate_data(self) -> Qa:
        """
        Validates the TOC data structure for completeness and correctness.

        :return: A dictionary with validation results.
        """
        results = {
            "toc_found": bool(self.toc_data.parts or self.toc_data.appendix),  # if we have at least 1 content, we can say we found ToC
            "notes_found": self.counts.notes > 0,
            "counts": {
                "notes": self.counts.notes,
                "tables": self.counts.tables
            },
            "confidence": self._calculate_confidence()
        }
        return Qa.model_validate(results)

    def _calculate_confidence(self):
        """
        Heuristic calculation of confidence score based on data completeness.
        :return:
        """
        score = 0.0

        # For our confidence, we need to have all content sections
        if self.toc_data.parts:
            score += 0.25
        if self.toc_data.appendix:
            score += 0.25
        if self.toc_data.preface:
            score += 0.1

        # We need to have at least one item per part section
        if all(part.items for part in self.toc_data.parts):
            score += 0.3

        if self.counts.notes > 0:
            score += 0.1

        return min(score, 1.0)
