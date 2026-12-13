"""Tests for ticket_triage classification and priority logic."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import ticket_triage as tt  # noqa: E402


def test_password_category_and_high_priority():
    t = tt.classify("Forgot my password and now locked out")
    assert t.category == "password"
    assert t.priority == 2  # "locked out" is a P2 signal


def test_outage_is_p1():
    t = tt.classify("Internet is down for the whole team",
                    "total outage, nobody can connect")
    assert t.priority == 1
    assert t.category == "network"


def test_hardware_category():
    t = tt.classify("Laptop won't turn on", "screen stays black")
    assert t.category == "hardware"


def test_access_category():
    t = tt.classify("Need access to the Finance shared drive",
                    "new hire needs permissions")
    assert t.category == "access"


def test_software_default_and_normal_priority():
    t = tt.classify("Outlook keeps crashing", "shows an error")
    assert t.category == "software"
    assert t.priority == 3


def test_security_phishing_is_p1():
    t = tt.classify("Suspicious phishing email received",
                    "worried about security")
    assert t.priority == 1


def test_uncategorized_is_low_priority():
    t = tt.classify("Coffee machine broken", "break room machine stopped")
    assert t.category == "uncategorized"
    assert t.priority == 4


def test_triage_file_reads_sample(tmp_path):
    csv_path = tmp_path / "t.csv"
    csv_path.write_text(
        "id,subject,body\n"
        "1,Reset my password,\n"
        "2,Wifi outage everywhere,whole team down\n",
        encoding="utf-8",
    )
    results = tt.triage_file(csv_path)
    assert len(results) == 2
    assert results[0].ticket_id == "1"
    assert results[0].category == "password"
    assert results[1].priority == 1


def test_priority_labels_cover_all():
    for p in (1, 2, 3, 4):
        assert p in tt.PRIORITY_LABELS
