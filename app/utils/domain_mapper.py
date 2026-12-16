import json
import re
from functools import lru_cache
from pathlib import Path


class DomainClassifier:
    def __init__(self, rules_path: Path | None = None) -> None:
        path = rules_path or Path(__file__).with_name("domain_mapping_rules.json")
        with path.open(encoding="utf-8") as rules_file:
            config = json.load(rules_file)

        def compile_rules(items: list[dict]) -> list[tuple[str, list[re.Pattern[str]]]]:
            return [
                (item["name"], [re.compile(pattern) for pattern in item["patterns"]])
                for item in items
            ]

        self.domains = compile_rules(config["domains"])
        self.low_priority = compile_rules(config.get("low_priority", []))
        self.generic = compile_rules(config.get("generic", []))
        strip_prefixes = config.get("strip_prefixes")
        self.strip = re.compile(strip_prefixes) if strip_prefixes else None
        url_pattern = config.get("url_pattern")
        self.url_pattern = (
            re.compile(url_pattern, re.IGNORECASE) if url_pattern else None
        )
        unspecified_pattern = config.get("unspecified_pattern")
        self.unspecified = (
            re.compile(unspecified_pattern) if unspecified_pattern else None
        )
        self.unspecified_label = config.get("unspecified_label", "Unspecified")

    def classify(self, text: str | None) -> tuple[str, str, str]:
        """Return the domain label, matched keyword, and confidence."""
        if text is None or not str(text).strip():
            return self.unspecified_label, "", "none"

        normalized = str(text).upper().strip()
        if self.strip:
            normalized = self.strip.sub("", normalized)

        best: tuple[tuple[int, int, int], str, str] | None = None
        for domain_index, (name, patterns) in enumerate(self.domains):
            for pattern_index, pattern in enumerate(patterns):
                match = pattern.search(normalized)
                if match:
                    position = (match.start(), domain_index, pattern_index)
                    if best is None or position < best[0]:
                        best = (position, name, match.group(0).strip())

        if best:
            return best[1], best[2], "strong"
        if self.unspecified and self.unspecified.search(normalized):
            return self.unspecified_label, "", "none"

        for name, patterns in self.low_priority + self.generic:
            for pattern in patterns:
                match = pattern.search(normalized)
                if match:
                    return name, match.group(0).strip(), "weak"

        return self.unspecified_label, "", "none"


@lru_cache(maxsize=1)
def get_domain_classifier() -> DomainClassifier:
    return DomainClassifier()


def map_domain(text: str | None) -> str:
    classifier = get_domain_classifier()
    if text and classifier.url_pattern and classifier.url_pattern.search(text):
        return ""

    label, _, confidence = classifier.classify(text)
    if confidence == "none":
        return text.strip() if text else ""
    return label
