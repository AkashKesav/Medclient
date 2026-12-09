import pytest

from app.core.dependencies import get_current_user


class FakeDB:
    def get(self, *_a, **_k):
        return None


def _call_with_sub(sub):
    # Exercise the real dependency body with a stub db.
    return get_current_user(token=_Token(sub), db=FakeDB())


class _Token:
    def __init__(self, sub):
        self._sub = sub


def _make(sub):
    # Patch decode_access_token inside the module under test.
    import app.core.dependencies as deps

    orig = deps.decode_access_token
    deps.decode_access_token = lambda _t: {"sub": sub}
    try:
        return get_current_user(token="x", db=FakeDB())
    finally:
        deps.decode_access_token = orig


def test_non_numeric_subject_returns_401():
    with pytest.raises(Exception) as exc:
        _make("not-a-number")
    assert getattr(exc.value, "status_code", None) == 401


def test_out_of_range_subject_returns_401():
    with pytest.raises(Exception) as exc:
        _make("999999999999999999999")
    assert getattr(exc.value, "status_code", None) == 401


def test_value_beyond_postgres_int_range_returns_401():
    # int() parses fine but exceeds the Postgres integer column, which used to 500.
    with pytest.raises(Exception) as exc:
        _make("4294967296")
    assert getattr(exc.value, "status_code", None) == 401


def test_zero_and_negative_subjects_return_401():
    for sub in (0, -5):
        with pytest.raises(Exception) as exc:
            _make(sub)
        assert getattr(exc.value, "status_code", None) == 401


def test_missing_subject_returns_401():
    import app.core.dependencies as deps

    orig = deps.decode_access_token
    deps.decode_access_token = lambda _t: {}
    try:
        with pytest.raises(Exception) as exc:
            get_current_user(token="x", db=FakeDB())
        assert getattr(exc.value, "status_code", None) == 401
    finally:
        deps.decode_access_token = orig


def test_unknown_user_returns_401():
    with pytest.raises(Exception) as exc:
        _make(12345)
    assert getattr(exc.value, "status_code", None) == 401
