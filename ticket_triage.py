#!/usr/bin/env python3
"""ticket_triage.py - Classify and prioritize support tickets.

A help-desk task: an inbox of incoming tickets needs to be sorted into
categories (password, access, network, hardware, software) and given a
priority so the most urgent work surfaces first. This classifies tickets
from a synthetic CSV using transparent keyword rules - no ML, no external
services - so the reasoning is auditable.

Usage:
    python ticket_triage.py sample_data/tickets.csv
    python ticket_triage.py sample_data/tickets.csv --json

Ticket CSV columns:
    id, subject, body            (body optional)
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

# Category keyword rules. Order matters: first category with a match wins,
# except priority signals are evaluated separately below.
CATEGORY_RULES: list[tuple[str, list[str]]] = [
    ("password", ["password", "passwd", "reset", "locked out", "lockout",
                  "can't log in", "cant log in", "forgot my", "mfa", "2fa",
                  "authenticator"]),
    ("access", ["access", "permission", "permissions", "shared drive",
                "folder", "vpn access", "onboard", "offboard", "new hire",
                "disable account", "group membership", "license"]),
    ("network", ["network", "wifi", "wi-fi", "internet", "vpn", "dns",
                 "ip address", "ethernet", "no connection", "can't connect",
                 "slow connection", "outage"]),
    ("hardware", ["laptop", "monitor", "keyboard", "mouse", "printer",
                  "docking", "dock", "battery", "screen", "won't turn on",
                  "wont turn on", "blue screen", "bsod", "overheating",
                  "headset", "webcam"]),
    ("software", ["install", "update", "excel", "word", "outlook", "office",
                  "teams", "zoom", "application", "app crash", "crashing",
                  "error", "license key", "software", "browser"]),
]

# Priority signals (highest wins).
P1_KEYWORDS = ["outage", "down", "cannot work", "can't work", "whole team",
               "everyone", "critical", "urgent", "security", "breach",
               "phishing", "ransomware", "ceo", "payroll"]
P2_KEYWORDS = ["locked out", "lockout", "can't log in", "cant log in",
               "no connection", "can't connect", "won't turn on",
               "wont turn on", "blue screen", "bsod", "deadline", "asap"]

PRIORITY_LABELS = {1: "P1-Critical", 2: "P2-High", 3: "P3-Normal", 4: "P4-Low"}


@dataclass
class Triage:
    ticket_id: str
    subject: str
    category: str
    priority: int
    matched: list[str]

    @property
    def priority_label(self) -> str:
        return PRIORITY_LABELS[self.priority]


def _find(text: str, keywords: list[str]) -> list[str]:
    hits = []
    for kw in keywords:
        # word-ish match; allow phrases
        pattern = re.escape(kw)
        if re.search(pattern, text):
            hits.append(kw)
    return hits


def classify(subject: str, body: str = "") -> Triage:
    text = f"{subject} {body}".lower()

    category = "software"  # sensible default bucket
    matched: list[str] = []
    for name, keywords in CATEGORY_RULES:
        hits = _find(text, keywords)
        if hits:
            category = name
            matched = hits
            break
    else:
        category = "uncategorized"

    p1 = _find(text, P1_KEYWORDS)
    p2 = _find(text, P2_KEYWORDS)
    if p1:
        priority = 1
    elif p2:
        priority = 2
    elif category == "uncategorized":
        priority = 4
    else:
        priority = 3

    return Triage(ticket_id="", subject=subject, category=category,
                  priority=priority, matched=sorted(set(matched + p1 + p2)))


def load_tickets(path: str | Path) -> list[dict]:
    with Path(path).open(newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def triage_file(path: str | Path) -> list[Triage]:
    out: list[Triage] = []
    for row in load_tickets(path):
        t = classify(row.get("subject", ""), row.get("body", ""))
        t.ticket_id = str(row.get("id", "")).strip()
        out.append(t)
    return out


def format_report(results: list[Triage]) -> str:
    by_cat: dict[str, int] = {}
    by_pri: dict[str, int] = {}
    for r in results:
        by_cat[r.category] = by_cat.get(r.category, 0) + 1
        by_pri[r.priority_label] = by_pri.get(r.priority_label, 0) + 1

    lines = ["IT Support Toolkit - Ticket Triage",
             "=" * 36,
             f"Tickets: {len(results)}"]
    lines.append("By category: " + ", ".join(
        f"{k}={v}" for k, v in sorted(by_cat.items())))
    lines.append("By priority: " + ", ".join(
        f"{k}={v}" for k, v in sorted(by_pri.items())))
    lines.append("")
    # Sorted most-urgent first
    for r in sorted(results, key=lambda x: (x.priority, x.ticket_id)):
        lines.append(f"  {r.priority_label:<12} {r.category:<13} "
                     f"#{r.ticket_id:<5} {r.subject}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Classify and prioritize tickets.")
    parser.add_argument("tickets_file", help="Path to tickets .csv")
    parser.add_argument("--json", action="store_true", help="Emit JSON instead of text")
    args = parser.parse_args(argv)

    results = triage_file(args.tickets_file)

    if args.json:
        print(json.dumps([
            {"id": r.ticket_id, "subject": r.subject, "category": r.category,
             "priority": r.priority, "priority_label": r.priority_label,
             "matched": r.matched}
            for r in results], indent=2))
    else:
        print(format_report(results))
    return 0


if __name__ == "__main__":
    sys.exit(main())
