
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "denialiq.db"
INDEX_NAME = "ix_document_claim_links_claim_id"

connection = sqlite3.connect(DB_PATH)

try:
    connection.execute("BEGIN")

    indexes = connection.execute(
        "PRAGMA index_list(document_claim_links)"
    ).fetchall()

    target_index = next(
        (index for index in indexes if index[1] == INDEX_NAME),
        None,
    )

    if target_index and target_index[2]:
        connection.execute(
            f'DROP INDEX "{INDEX_NAME}"'
        )

    connection.execute(
        f'CREATE INDEX IF NOT EXISTS "{INDEX_NAME}" '
        'ON document_claim_links (claim_id)'
    )

    connection.commit()

    print("Document link migration completed.")

    print("\nUpdated indexes:")
    for index in connection.execute(
        "PRAGMA index_list(document_claim_links)"
    ).fetchall():
        print(index)

    print("\nExisting records:")
    print(
        "Extractions:",
        connection.execute(
            "SELECT COUNT(*) FROM document_extractions"
        ).fetchone()[0],
    )
    print(
        "Links:",
        connection.execute(
            "SELECT COUNT(*) FROM document_claim_links"
        ).fetchone()[0],
    )

except Exception:
    connection.rollback()
    raise

finally:
    connection.close()
