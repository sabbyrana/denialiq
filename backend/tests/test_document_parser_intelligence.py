from app.services.document_parser import (
    _assess_page_quality,
    _find_duplicate_pages,
)


def test_empty_page_is_unreadable():
    result = _assess_page_quality("")
    assert result["quality_status"] == "unreadable"
    assert result["quality_score"] == 0


def test_short_page_is_flagged_for_review():
    result = _assess_page_quality("Claim denied.")
    assert result["quality_status"] == "low_quality"


def test_substantial_text_is_usable():
    text = (
        "The insurance claim was reviewed and denied because the "
        "submitted medical documentation did not establish medical "
        "necessity under the applicable payer coverage policy. "
        "Additional clinical records and supporting evidence are "
        "required for reconsideration of this determination."
    )
    result = _assess_page_quality(text)
    assert result["quality_status"] == "usable"
    assert result["quality_score"] >= 55


def test_exact_duplicate_pages_are_detected():
    pages = [
        {"page": 1, "text": "Claim denied for missing records."},
        {"page": 2, "text": "  CLAIM DENIED FOR MISSING RECORDS. "},
        {"page": 3, "text": "Different page with other evidence."},
    ]

    duplicates = _find_duplicate_pages(pages)

    assert duplicates == [
        {"page": 2, "duplicate_of_page": 1}
    ]
    assert pages[1]["duplicate_of_page"] == 1
    assert pages[0]["duplicate_of_page"] is None


def test_empty_pages_are_not_marked_as_duplicates():
    pages = [
        {"page": 1, "text": ""},
        {"page": 2, "text": "   "},
    ]

    assert _find_duplicate_pages(pages) == []
