import json
import re
from unittest.mock import MagicMock

import pytest

from scripts import seed_users as s


def write(tmp_path, rows):
    p = tmp_path / "users.jsonl"
    p.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    return p


USER = {"user_id": "u001", "email": "a@x.com", "role": "hr", "tenant_id": "enterprise"}


def test_load_users_validates(tmp_path):
    assert s.load_users(write(tmp_path, [USER])) == [USER]
    with pytest.raises(SystemExit):
        s.load_users(write(tmp_path, [{**USER, "role": "boss"}]))
    with pytest.raises(SystemExit):
        s.load_users(write(tmp_path, [{**USER, "tenant_id": "other"}]))
    with pytest.raises(SystemExit):
        s.load_users(write(tmp_path, [USER, {**USER, "user_id": "u002"}]))  # same email


def test_password_meets_pool_policy():
    for _ in range(50):
        p = s.make_password()
        assert len(p) >= 12
        assert re.search("[A-Z]", p) and re.search("[a-z]", p)
        assert re.search(r"\d", p) and re.search(r"[^A-Za-z0-9]", p)


def test_seed_creates_missing_and_is_idempotent():
    client = MagicMock()

    class NotFound(Exception):
        pass

    client.exceptions.UserNotFoundException = NotFound
    client.admin_get_user.side_effect = [NotFound(), None]
    created = s.seed(
        client, "pool", [USER, {**USER, "user_id": "u002", "email": "b@x.com"}]
    )
    assert list(created) == ["u001"]  # u002 already existed
    create = client.admin_create_user.call_args.kwargs
    assert {"Name": "custom:tenant_id", "Value": "enterprise"} in create[
        "UserAttributes"
    ]
    assert (
        client.admin_add_user_to_group.call_count == 2
    )  # membership asserted for both
