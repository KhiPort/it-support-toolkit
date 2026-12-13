#!/usr/bin/env python3
"""user_audit.py - Audit local user accounts and flag risky ones.

A help-desk/IT-support task: on a fresh machine or during an access review you
need to know which local accounts are stale, which never logged in, and which
hold administrator rights. On a real Windows box this data comes from parsing
`net user` / `net localgroup administrators` output. To keep this tool portable
and testable, it reads an equivalent synthetic export (CSV or JSON) instead.

Usage:
    python user_audit.py sample_data/accounts.csv
    python user_audit.py sample_data/accounts.csv --stale-days 90 --json

Each account record is expected to have:
    username, is_admin (bool/true/false/1/0), enabled (bool),
    last_logon (ISO date 'YYYY-MM-DD' or empty for "never")
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path


@dataclass
class Account:
    username: str
    is_admin: bool
    enabled: bool
    last_logon: date | None  # None == never logged in


def _parse_bool(value) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "y", "enabled"}


def _parse_date(value) -> date | None:
    value = (str(value) if value is not None else "").strip()
    if not value or value.lower() in {"never", "none", "null"}:
        return None
    return datetime.strptime(value, "%Y-%m-%d").date()


def load_accounts(path: str | Path) -> list[Account]:
    """Load accounts from a .csv or .json file."""
    path = Path(path)
    raw: list[dict]
    if path.suffix.lower() == ".json":
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
    else:
        with path.open(newline="", encoding="utf-8-sig") as fh:
            raw = list(csv.DictReader(fh))

    accounts: list[Account] = []
    for row in raw:
        accounts.append(
            Account(
                username=str(row["username"]).strip(),
                is_admin=_parse_bool(row.get("is_admin", False)),
                enabled=_parse_bool(row.get("enabled", True)),
                last_logon=_parse_date(row.get("last_logon", "")),
            )
        )
    return accounts


@dataclass
class AuditResult:
    account: Account
    flags: list[str] = field(default_factory=list)


def audit(accounts: list[Account], stale_days: int = 90,
          today: date | None = None) -> list[AuditResult]:
    """Flag each account. Flags: never-logged-in, stale, disabled-admin,
    enabled-admin, stale-admin."""
    today = today or date.today()
    results: list[AuditResult] = []
    for acct in accounts:
        flags: list[str] = []
        if acct.last_logon is None:
            flags.append("never-logged-in")
        else:
            age = (today - acct.last_logon).days
            if age > stale_days:
                flags.append(f"stale ({age}d since logon)")
        if acct.is_admin:
            flags.append("admin")
            if not acct.enabled:
                flags.append("disabled-admin")
            if acct.last_logon is not None and (today - acct.last_logon).days > stale_days:
                flags.append("stale-admin")
            if acct.last_logon is None:
                flags.append("never-used-admin")
        results.append(AuditResult(account=acct, flags=flags))
    return results


def format_report(results: list[AuditResult]) -> str:
    lines = ["IT Support Toolkit - User Account Audit",
             "=" * 42]
    flagged = [r for r in results if r.flags]
    lines.append(f"Total accounts: {len(results)}  |  Flagged: {len(flagged)}")
    lines.append("")
    for r in results:
        status = "OK" if not r.flags else "; ".join(r.flags)
        marker = "    " if not r.flags else "  ! "
        logon = r.account.last_logon.isoformat() if r.account.last_logon else "never"
        lines.append(f"{marker}{r.account.username:<16} last_logon={logon:<12} {status}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit local user accounts.")
    parser.add_argument("accounts_file", help="Path to accounts .csv or .json")
    parser.add_argument("--stale-days", type=int, default=90,
                        help="Days since last logon to consider stale (default 90)")
    parser.add_argument("--json", action="store_true", help="Emit JSON instead of text")
    args = parser.parse_args(argv)

    accounts = load_accounts(args.accounts_file)
    results = audit(accounts, stale_days=args.stale_days)

    if args.json:
        payload = [
            {
                "username": r.account.username,
                "is_admin": r.account.is_admin,
                "enabled": r.account.enabled,
                "last_logon": r.account.last_logon.isoformat() if r.account.last_logon else None,
                "flags": r.flags,
            }
            for r in results
        ]
        print(json.dumps(payload, indent=2))
    else:
        print(format_report(results))
    return 0


if __name__ == "__main__":
    sys.exit(main())
