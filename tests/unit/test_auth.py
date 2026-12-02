from app.core.auth import ROLE_RANK, _normalize_role


def test_normalize_role_defaults_unknown_to_viewer():
    assert _normalize_role(None) == "viewer"
    assert _normalize_role("") == "viewer"
    assert _normalize_role("hacker") == "viewer"
    assert _normalize_role("Admin") == "admin"


def test_role_rank_ordering():
    assert ROLE_RANK["viewer"] < ROLE_RANK["operator"] < ROLE_RANK["admin"]
