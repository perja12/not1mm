from pathlib import Path

import pytest

from not1mm.plugins import nrrl_fylkestest


class DummyDatabase:
    def __init__(self, contacts, points):
        self._contacts = contacts
        self._points = points

    def fetch_all_contacts_asc(self):
        return self._contacts

    def fetch_points(self):
        return {"Points": self._points}

    def get_ops(self):
        return [{"Operator": "LA1TV"}]


class DummyApp:
    def __init__(self, contacts):
        self.station = {
            "Call": "LA1TV",
            "ARRLSection": "DX",
            "Club": "LADXG, LACC",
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
            "ModeCategory": "CW",
            "PowerCategory": "HIGH",
            "StationCategory": "FIXED",
            "TransmitterCategory": "ONE",
            "Soapbox": "KLASSE D",
            "SentExchange": "BUS K",
            "StartDate": "2025-01-18 07:00:00",
        }
        self.database = DummyDatabase(contacts, points=28)

    def show_message_box(self, _message):
        return


def _load_expected(path: Path) -> list[str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    output = []
    for line in lines:
        line = line.rstrip()
        if line.startswith("CREATED-BY:"):
            continue
        if line.startswith("QSO:"):
            output.append(" ".join(line.split()))
        else:
            output.append(line)
    return output


def _normalize_output(text: str) -> list[str]:
    lines = text.splitlines()
    output = []
    for line in lines:
        line = line.rstrip()
        if line.startswith("CREATED-BY:"):
            continue
        if line.startswith("QSO:"):
            output.append(" ".join(line.split()))
        else:
            output.append(line)
    return output


def test_cabrillo_output_matches_sample(monkeypatch, tmp_path):
    contacts = [
        {
            "TS": "2025-01-18 07:01:00",
            "Mode": "CW",
            "Freq": 3526.0,
            "Band": "80m",
            "StationPrefix": "LA1TV",
            "SNT": "599",
            "SentNr": "BUS K",
            "Call": "LC8C",
            "RCV": "599",
            "NR": "AKE H",
        },
        {
            "TS": "2025-01-18 07:02:00",
            "Mode": "CW",
            "Freq": 3526.0,
            "Band": "80m",
            "StationPrefix": "LA1TV",
            "SNT": "599",
            "SentNr": "AKE K",
            "Call": "LA6CDA",
            "RCV": "599",
            "NR": "BUS K",
        },
        {
            "TS": "2025-01-18 07:05:00",
            "Mode": "CW",
            "Freq": 3526.0,
            "Band": "80m",
            "StationPrefix": "LA1TV",
            "SNT": "599",
            "SentNr": "BUS K",
            "Call": "LA9YBA",
            "RCV": "599",
            "NR": "NOR W",
        },
        {
            "TS": "2025-01-18 07:08:00",
            "Mode": "CW",
            "Freq": 3526.0,
            "Band": "80m",
            "StationPrefix": "LA1TV",
            "SNT": "599",
            "SentNr": "NOR K",
            "Call": "LA4NL",
            "RCV": "599",
            "NR": "NOR T",
        },
        {
            "TS": "2025-01-18 07:09:00",
            "Mode": "CW",
            "Freq": 3526.0,
            "Band": "80m",
            "StationPrefix": "LA1TV",
            "SNT": "599",
            "SentNr": "NOR K",
            "Call": "LA7IM",
            "RCV": "599",
            "NR": "TRM T",
        },
        {
            "TS": "2025-01-18 07:11:00",
            "Mode": "CW",
            "Freq": 3526.0,
            "Band": "80m",
            "StationPrefix": "LA1TV",
            "SNT": "599",
            "SentNr": "TRM K",
            "Call": "LA9OI",
            "RCV": "599",
            "NR": "VED C",
        },
        {
            "TS": "2025-01-18 07:16:00",
            "Mode": "CW",
            "Freq": 3526.0,
            "Band": "80m",
            "StationPrefix": "LA1TV",
            "SNT": "599",
            "SentNr": "VED K",
            "Call": "LA0FA",
            "RCV": "599",
            "NR": "AKE H",
        },
        {
            "TS": "2025-01-18 07:17:00",
            "Mode": "CW",
            "Freq": 3526.0,
            "Band": "80m",
            "StationPrefix": "LA1TV",
            "SNT": "599",
            "SentNr": "AKE K",
            "Call": "LB2WD",
            "RCV": "599",
            "NR": "TRO I",
        },
        {
            "TS": "2025-01-19 13:22:00",
            "Mode": "CW",
            "Freq": 7025.0,
            "Band": "40m",
            "StationPrefix": "LA1TV",
            "SNT": "599",
            "SentNr": "TRO K",
            "Call": "LA9GY",
            "RCV": "599",
            "NR": "OSL U",
        },
        {
            "TS": "2025-01-19 13:25:00",
            "Mode": "CW",
            "Freq": 7025.0,
            "Band": "40m",
            "StationPrefix": "LA1TV",
            "SNT": "599",
            "SentNr": "OSL K",
            "Call": "LB5WB",
            "RCV": "599",
            "NR": "TRO D",
        },
        {
            "TS": "2025-01-19 13:41:00",
            "Mode": "CW",
            "Freq": 7024.0,
            "Band": "40m",
            "StationPrefix": "LA1TV",
            "SNT": "599",
            "SentNr": "TRO K",
            "Call": "LC8C",
            "RCV": "599",
            "NR": "TRO H",
        },
        {
            "TS": "2025-01-19 13:55:00",
            "Mode": "CW",
            "Freq": 1825.0,
            "Band": "160m",
            "StationPrefix": "LA1TV",
            "SNT": "599",
            "SentNr": "TRO K",
            "Call": "LB5WB",
            "RCV": "599",
            "NR": "TRO D",
        },
        {
            "TS": "2025-01-19 14:00:00",
            "Mode": "CW",
            "Freq": 3531.0,
            "Band": "80m",
            "StationPrefix": "LA1TV",
            "SNT": "599",
            "SentNr": "TRO K",
            "Call": "LB5WB",
            "RCV": "599",
            "NR": "TRO D",
        },
        {
            "TS": "2025-01-19 14:01:00",
            "Mode": "CW",
            "Freq": 3531.0,
            "Band": "80m",
            "StationPrefix": "LA1TV",
            "SNT": "599",
            "SentNr": "TRO K",
            "Call": "LA0GE",
            "RCV": "599",
            "NR": "OST O",
        },
    ]
    app = DummyApp(contacts)

    monkeypatch.setattr(nrrl_fylkestest.Path, "home", lambda: tmp_path)

    nrrl_fylkestest.cabrillo(app, "utf-8")

    files = list(tmp_path.glob("*_NRRLFYLKE_*.log"))
    assert len(files) == 1
    output_lines = _normalize_output(files[0].read_text(encoding="utf-8"))

    expected_path = Path(__file__).resolve().parent / "nrrl_fylkestest_cabrillo.log"
    expected_lines = _load_expected(expected_path)

    assert output_lines == expected_lines
