#!/usr/bin/env python3
"""health_check.py - Endpoint health report from a synthetic inventory.

A help-desk task: before (or during) a support call you want a quick
pass/warn/fail picture of a machine - free disk space, whether critical
services are running, and how long it has been up (a box that never reboots
or one that just crashed both matter).

On a real machine this data is collected by scripts/Get-SystemSnapshot.ps1.
Here we read an equivalent synthetic inventory.json so the logic is portable
and testable.

Usage:
    python health_check.py sample_data/inventory.json
    python health_check.py sample_data/inventory.json --json

Inventory record per host:
    hostname, disk_free_gb, disk_total_gb, uptime_hours,
    services: { "<name>": "running"|"stopped", ... },
    critical_services: ["<name>", ...]
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

# Thresholds (percent free disk space)
DISK_FAIL_PCT = 5.0
DISK_WARN_PCT = 15.0
# Uptime (hours) - too long without reboot is a warn
UPTIME_WARN_HOURS = 24 * 30  # 30 days


@dataclass
class HostResult:
    hostname: str
    status: str = "PASS"          # PASS | WARN | FAIL
    checks: list[str] = field(default_factory=list)

    def add(self, level: str, message: str) -> None:
        self.checks.append(f"[{level}] {message}")
        order = {"PASS": 0, "WARN": 1, "FAIL": 2}
        if order[level] > order[self.status]:
            self.status = level


def check_host(host: dict) -> HostResult:
    res = HostResult(hostname=str(host.get("hostname", "unknown")))

    total = float(host.get("disk_total_gb", 0) or 0)
    free = float(host.get("disk_free_gb", 0) or 0)
    if total > 0:
        pct = free / total * 100
        msg = f"disk {free:.0f}/{total:.0f} GB free ({pct:.1f}%)"
        if pct < DISK_FAIL_PCT:
            res.add("FAIL", msg)
        elif pct < DISK_WARN_PCT:
            res.add("WARN", msg)
        else:
            res.add("PASS", msg)
    else:
        res.add("WARN", "disk size unknown")

    services = host.get("services", {}) or {}
    critical = host.get("critical_services", []) or []
    for svc in critical:
        state = str(services.get(svc, "missing")).lower()
        if state == "running":
            res.add("PASS", f"service '{svc}' running")
        else:
            res.add("FAIL", f"critical service '{svc}' {state}")

    uptime = float(host.get("uptime_hours", 0) or 0)
    if uptime > UPTIME_WARN_HOURS:
        res.add("WARN", f"uptime {uptime / 24:.1f} days (no recent reboot)")
    elif uptime < 1:
        res.add("WARN", f"uptime {uptime:.1f}h (recently rebooted/crashed?)")
    else:
        res.add("PASS", f"uptime {uptime / 24:.1f} days")

    return res


def load_inventory(path: str | Path) -> list[dict]:
    # utf-8-sig tolerates a BOM (PowerShell 5.1 Out-File writes one).
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if isinstance(data, dict):
        data = data.get("hosts", [])
    return list(data)


def format_report(results: list[HostResult]) -> str:
    counts = {"PASS": 0, "WARN": 0, "FAIL": 0}
    for r in results:
        counts[r.status] += 1
    lines = ["IT Support Toolkit - Endpoint Health Check",
             "=" * 44,
             f"Hosts: {len(results)}  |  PASS: {counts['PASS']}  "
             f"WARN: {counts['WARN']}  FAIL: {counts['FAIL']}",
             ""]
    for r in results:
        lines.append(f"{r.status:<4} {r.hostname}")
        for c in r.checks:
            lines.append(f"       {c}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Endpoint health check.")
    parser.add_argument("inventory_file", help="Path to inventory .json")
    parser.add_argument("--json", action="store_true", help="Emit JSON instead of text")
    args = parser.parse_args(argv)

    hosts = load_inventory(args.inventory_file)
    results = [check_host(h) for h in hosts]

    if args.json:
        print(json.dumps(
            [{"hostname": r.hostname, "status": r.status, "checks": r.checks}
             for r in results], indent=2))
    else:
        print(format_report(results))

    # Non-zero exit if anything failed, so this is usable in automation.
    return 1 if any(r.status == "FAIL" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
