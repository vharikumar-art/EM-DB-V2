import pandas as pd

from app.utils.csv_utils import validate_and_clean_rows
from app.utils.domain_mapper import DomainClassifier, map_domain


def test_domain_classifier_applies_prefix_stripping_and_earliest_match():
    classifier = DomainClassifier()

    assert classifier.classify(
        "Department of Artificial Intelligence and Machine Learning"
    ) == ("Artificial Intelligence", "ARTIFICIAL INTELLIGENCE", "strong")


def test_domain_classifier_uses_fallback_and_unspecified_rules():
    classifier = DomainClassifier()

    assert classifier.classify("Engineering") == (
        "General Engineering",
        "ENGINEERING",
        "weak",
    )
    assert classifier.classify("https://example.org") == ("Unspecified", "", "none")
    assert classifier.classify("") == ("Unspecified", "", "none")


def test_domain_classifier_resolves_ambiguous_keywords_with_specific_phrases():
    classifier = DomainClassifier()
    expected_domains = {
        "ultrasound signal processing": "Signal Processing",
        "electrochemistry": "Chemistry",
        "nuclear physics": "Physics",
        "nuclear energy": "Renewable Energy",
        "six sigma manufacturing": "Mechanical Engineering",
        "six sigma statistical process control": "Statistics",
        "plant biology": "Biology",
        "plant breeding": "Agriculture",
        "biophysics": "Physics",
        "molecular biology": "Biology",
        "molecular chemistry": "Chemistry",
        "crystal chemistry": "Chemistry",
        "crystal materials": "Materials Science",
        "chaos theory": "Mathematics",
        "algorithm design": "Computer Science",
        "stochastic process": "Statistics",
        "stochastic differential equation": "Mathematics",
        "security studies": "Social Sciences",
        "cybersecurity": "Cybersecurity",
        "software-defined networking": "Networking",
        "e-learning platform": "Education",
        "e-commerce platform": "Business Management",
        "quantum chemistry": "Chemistry",
        "quantum computing": "Computer Architecture",
        "atomic spectroscopy": "Chemistry",
        "starting a research project": "Unspecified",
    }

    for text, expected_domain in expected_domains.items():
        assert classifier.classify(text)[0] == expected_domain


def test_domain_classifier_uses_weak_fallback_for_generic_terms():
    classifier = DomainClassifier()

    assert classifier.classify("classification") == (
        "Machine Learning",
        "CLASSIFICATION",
        "weak",
    )
    assert classifier.classify("software") == (
        "Software Engineering",
        "SOFTWARE",
        "weak",
    )


def test_map_domain_preserves_unmatched_input_and_blank_values():
    raw_domain = "Department of Rare Research Discipline"

    assert DomainClassifier().classify(raw_domain) == ("Unspecified", "", "none")
    assert map_domain(raw_domain) == raw_domain
    assert map_domain(None) == ""
    assert map_domain("  ") == ""


def test_upload_accepts_rows_without_a_domain_column():
    df = pd.DataFrame([{"email": "researcher@example.org"}])

    valid_rows, invalid_rows = validate_and_clean_rows(df)

    assert valid_rows[0]["domain"] == ""
    assert invalid_rows == []


def test_upload_maps_domain_without_changing_domain_group_processing():
    df = pd.DataFrame(
        [
            {
                "email": "researcher@example.org",
                "domain": "Department of Artificial Intelligence and Machine Learning",
                "fieldCategory": "IT & Agriculture",
            }
        ]
    )

    valid_rows, invalid_rows = validate_and_clean_rows(df)

    assert valid_rows[0]["domain"] == "Artificial Intelligence"
    assert valid_rows[0]["domain_group"] == ["IT", "Agriculture"]
    assert invalid_rows == []
