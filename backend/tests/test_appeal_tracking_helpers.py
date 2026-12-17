from datetime import date, timedelta
from types import SimpleNamespace

from app.api.routes.appeals import _is_overdue


def test_follow_up_is_overdue_when_date_is_before_today():
    appeal = SimpleNamespace(
        follow_up_date=date.today() - timedelta(days=2),
        status="submitted_user_reported",
    )
    assert _is_overdue(appeal) is True


def test_follow_up_is_not_overdue_when_date_is_today():
    appeal = SimpleNamespace(
        follow_up_date=date.today(),
        status="submitted_user_reported",
    )
    assert _is_overdue(appeal) is False


def test_terminal_appeal_is_not_overdue():
    appeal = SimpleNamespace(
        follow_up_date=date.today() - timedelta(days=2),
        status="rejected",
    )
    assert _is_overdue(appeal) is False


def test_missing_follow_up_date_is_not_overdue():
    appeal = SimpleNamespace(
        follow_up_date=None,
        status="submitted_user_reported",
    )
    assert _is_overdue(appeal) is False
