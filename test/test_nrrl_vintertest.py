from datetime import datetime, timedelta

from not1mm.plugins import nrrl_vintertest


def test_parse_received_exchange():
    assert nrrl_vintertest.parse_received_exchange("1 jo59") == ("001", "JO59")
    assert nrrl_vintertest.parse_received_exchange("O19 JO49") == ("", "")
    assert nrrl_vintertest.parse_received_exchange("015 JP50AA") == ("", "")
    assert nrrl_vintertest.parse_received_exchange("BAD") == ("", "")


def test_period_index_mapping():
    start = datetime(2026, 2, 14, 13, 0, 0)
    assert nrrl_vintertest.period_index(start, start) == 1
    assert nrrl_vintertest.period_index(start + timedelta(minutes=89), start) == 1
    assert nrrl_vintertest.period_index(start + timedelta(minutes=90), start) is None
    assert nrrl_vintertest.period_index(start + timedelta(hours=2), start) == 2
    assert nrrl_vintertest.period_index(start + timedelta(hours=18), start) == 3
    assert nrrl_vintertest.period_index(start + timedelta(hours=20), start) == 4
    assert nrrl_vintertest.period_index(start + timedelta(hours=24), start) == 5
    assert nrrl_vintertest.period_index(start + timedelta(hours=26), start) == 6


def test_qso_points_for_call_and_band():
    assert nrrl_vintertest.qso_points_for_call_and_band("LA1ABC", "40m") == 2
    assert nrrl_vintertest.qso_points_for_call_and_band("LA1ABC", "80m") == 2
    assert nrrl_vintertest.qso_points_for_call_and_band("DL1ABC", "40m") == 2
    assert nrrl_vintertest.qso_points_for_call_and_band("DL1ABC", "80m") == 2
    assert nrrl_vintertest.qso_points_for_call_and_band("DL1ABC", "160m") == 0


def test_calculate_scores_mixed():
    start = datetime(2026, 2, 14, 17, 0, 0)
    contacts = [
        {"TS": "2026-02-14 17:05:00", "Mode": "CW", "Band": "80m", "Call": "LA2X", "NR": "001 JO59"},
        {"TS": "2026-02-14 17:10:00", "Mode": "CW", "Band": "80m", "Call": "DL1A", "NR": "002 JO59"},
        {"TS": "2026-02-14 17:20:00", "Mode": "CW", "Band": "40m", "Call": "SM0A", "NR": "003 JP50"},
        {"TS": "2026-02-14 18:35:00", "Mode": "SSB", "Band": "80m", "Call": "LA3X", "NR": "004 JO49"},
        {"TS": "2026-02-14 18:40:00", "Mode": "SSB", "Band": "80m", "Call": "F1AAA", "NR": "005 JO49"},
        {"TS": "2026-02-15 08:40:00", "Mode": "SSB", "Band": "40m", "Call": "OH1A", "NR": "006 KP20"},
        {"TS": "2026-02-14 18:45:00", "Mode": "CW", "Band": "80m", "Call": "LA9X", "NR": "007 JO59"},
        {"TS": "2026-02-14 18:50:00", "Mode": "SSB", "Band": "160m", "Call": "DL2A", "NR": "008 JO01"},
    ]
    scores = nrrl_vintertest.calculate_scores_from_contacts(contacts, start, "SSB+CW")
    assert scores["cw_points"] == 8
    assert scores["cw_mults"] == 3
    assert scores["cw_score"] == 24
    assert scores["ssb_points"] == 6
    assert scores["ssb_mults"] == 2
    assert scores["ssb_score"] == 12
    assert scores["total_score"] == 36


def test_calculate_scores_single_mode():
    start = datetime(2026, 2, 14, 17, 0, 0)
    contacts = [
        {"TS": "2026-02-14 17:05:00", "Mode": "CW", "Band": "80m", "Call": "LA2X", "NR": "001 JO59"},
        {"TS": "2026-02-14 17:10:00", "Mode": "CW", "Band": "40m", "Call": "DL1A", "NR": "002 JP50"},
        {"TS": "2026-02-14 18:35:00", "Mode": "SSB", "Band": "80m", "Call": "LA3X", "NR": "003 JO49"},
    ]
    cw = nrrl_vintertest.calculate_scores_from_contacts(contacts, start, "CW")
    ssb = nrrl_vintertest.calculate_scores_from_contacts(contacts, start, "SSB")
    assert cw["total_score"] == 8
    assert ssb["total_score"] == 2


def test_recalculate_mults_updates_points_and_mults():
    class DummyDatabase:
        def __init__(self, contacts):
            self._contacts = contacts

        def fetch_all_contacts_asc(self):
            return self._contacts

        def change_contact(self, updated):
            for idx, contact in enumerate(self._contacts):
                if contact["ID"] == updated["ID"]:
                    self._contacts[idx] = dict(updated)
                    return

    class DummyApp:
        def __init__(self, contacts):
            self.database = DummyDatabase(contacts)
            self.contest_settings = {"ModeCategory": "SSB+CW", "StartDate": "2026-02-14 13:00:00"}
            self.station = {"GridSquare": "JO59US"}

    contacts = [
        {
            "ID": "1",
            "TS": "2026-02-14 17:05:00",
            "Mode": "CW",
            "Band": "80m",
            "Freq": 3526.0,
            "Call": "LA2X",
            "NR": "001 JO59",
            "Points": 0,
            "IsMultiplier1": 0,
        },
        {
            "ID": "2",
            "TS": "2026-02-14 17:10:00",
            "Mode": "CW",
            "Band": "80m",
            "Freq": 3526.0,
            "Call": "DL1A",
            "NR": "002 JO59",
            "Points": 0,
            "IsMultiplier1": 0,
        },
        {
            "ID": "3",
            "TS": "2026-02-14 17:15:00",
            "Mode": "CW",
            "Band": "80m",
            "Freq": 3526.0,
            "Call": "LA2X",
            "NR": "003 JO60",
            "Points": 0,
            "IsMultiplier1": 0,
        },
    ]
    app = DummyApp(contacts)

    nrrl_vintertest.recalculate_mults(app)

    assert app.database._contacts[0]["Points"] == 2
    assert app.database._contacts[1]["Points"] == 2
    assert app.database._contacts[2]["Points"] == 0
    assert app.database._contacts[0]["IsMultiplier1"] == 0
    assert app.database._contacts[1]["IsMultiplier1"] == 0
    assert app.database._contacts[2]["IsMultiplier1"] == 0


def test_own_locator_is_not_counted_as_multiplier():
    start = datetime(2026, 2, 14, 13, 0, 0)
    contacts = [
        {"TS": "2026-02-14 13:05:00", "Mode": "CW", "Band": "80m", "Call": "LC8C", "NR": "001 JO59"},
        {"TS": "2026-02-14 13:10:00", "Mode": "CW", "Band": "80m", "Call": "LA1X", "NR": "002 JO49"},
    ]
    scores = nrrl_vintertest.calculate_scores_from_contacts(
        contacts, start, "CW", own_locator4="JO59"
    )
    assert scores["cw_mults"] == 1


def test_calculate_scores_period_based_dupes():
    start = datetime(2026, 3, 14, 13, 0, 0)
    contacts = [
        {"TS": "2026-03-14 15:05:00", "Mode": "SSB", "Band": "80m", "Call": "LA1TV", "NR": "001 JO49"},
        {"TS": "2026-03-14 15:10:00", "Mode": "SSB", "Band": "80m", "Call": "LA1TV", "NR": "002 JO49"},
        {"TS": "2026-03-15 15:05:00", "Mode": "SSB", "Band": "80m", "Call": "LA1TV", "NR": "003 JO49"},
    ]
    scores = nrrl_vintertest.calculate_scores_from_contacts(
        contacts, start, "SSB", own_locator4="JO59"
    )
    assert scores["ssb_points"] == 4
    assert scores["ssb_mults"] == 2
    assert scores["ssb_score"] == 8
    assert scores["total_score"] == 8


def test_calculate_scores_multiplier_floor_one_when_points_exist():
    start = datetime(2026, 3, 14, 13, 0, 0)
    contacts = [
        {"TS": "2026-03-14 15:05:00", "Mode": "CW", "Band": "80m", "Call": "LC8C", "NR": "001 JO59"},
    ]
    scores = nrrl_vintertest.calculate_scores_from_contacts(
        contacts, start, "CW", own_locator4="JO59"
    )
    assert scores["cw_points"] == 2
    assert scores["cw_mults"] == 1
    assert scores["cw_score"] == 2
    assert scores["total_score"] == 2


def test_calculate_scores_mixed_uses_per_mode_sum_for_total():
    start = datetime(2026, 3, 14, 13, 0, 0)
    contacts = [
        {"TS": "2026-03-14 15:54:00", "Mode": "LSB", "Band": "80m", "Call": "LB5SK", "NR": "015 JO59"},
        {"TS": "2026-03-14 15:59:00", "Mode": "LSB", "Band": "80m", "Call": "LA3OCT", "NR": "017 JO49"},
        {"TS": "2026-03-14 16:24:00", "Mode": "LSB", "Band": "80m", "Call": "LA1TV", "NR": "023 JO49"},
        {"TS": "2026-03-15 07:55:00", "Mode": "LSB", "Band": "80m", "Call": "LC8C", "NR": "031 JO59"},
        {"TS": "2026-03-15 08:17:00", "Mode": "LSB", "Band": "40m", "Call": "LC8C", "NR": "036 JO59"},
        {"TS": "2026-03-15 15:24:00", "Mode": "LSB", "Band": "80m", "Call": "LA1TV", "NR": "061 JO49"},
        {"TS": "2026-03-15 15:28:00", "Mode": "LSB", "Band": "80m", "Call": "LC8C", "NR": "050 JO59"},
        {"TS": "2026-03-15 15:37:00", "Mode": "LSB", "Band": "80m", "Call": "LC1P", "NR": "053 JP51"},
        {"TS": "2026-03-15 15:51:00", "Mode": "LSB", "Band": "80m", "Call": "LA1ITS", "NR": "042 JO59"},
        {"TS": "2026-03-15 15:58:00", "Mode": "LSB", "Band": "80m", "Call": "LA3OCT", "NR": "058 JO49"},
        {"TS": "2026-03-15 09:34:00", "Mode": "CW-U", "Band": "80m", "Call": "LB1R", "NR": "019 JO49"},
    ]
    scores = nrrl_vintertest.calculate_scores_from_contacts(
        contacts, start, "SSB+CW", own_locator4="JO59"
    )
    assert scores["cw_points"] == 2
    assert scores["cw_mults"] == 1
    assert scores["cw_score"] == 2
    assert scores["ssb_points"] == 20
    assert scores["ssb_mults"] == 3
    assert scores["ssb_score"] == 60
    assert scores["total_score"] == 62


def test_recalculate_mults_allows_same_call_band_in_later_period():
    class DummyDatabase:
        def __init__(self, contacts):
            self._contacts = contacts

        def fetch_all_contacts_asc(self):
            return self._contacts

        def change_contact(self, updated):
            for idx, contact in enumerate(self._contacts):
                if contact["ID"] == updated["ID"]:
                    self._contacts[idx] = dict(updated)
                    return

    class DummyApp:
        def __init__(self, contacts):
            self.database = DummyDatabase(contacts)
            self.contest_settings = {"ModeCategory": "SSB+CW", "StartDate": "2026-03-14 13:00:00"}
            self.station = {"GridSquare": "JO59US"}

    contacts = [
        {
            "ID": "1",
            "TS": "2026-03-14 15:05:00",
            "Mode": "LSB",
            "Band": "80m",
            "Freq": 3721.0,
            "Call": "LA1TV",
            "NR": "001 JO49",
            "Points": 0,
            "IsMultiplier1": 0,
        },
        {
            "ID": "2",
            "TS": "2026-03-15 15:05:00",
            "Mode": "LSB",
            "Band": "80m",
            "Freq": 3721.0,
            "Call": "LA1TV",
            "NR": "002 JO49",
            "Points": 0,
            "IsMultiplier1": 0,
        },
    ]
    app = DummyApp(contacts)

    nrrl_vintertest.recalculate_mults(app)

    assert app.database._contacts[0]["Points"] == 2
    assert app.database._contacts[1]["Points"] == 2
    assert app.database._contacts[0]["IsMultiplier1"] == 1
    assert app.database._contacts[1]["IsMultiplier1"] == 1


def test_specific_contest_check_dupe_ssb_aggregates_mode_variants_on_band_mode():
    class DummyDatabase:
        def __init__(self):
            self.calls = []

        def check_dupe_on_band_mode(self, call, band, mode):
            self.calls.append((call, band, mode))
            return {"isdupe": 1 if mode == "LSB" else 0}

    class DummyApp:
        def __init__(self):
            self.database = DummyDatabase()
            self.contest_settings = {"StartDate": "bad-date"}
            self.radio_state = {"mode": "USB"}
            self.contact = {"Band": "80m"}

    app = DummyApp()
    result = nrrl_vintertest.specific_contest_check_dupe(app, "LA1TV")

    assert result["isdupe"] == 1
    checked_modes = [mode for _call, _band, mode in app.database.calls]
    assert "USB" in checked_modes
    assert "LSB" in checked_modes


def test_specific_contest_check_dupe_ssb_aggregates_mode_variants_on_period(monkeypatch):
    class DummyDatabase:
        def __init__(self):
            self.calls = []

        def check_dupe_on_period_mode(self, call, band, mode, period_1, period_2):
            self.calls.append((call, band, mode, period_1, period_2))
            return {"isdupe": 1 if mode == "LSB" else 0}

    class DummyApp:
        def __init__(self):
            self.database = DummyDatabase()
            self.contest_settings = {"StartDate": "2026-03-14 13:00:00"}
            self.radio_state = {"mode": "USB"}
            self.contact = {"Band": "80m"}

    monkeypatch.setattr(nrrl_vintertest, "period_index", lambda _ts, _start: 1)
    monkeypatch.setattr(
        nrrl_vintertest,
        "period_bounds",
        lambda _idx, start: (start, start + timedelta(minutes=90)),
    )

    app = DummyApp()
    result = nrrl_vintertest.specific_contest_check_dupe(app, "LA1TV")

    assert result["isdupe"] == 1
    checked_modes = [mode for _call, _band, mode, _p1, _p2 in app.database.calls]
    assert "USB" in checked_modes
    assert "LSB" in checked_modes


def test_warn_if_outside_window_is_throttled_per_mode(monkeypatch):
    class DummyApp:
        def __init__(self):
            self.contest_settings = {"StartDate": "2026-03-14 13:00:00"}
            self.messages = []

        def show_message_box(self, message, blocking=False):
            self.messages.append((message, blocking))

    app = DummyApp()
    monkeypatch.setattr(nrrl_vintertest, "period_index", lambda _now, _start: None)

    nrrl_vintertest._warn_if_outside_window(app, "SSB")
    nrrl_vintertest._warn_if_outside_window(app, "SSB")
    nrrl_vintertest._warn_if_outside_window(app, "CW")

    assert len(app.messages) == 2
    assert "SSB QSO is outside official period" in app.messages[0][0]
    assert "CW QSO is outside official period" in app.messages[1][0]
