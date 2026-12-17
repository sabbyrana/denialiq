
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "denialiq.db"

connection = sqlite3.connect(DB_PATH)

try:
    connection.execute("BEGIN")

    columns = {
        row[1]
        for row in connection.execute(
            "PRAGMA table_info(document_extractions)"
        ).fetchall()
    }

    if "field_evidence" not in columns:
        connection.execute(
            """
            ALTER TABLE document_extractions
            ADD COLUMN field_evidence JSON NOT NULL DEFAULT '{}'
            """
        )

    if "page_metadata" not in columns:
        connection.execute(
            """
            ALTER TABLE document_extractions
            ADD COLUMN page_metadata JSON NOT NULL DEFAULT '{}'
            """
        )

    connection.commit()

    print("Document evidence migration successful.")

    print("\nUpdated columns:")
    for column in connection.execute(
        "PRAGMA table_info(document_extractions)"
    ).fetchall():
        print(column)

    print("\nExisting extraction records:")
    print(
        connection.execute(
            "SELECT COUNT(*) FROM document_extractions"
        ).fetchone()[0]
    )

except Exception:
    connection.rollback()
    raise

finally:
    connection.close()
