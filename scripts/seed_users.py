"""Create the ai-rag test users in Cognito from ai-rag-data's users.jsonl.

Each record is {"user_id", "email", "role", "tenant_id"}. The user name is the user_id
(sign-in by email alias works), the role becomes a group, and the tenant goes into
custom:tenant_id (immutable). Safe to re-run: existing users are skipped and only
their group membership is re-asserted.

    uv run python scripts/seed_users.py --users ../ai-rag-data/build/mini/users.jsonl \\
        --user-pool-id "$(aws ssm get-parameter --name /ai-rag/cognito/user-pool-id \\
        --query Parameter.Value --output text)"

Passwords are random, set permanent, and written to --passwords-out (git-ignored).
"""

from __future__ import annotations

import argparse
import json
import secrets
import string
import sys
from pathlib import Path

GROUPS = {"employee", "engineering", "sales", "hr", "exec"}
TENANTS = {"enterprise", "subsidiary"}


def load_users(path: Path) -> list[dict]:
    users = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    for u in users:
        missing = {"user_id", "email", "role", "tenant_id"} - u.keys()
        if missing:
            raise SystemExit(f"{u}: missing {sorted(missing)}")
        if u["role"] not in GROUPS:
            raise SystemExit(f"{u['user_id']}: unknown role {u['role']!r}")
        if u["tenant_id"] not in TENANTS:
            raise SystemExit(f"{u['user_id']}: unknown tenant {u['tenant_id']!r}")
    ids = [u["user_id"] for u in users]
    emails = [u["email"].lower() for u in users]
    if len(set(ids)) != len(ids) or len(set(emails)) != len(emails):
        raise SystemExit("user_id and email must be unique")
    return users


def make_password(length: int = 20) -> str:
    """Meets the pool policy: 12+ chars, upper, lower, digit, symbol."""
    pools = [
        string.ascii_uppercase,
        string.ascii_lowercase,
        string.digits,
        "!@#$%^&*()-_=+",
    ]
    chars = [secrets.choice(p) for p in pools]
    chars += [secrets.choice("".join(pools)) for _ in range(length - len(chars))]
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)


def seed(client, pool_id: str, users: list[dict]) -> dict[str, str]:
    """Create missing users and assert group membership. Returns {user_id: password} for new users."""
    created: dict[str, str] = {}
    for u in users:
        name = u["email"]  # pool signs in by email
        try:
            client.admin_get_user(UserPoolId=pool_id, Username=name)
        except client.exceptions.UserNotFoundException:
            client.admin_create_user(
                UserPoolId=pool_id,
                Username=name,
                UserAttributes=[
                    {"Name": "email", "Value": u["email"]},
                    {"Name": "email_verified", "Value": "true"},
                    {"Name": "custom:tenant_id", "Value": u["tenant_id"]},
                ],
                MessageAction="SUPPRESS",
            )
            password = make_password()
            client.admin_set_user_password(
                UserPoolId=pool_id, Username=name, Password=password, Permanent=True
            )
            created[u["user_id"]] = password
        client.admin_add_user_to_group(
            UserPoolId=pool_id, Username=name, GroupName=u["role"]
        )
    return created


def main(argv: list[str] | None = None) -> int:
    import boto3

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--users", type=Path, required=True)
    ap.add_argument("--user-pool-id", required=True)
    ap.add_argument("--region", default="us-east-1")
    ap.add_argument("--passwords-out", type=Path, default=Path("seed-passwords.json"))
    args = ap.parse_args(argv)

    users = load_users(args.users)
    client = boto3.client("cognito-idp", region_name=args.region)
    created = seed(client, args.user_pool_id, users)
    if created:
        existing = {}
        if args.passwords_out.exists():
            existing = json.loads(args.passwords_out.read_text())
        existing.update(created)
        args.passwords_out.write_text(json.dumps(existing, indent=2) + "\n")
        args.passwords_out.chmod(0o600)
    print(
        f"{len(users)} users processed, {len(created)} created, "
        f"{len(users) - len(created)} already existed"
    )
    if created:
        print(
            f"passwords for new users written to {args.passwords_out} (do not commit)"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
