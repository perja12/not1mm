from not1mm.plugins import nrrl_vintertest


class DummyDatabase:
    def __init__(self, contacts):
        self._contacts = contacts

    def fetch_all_contacts_asc(self):
        return self._contacts

    def get_ops(self):
        return [{"Operator": "LA1TV"}]


class DummyApp:
    def __init__(self, contacts):
        self.station = {
            "Call": "LA1TV",
            "ARRLSection": "DX",
            "Club": "LADXG",
            "Name": "Trond Nerlie",
            "Street1": "Braataberga 41",
            "City": "Kongsberg",
            "State": "",
            "Zip": "3614",
            "Country": "NORWAY",
            "GridSquare": "JO49US",
            "Email": "tnerlie@yahoo.no",
        }
        self.contest_settings = {
            "OperatorCategory": "SINGLE-OP",
            "AssistedCategory": "NON-ASSISTED",
            "BandCategory": "ALL",
            "ModeCategory": "SSB+CW",
            "PowerCategory": "LOW",
            "StationCategory": "FIXED",
            "TransmitterCategory": "ONE",
            "Soapbox": "",
            "StartDate": "2026-02-14 17:00:00",
        }
        self.database = DummyDatabase(contacts)

    def show_message_box(self, _message, blocking=False):
        return


def test_cabrillo_mixed_generates_cw_and_ssb(monkeypatch, tmp_path):
    contacts = [
        {
            "TS": "2026-02-14 17:05:00",
            "Mode": "CW",
            "Freq": 3526.0,
            "Band": "80m",
            "StationPrefix": "LA1TV",
            "SNT": "599",
            "SentNr": "001 JO49",
            "Call": "LA2X",
            "RCV": "599",
            "NR": "001 JO59",
        },
        {
            "TS": "2026-02-14 18:35:00",
            "Mode": "SSB",
            "Freq": 3705.0,
            "Band": "80m",
            "StationPrefix": "LA1TV",
            "SNT": "59",
            "SentNr": "001 JO49",
            "Call": "F1AAA",
            "RCV": "59",
            "NR": "002 JO49",
        },
        {
            "TS": "2026-02-14 18:50:00",
            "Mode": "USB",
            "Freq": 1840.0,
            "Band": "160m",
            "StationPrefix": "LA1TV",
            "SNT": "59",
            "SentNr": "002 JO49",
            "Call": "DL2A",
            "RCV": "59",
            "NR": "003 JO01",
        },
        {
            "TS": "2026-02-14 18:45:00",
            "Mode": "CW",
            "Freq": 3526.0,
            "Band": "80m",
            "StationPrefix": "LA1TV",
            "SNT": "599",
            "SentNr": "002 JO49",
            "Call": "LA9X",
            "RCV": "599",
            "NR": "004 JO60",
        },
    ]

    app = DummyApp(contacts)
    monkeypatch.setattr(nrrl_vintertest.Path, "home", lambda: tmp_path)

    nrrl_vintertest.cabrillo(app, "utf-8")

    cw_files = list(tmp_path.glob("*_NRRLVINTER_CW_*.log"))
    ssb_files = list(tmp_path.glob("*_NRRLVINTER_SSB_*.log"))
    assert len(cw_files) == 1
    assert len(ssb_files) == 1

    cw_text = cw_files[0].read_text(encoding="utf-8")
    ssb_text = ssb_files[0].read_text(encoding="utf-8")

    assert "CATEGORY-MODE: CW" in cw_text
    assert "CATEGORY-MODE: SSB" in ssb_text
    assert cw_text.count("QSO:") == 2
    assert ssb_text.count("QSO:") == 2
    assert "CLAIMED-SCORE: 8" in cw_text
    assert "CLAIMED-SCORE: 2" in ssb_text


def test_cabrillo_cw_u_counts_as_cw_for_claimed_score(monkeypatch, tmp_path):
    contacts = [
        {
            "TS": "2026-02-14 17:05:00",
            "Mode": "CW-U",
            "Freq": 3526.0,
            "Band": "80m",
            "StationPrefix": "LA1TV",
            "SNT": "599",
            "SentNr": "001 JO49",
            "Call": "LA2X",
            "RCV": "599",
            "NR": "001 JO50",
        }
    ]

    app = DummyApp(contacts)
    monkeypatch.setattr(nrrl_vintertest.Path, "home", lambda: tmp_path)

    nrrl_vintertest.cabrillo(app, "utf-8")

    cw_files = list(tmp_path.glob("*_NRRLVINTER_CW_*.log"))
    assert len(cw_files) == 1
    cw_text = cw_files[0].read_text(encoding="utf-8")
    assert "CATEGORY-MODE: CW" in cw_text
    assert "CLAIMED-SCORE: 2" in cw_text
