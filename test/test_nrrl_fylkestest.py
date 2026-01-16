from datetime import datetime, timedelta

from not1mm.plugins import nrrl_fylkestest


def test_parse_exchange_valid():
    assert nrrl_fylkestest.parse_exchange("OSL A") == ("OSL", "A")
    assert nrrl_fylkestest.parse_exchange("  rog   d ") == ("ROG", "D")


def test_parse_exchange_invalid():
    assert nrrl_fylkestest.parse_exchange("OSL") == ("", "")
    assert nrrl_fylkestest.parse_exchange("OSLA A") == ("", "")
    assert nrrl_fylkestest.parse_exchange("OSL AA") == ("", "")


def test_validate_exchange_parts():
    assert nrrl_fylkestest.validate_exchange_parts("OSL", "A") is True
    assert nrrl_fylkestest.validate_exchange_parts("XXX", "A") is False
    assert nrrl_fylkestest.validate_exchange_parts("OSL", "AA") is False


def test_validate_code_and_letter():
    assert nrrl_fylkestest.is_valid_county_code("OSL") is True
    assert nrrl_fylkestest.is_valid_county_code("RGVC") is False
    assert nrrl_fylkestest.is_valid_county_letter("A") is True
    assert nrrl_fylkestest.is_valid_county_letter("G") is False


def test_build_sent_exchange_prefers_previous():
    assert (
        nrrl_fylkestest.build_sent_exchange("ROG", "OSL", "A") == "ROG A"
    )
    assert (
        nrrl_fylkestest.build_sent_exchange("", "OSL", "A") == "OSL A"
    )


def test_period_index_mapping():
    start = datetime(2026, 1, 17, 7, 0, 0)
    assert nrrl_fylkestest.period_index(start, start) == 1
    assert nrrl_fylkestest.period_index(start + timedelta(hours=1), start) == 1
    assert nrrl_fylkestest.period_index(start + timedelta(hours=2), start) is None
    assert nrrl_fylkestest.period_index(start + timedelta(hours=6), start) == 2
    assert nrrl_fylkestest.period_index(start + timedelta(hours=24), start) == 3
    assert nrrl_fylkestest.period_index(start + timedelta(hours=30), start) == 4


def test_calculate_mults_from_contacts():
    start = datetime(2026, 1, 17, 7, 0, 0)
    contacts = [
        {"TS": "2026-01-17 07:05:00", "Band": "80m", "NR": "ROG D"},
        {"TS": "2026-01-17 07:10:00", "Band": "80m", "NR": "ROG D"},
        {"TS": "2026-01-17 07:15:00", "Band": "40m", "NR": "ROG D"},
        {"TS": "2026-01-17 13:05:00", "Band": "80m", "NR": "ROG D"},
        {"TS": "2026-01-17 07:20:00", "Band": "80m", "NR": "OSL A"},
        {"TS": "2026-01-17 07:25:00", "Band": "80m", "NR": "BAD Z"},
    ]
    assert (
        nrrl_fylkestest.calculate_mults_from_contacts(contacts, start, "OSL")
        == 3
    )
