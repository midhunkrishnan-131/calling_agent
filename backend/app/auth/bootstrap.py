"""Safe local Owner account bootstrap CLI (never hardcodes a default password)."""

import argparse
import getpass
import sys

from app.services.auth_service import AuthService, DuplicateAccountError


def main() -> int:
    parser = argparse.ArgumentParser(description="Bootstrap a local Diya AI 2.0 Owner account.")
    parser.add_argument("--username", default="owner", help="Local owner username")
    parser.add_argument("--email", default="owner@local.dev", help="Local owner email")
    parser.add_argument("--password", default=None, help="Password (prompts securely if omitted)")
    args = parser.parse_args()

    password = args.password or getpass.getpass("Enter Owner password (min 8 chars): ")
    if len(password) < 8:
        print("Error: Password must be at least 8 characters.", file=sys.stderr)
        return 1

    service = AuthService()
    try:
        account = service.create_account(
            username=args.username,
            email=args.email,
            password=password,
            role="owner",
            actor_username="cli_bootstrap",
        )
        print(f"Created local Owner account: {account.username} ({account.account_id})")
        return 0
    except DuplicateAccountError as exc:
        print(f"Notice: {exc}")
        return 0


if __name__ == "__main__":
    sys.exit(main())
