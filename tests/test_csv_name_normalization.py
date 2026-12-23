import pandas as pd

from app.email_master.model import build_email_master_document
from app.utils.csv_utils import parse_file_bytes, validate_and_clean_rows


def test_upload_removes_leading_honorifics_from_full_name():
    df = pd.DataFrame([
        {"email": "one@example.com", "fullName": "Dr. Yasmeen Sultana"},
        {"email": "two@example.com", "fullName": "mr Syed Muzammil Qadri"},
        {"email": "three@example.com", "fullName": "Prof. Dr. Khatibur Rub"},
        {"email": "four@example.com", "fullName": "Dravid Kumar"},
        {"email": "five@example.com", "fullName": "  Asha Devi  "},
    ])

    valid_rows, invalid_rows = validate_and_clean_rows(df)

    assert [row["fullName"] for row in valid_rows] == [
        "Yasmeen Sultana",
        "Syed Muzammil Qadri",
        "Khatibur Rub",
        "Dravid Kumar",
        "Asha Devi",
    ]
    assert invalid_rows == []


def test_upload_accepts_publisher_and_journal_fields():
    csv_bytes = (
        b"Email,University,University Link,Publisher,Journal Name,Journal Source Website,Google Scholar Link\n"
        b"author@example.com,Stanford University,https://www.stanford.edu,Springer Nature,Nature,https://nature.com,"
        b"https://scholar.google.com/citations?id=author"
    )

    df = parse_file_bytes(csv_bytes, "authors.csv")
    valid_rows, invalid_rows = validate_and_clean_rows(df)

    assert invalid_rows == []
    assert len(valid_rows) == 1
    row = valid_rows[0]
    assert row["university"] == "Stanford University"
    assert row["universityLink"] == "https://www.stanford.edu"
    assert row["publisher"] == "Springer Nature"
    assert row["journalName"] == "Nature"
    assert row["journalSourceWebsite"] == "https://nature.com"
    assert row["googleScholarLink"].endswith("id=author")

    document = build_email_master_document(
        upload_batch="batch_test",
        is_duplicate=False,
        uploaded_by="user-1",
        uploaded_by_name="Test User",
        row=row,
    )
    assert document["university"] == "Stanford University"
    assert document["universityLink"] == "https://www.stanford.edu"
    assert document["publisher"] == "Springer Nature"
    assert document["journalName"] == "Nature"
    assert document["journalSourceWebsite"] == "https://nature.com"
    assert document["googleScholarLink"].endswith("id=author")
