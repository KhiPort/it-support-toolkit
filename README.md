# IT Support Toolkit

A small, dependency-light toolkit of the kind a help-desk / IT-support
technician uses day to day: audit local user accounts, run endpoint health
checks, and triage an inbox of support tickets. Written in Python (standard
library only) with a real PowerShell companion for live Windows data.

> **Why this exists:** help-desk work is full of repetitive triage and review
> tasks - working through a queue of tickets, checking whether a machine is
> healthy before a call, and spotting stale or risky accounts during an access
> review. These scripts do that work consistently and leave an auditable trail
> instead of relying on memory.

## What's inside

| Tool | What it does |
| --- | --- |
| `user_audit.py` | Reads an accounts export (CSV or JSON) and flags accounts that **never logged in**, are **stale** (no logon in N days), or hold **administrator** rights (including stale/disabled admins). |
| `health_check.py` | Reads a host inventory (JSON) and produces a **PASS / WARN / FAIL** report on free disk space, critical services, and uptime. Exits non-zero if any host fails, so it drops into automation. |
| `ticket_triage.py` | Reads a tickets CSV and classifies each ticket into **password / access / network / hardware / software** using transparent keyword rules, assigns a **P1-P4 priority**, and prints a queue sorted most-urgent-first. |
| `scripts/Get-SystemSnapshot.ps1` | PowerShell companion that collects **real** local disk/service/uptime data on Windows and emits JSON in the exact shape `health_check.py` consumes. No-ops gracefully on non-Windows. |

## Requirements

- Python 3.10+ (standard library only - no pip installs needed to run the tools)
- `pytest` only if you want to run the test suite
- PowerShell 5.1+ for the snapshot script (Windows)

## Quick start

```bash
# Audit user accounts
python user_audit.py sample_data/accounts.csv
python user_audit.py sample_data/accounts.csv --stale-days 60 --json

# Endpoint health check
python health_check.py sample_data/inventory.json

# Ticket triage
python ticket_triage.py sample_data/tickets.csv
```

### Live Windows snapshot -> health check

```powershell
# Collect REAL data from the current machine, then score it
pwsh ./scripts/Get-SystemSnapshot.ps1 -OutFile snapshot.json
python health_check.py snapshot.json
```

On Windows PowerShell 5.1 use:
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\Get-SystemSnapshot.ps1 -OutFile snapshot.json
```

## Example output

```
IT Support Toolkit - Ticket Triage
====================================
Tickets: 15
By category: access=2, hardware=5, network=2, password=2, software=2, uncategorized=2
By priority: P1-Critical=2, P2-High=3, P3-Normal=9, P4-Low=1

  P1-Critical  network       #1004  Internet is down for the whole team
  P1-Critical  uncategorized #1010  Suspicious phishing email received
  P2-High      password      #1001  Forgot my password and now locked out
  ...
```

## Tests

```bash
python -m pytest
```

The suite covers the triage classifier (category + priority rules, file
loading) and the account-audit flagging logic (stale/never/admin boundaries,
CSV and JSON loading). On the author's machine: **19 tests pass**.

## A note on the sample data (honesty)

Everything in `sample_data/` is **synthetic** - hand-written for demonstration
only. The usernames, hostnames, and tickets are invented; none of it comes from
a real person, machine, or organization, and the repo contains no secrets or
PII. `Get-SystemSnapshot.ps1` is the only component that reads real data, and
only from the machine you run it on.

## Design notes

- **Standard library only** so the tools run anywhere Python does, with nothing
  to install.
- **Portable by default, real when you want it:** the Python tools read data
  files so they're testable and cross-platform; the PowerShell script provides
  the real Windows collection step and feeds the same format.
- **Transparent rules:** ticket classification is plain keyword matching you can
  read and adjust - no opaque model - so a tech can see exactly why a ticket
  landed where it did.
