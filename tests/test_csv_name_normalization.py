import pandas as pd

from app.utils.csv_utils import validate_and_clean_rows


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
