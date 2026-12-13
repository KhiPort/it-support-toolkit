"""Tests for user_audit flagging logic."""
import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import user_audit as ua  # noqa: E402


FIXED_TODAY = date(2026, 12, 13)


def _acct(username, is_admin=False, enabled=True, last_logon=None):
    return ua.Account(username=username, is_admin=is_admin,
                      enabled=enabled, last_logon=last_logon)


def _flags(acct, stale_days=90):
    return ua.audit([acct], stale_days=stale_days, today=FIXED_TODAY)[0].flags


def test_never_logged_in_flagged():
    flags = _flags(_acct("rgarcia", last_logon=None))
    assert "never-logged-in" in flags


def test_recent_logon_clean():
    flags = _flags(_acct("jsmith", last_logon=date(2026, 12, 10)))
    assert flags == []


def test_stale_account_flagged():
    flags = _flags(_acct("svc_backup", last_logon=date(2026, 6, 1)))
    assert any(f.startswith("stale") for f in flags)


def test_enabled_admin_flagged_admin():
    flags = _flags(_acct("helpdesk", is_admin=True, last_logon=date(2026, 12, 11)))
    assert "admin" in flags


def test_disabled_admin_flagged():
    flags = _flags(_acct("oldadmin", is_admin=True, enabled=False,
                          last_logon=date(2026, 1, 5)))
    assert "disabled-admin" in flags
    assert "stale-admin" in flags


def test_boundary_just_under_stale():
    # exactly 90 days -> not > 90 -> not stale
    logon = date(2026, 9, 14)  # 90 days before 2026-12-13
    assert (FIXED_TODAY - logon).days == 90
    assert not any(f.startswith("stale") for f in _flags(_acct("x", last_logon=logon)))


def test_parse_bool_variants():
    assert ua._parse_bool("true") is True
    assert ua._parse_bool("1") is True
    assert ua._parse_bool("no") is False
    assert ua._parse_bool("") is False


def test_parse_date_never():
    assert ua._parse_date("") is None
    assert ua._parse_date("never") is None
    assert ua._parse_date("2026-01-05") == date(2026, 1, 5)


def test_load_accounts_csv(tmp_path):
    p = tmp_path / "a.csv"
    p.write_text(
        "username,is_admin,enabled,last_logon\n"
        "admin1,true,true,2026-12-01\n"
        "ghost,false,true,\n",
        encoding="utf-8",
    )
    accts = ua.load_accounts(p)
    assert len(accts) == 2
    assert accts[0].is_admin is True
    assert accts[1].last_logon is None


def test_load_accounts_json(tmp_path):
    p = tmp_path / "a.json"
    p.write_text(
        '[{"username":"admin1","is_admin":true,"enabled":true,'
        '"last_logon":"2026-12-01"}]',
        encoding="utf-8",
    )
    accts = ua.load_accounts(p)
    assert accts[0].username == "admin1"
