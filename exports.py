from __future__ import annotations

from io import BytesIO, StringIO

import pandas as pd


EXPORT_COLUMNS = [
    "id",
    "first_name",
    "last_name",
    "title",
    "company",
    "linkedin_url",
    "email",
    "location",
    "source",
    "notes",
    "relevance_score",
    "category",
    "status",
    "connection_message",
    "long_message",
    "follow_up_message",
    "created_at",
    "updated_at",
]


def rows_to_dataframe(rows) -> pd.DataFrame:
    records = [dict(row) for row in rows]
    return pd.DataFrame(records, columns=EXPORT_COLUMNS)


def to_csv_bytes(rows) -> bytes:
    buffer = StringIO()
    rows_to_dataframe(rows).to_csv(buffer, index=False)
    return buffer.getvalue().encode("utf-8-sig")


def to_xlsx_bytes(rows) -> bytes:
    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        rows_to_dataframe(rows).to_excel(writer, index=False, sheet_name="Contacts")
    return buffer.getvalue()
