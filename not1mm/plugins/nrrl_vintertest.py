"""NRRL Vintertest contest plugin."""

# pylint: disable=invalid-name, unused-argument, unused-variable, c-extension-no-member, unused-import

import datetime
import logging
import re
from pathlib import Path

from not1mm.lib.plugin_common import gen_adif
from not1mm.lib.version import __version__

logger = logging.getLogger(__name__)

__plugin_version__ = "0.1"

EXCHANGE_HINT = "Own locator comes from Station Settings -> GridSquare (first 4 chars)"
SOAPBOX_HINT = "Set StartDate to Saturday 13:00 UTC for correct NRRL Vintertest periods."

name = "NRRL Vintertest"
contest_id = "NRRLVINTER"
cabrillo_name = "NRRLVINTER"
mode = "BOTH"

columns = [
    "YYYY-MM-DD HH:MM:SS",
    "Call",
    "Freq",
    "Mode",
    "Snt",
    "Rcv",
    "SentNr",
    "RcvNr",
    "PTS",
]

advance_on_space = [True, True, True, True, True]

# 1 once per contest, 2 each band, 3 each band/mode, 4 no dupe, 5 period based
# Rules allow one QSO per band per period/session.
dupe_type = 5

# Three periods, each with CW/SSB sessions and 30-minute breaks:
# Period 1: Sat 13:00-14:30 CW, Sat 15:00-16:30 SSB
# Period 2: Sun 07:00-08:30 SSB, Sun 09:00-10:30 CW
# Period 3: Sun 13:00-14:30 CW, Sun 15:00-16:30 SSB
PERIOD_OFFSETS = [
    (datetime.timedelta(hours=0), datetime.timedelta(hours=1, minutes=30), "CW"),
    (datetime.timedelta(hours=2), datetime.timedelta(hours=3, minutes=30), "SSB"),
    (datetime.timedelta(hours=18), datetime.timedelta(hours=19, minutes=30), "SSB"),
    (datetime.timedelta(hours=20), datetime.timedelta(hours=21, minutes=30), "CW"),
    (datetime.timedelta(hours=24), datetime.timedelta(hours=25, minutes=30), "CW"),
    (datetime.timedelta(hours=26), datetime.timedelta(hours=27, minutes=30), "SSB"),
]

LOC4_RE = re.compile(r"^[A-R]{2}[0-9]{2}$")
NR_RE = re.compile(r"^\s*(\d{1,4})\s+([A-Ra-r]{2}[0-9]{2})\s*$")


def normalize_mode(mode_value: str) -> str:
    """Normalize mode to CW or SSB buckets used by this contest."""
    mode_value = str(mode_value or "").strip().upper()
    if mode_value in {"CW", "CWR", "CW-U", "CW-L", "CW-R", "CWU", "CWL"}:
        return "CW"
    if mode_value in {"SSB", "USB", "LSB", "FM", "AM"}:
        return "SSB"
    return ""


def mode_variants(mode_bucket: str, raw_mode: str = "") -> list[str]:
    """Return database mode strings that should be treated as one bucket for dupes."""
    if mode_bucket == "CW":
        return ["CW", "CWR", "CW-U", "CW-L", "CW-R", "CWU", "CWL"]
    if mode_bucket == "SSB":
        return ["SSB", "USB", "LSB", "FM", "AM"]
    normalized_raw = str(raw_mode or "").strip().upper()
    return [normalized_raw] if normalized_raw else []


def normalize_band(band_value: str, freq_value=None) -> str:
    """Normalize band names to 160m, 80m, 40m when possible."""
    band_text = str(band_value or "").strip().lower()
    if "160" in band_text:
        return "160m"
    if "80" in band_text:
        return "80m"
    if "40" in band_text:
        return "40m"

    try:
        freq = float(freq_value or 0)
    except (TypeError, ValueError):
        return ""

    # Freq stored in kHz in not1mm contest logs.
    if 1800 <= freq <= 2000:
        return "160m"
    if 3500 <= freq <= 4000:
        return "80m"
    if 7000 <= freq <= 7300:
        return "40m"
    return ""


def normalize_locator4(locator: str) -> str:
    """Normalize locator to strict 4-char Maidenhead."""
    locator4 = str(locator or "").strip().upper()
    if LOC4_RE.match(locator4):
        return locator4
    return ""


def parse_received_exchange(exchange: str) -> tuple[str, str]:
    """Parse `serial grid` and return normalized (serial, locator4)."""
    match = NR_RE.match(str(exchange or ""))
    if not match:
        return "", ""
    serial = match.group(1).zfill(3)
    locator4 = normalize_locator4(match.group(2))
    if not locator4:
        return "", ""
    return serial, locator4


def _update_rcv_serial_field_state(self) -> None:
    """Show invalid serial input with red background but allow free typing."""
    text = self.other_2.text().strip()
    is_valid = (not text) or text.isdigit()
    self.other_2.setStyleSheet("" if is_valid else "background-color: #ffd6d6;")


def configured_own_locator4(self) -> str:
    """Return own locator display value (first 4 chars) from station settings."""
    # Primary source: station settings GridSquare.
    station = getattr(self, "station", {}) or {}
    raw_station = str(
        station.get("GridSquare", "") or station.get("gridsquare", "")
    ).strip().upper()
    if raw_station:
        return raw_station[:4]
    # Fallback: refetch station record in case plugin initialized before station dict was hydrated.
    if hasattr(self, "database") and hasattr(self.database, "fetch_station"):
        db_station = self.database.fetch_station() or {}
        raw_db = str(
            db_station.get("GridSquare", "") or db_station.get("gridsquare", "")
        ).strip().upper()
        if raw_db:
            return raw_db[:4]
    return ""


def _start_date(self) -> datetime.datetime | None:
    start_date = self.contest_settings.get("StartDate", "")
    try:
        return datetime.datetime.strptime(start_date, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        logger.warning("Invalid StartDate: %s", start_date)
        return None


def period_index(timestamp: datetime.datetime, start_time: datetime.datetime) -> int | None:
    """Return 1-based period index for timestamp, else None."""
    for idx, (start_off, end_off, _mode) in enumerate(PERIOD_OFFSETS, start=1):
        period_start = start_time + start_off
        period_end = start_time + end_off
        if period_start <= timestamp < period_end:
            return idx
    return None


def period_mode(index: int) -> str:
    """Return mode bucket for period index."""
    if 1 <= index <= len(PERIOD_OFFSETS):
        return PERIOD_OFFSETS[index - 1][2]
    return ""


def period_bounds(index: int, start_time: datetime.datetime) -> tuple[datetime.datetime, datetime.datetime] | None:
    """Return absolute (start, end) for 1-based period index."""
    if 1 <= index <= len(PERIOD_OFFSETS):
        start_off, end_off, _mode = PERIOD_OFFSETS[index - 1]
        return start_time + start_off, start_time + end_off
    return None


def category_mode_bucket(mode_category: str) -> str:
    """Normalize category mode into CW/SSB/MIXED buckets."""
    mode_category = str(mode_category or "").strip().upper()
    if mode_category == "CW":
        return "CW"
    if mode_category == "SSB":
        return "SSB"
    if mode_category in {"SSB+CW", "SSB+CW+DIGITAL", "BOTH", "MIXED"}:
        return "MIXED"
    return "MIXED"


def qso_points_for_call_and_band(call: str, band: str) -> int:
    """QSO points from current NRRL Vintertest rules."""
    band = normalize_band(band)
    if band in {"40m", "80m"}:
        return 2
    return 0


def contact_timestamp(contact: dict) -> datetime.datetime | None:
    """Parse contact timestamp from TS field."""
    ts = contact.get("TS", "")
    try:
        return datetime.datetime.strptime(str(ts), "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def calculate_scores_from_contacts(
    contacts: list[dict], start_time: datetime.datetime, mode_category: str, own_locator4: str = ""
) -> dict:
    """Calculate NRRL Vintertest score components from contacts.

    This is intentionally lenient: contacts outside official windows still
    contribute to score and multipliers.
    """
    category_bucket = category_mode_bucket(mode_category)
    own_locator4 = normalize_locator4(own_locator4)
    buckets = {
        "CW": {"points": 0, "mults": set()},
        "SSB": {"points": 0, "mults": set()},
    }
    seen_qso = {"CW": set(), "SSB": set()}

    def _sort_key(contact: dict):
        ts = contact_timestamp(contact)
        return ts if ts is not None else datetime.datetime.max

    for contact in sorted(contacts, key=_sort_key):
        ts = contact_timestamp(contact)
        idx = period_index(ts, start_time) if ts else None
        mode_bucket = normalize_mode(contact.get("Mode", ""))
        if mode_bucket not in buckets:
            continue
        if category_bucket in {"CW", "SSB"} and mode_bucket != category_bucket:
            continue

        band = normalize_band(contact.get("Band", ""), contact.get("Freq", 0))
        qso_key = (
            idx if idx is not None else 0,
            str(contact.get("Call", "")).strip().upper(),
            band,
        )
        if qso_key in seen_qso[mode_bucket]:
            points = 0
        else:
            seen_qso[mode_bucket].add(qso_key)
            points = qso_points_for_call_and_band(contact.get("Call", ""), band)
        buckets[mode_bucket]["points"] += points

        _rcv_serial, locator4 = parse_received_exchange(contact.get("NR", ""))
        if points > 0 and locator4 and locator4 != own_locator4 and band in {"80m", "40m"}:
            buckets[mode_bucket]["mults"].add((idx if idx is not None else 0, band, locator4))

    cw_points = int(buckets["CW"]["points"])
    cw_mults = len(buckets["CW"]["mults"])
    ssb_points = int(buckets["SSB"]["points"])
    ssb_mults = len(buckets["SSB"]["mults"])

    # NRRL Vintertest: if you have valid QSO points in a mode, multiplier floor is 1.
    if cw_points > 0 and cw_mults == 0:
        cw_mults = 1
    if ssb_points > 0 and ssb_mults == 0:
        ssb_mults = 1

    cw_score = cw_points * cw_mults
    ssb_score = ssb_points * ssb_mults

    if category_bucket == "CW":
        total = cw_score
    elif category_bucket == "SSB":
        total = ssb_score
    else:
        total = cw_score + ssb_score

    return {
        "cw_points": cw_points,
        "cw_mults": cw_mults,
        "cw_score": cw_score,
        "ssb_points": ssb_points,
        "ssb_mults": ssb_mults,
        "ssb_score": ssb_score,
        "total_score": total,
    }


def init_contest(self):
    """Setup plugin."""
    set_tab_next(self)
    set_tab_prev(self)
    interface(self)
    self.next_field = self.sent
    self.setTabOrder(self.callsign, self.sent)
    self.setTabOrder(self.sent, self.other_1)
    self.setTabOrder(self.other_1, self.other_3)
    self.setTabOrder(self.other_3, self.receive)
    self.setTabOrder(self.receive, self.other_2)
    self.setTabOrder(self.other_2, self.other_4)
    self.setTabOrder(self.other_4, self.callsign)
    _ensure_defaults(self)
    if not getattr(self, "_nrrl_vinter_defaults_hooked", False):
        self.callsign.textChanged.connect(lambda _text=None: _ensure_defaults(self))
        self._nrrl_vinter_defaults_hooked = True
    if not getattr(self, "_nrrl_vinter_serial_hooked", False):
        self.other_2.textChanged.connect(lambda _text=None: _update_rcv_serial_field_state(self))
        self._nrrl_vinter_serial_hooked = True
    _update_rcv_serial_field_state(self)
    _warn_if_start_unusual(self)


def interface(self):
    """Setup user interface."""
    self.field1.show()
    self.field2.show()
    self.field3.show()
    self.field4.show()
    self.field5.show()
    self.field6.show()

    self.snt_label.setText("SNT")
    self.field1.setAccessibleName("RST Sent")
    self.other_label.setText("Sent SN")
    self.field3.setAccessibleName("Sent serial")
    self.other_label2.setText("Own Locator")
    self.field5.setAccessibleName("Own locator from station settings")
    self.exch_label.setText("Rcv SN")
    self.field4.setAccessibleName("Received serial")
    self.exch_label2.setText("Rcv Locator")
    self.field6.setAccessibleName("Received locator")
    self.other_1.setMaxLength(3)
    self.other_2.setMaxLength(3)
    self.other_3.setMaxLength(4)
    self.other_4.setMaxLength(4)
    self.other_3.setReadOnly(True)
    self.other_3.setStyleSheet("text-transform: uppercase;")
    self.other_3.setText(configured_own_locator4(self))
    self.other_1.setMaximumWidth(64)
    self.other_2.setMaximumWidth(64)
    self.other_3.setMinimumWidth(90)
    self.other_4.setMinimumWidth(90)


def reset_label(self):
    """Reset label after field cleared."""


def set_tab_next(self):
    """Set TAB order."""
    self.tab_next = {
        self.callsign: self.sent,
        self.sent: self.other_1,
        self.other_1: self.other_3,
        self.other_3: self.receive,
        self.receive: self.other_2,
        self.other_2: self.other_4,
        self.other_4: self.callsign,
    }


def set_tab_prev(self):
    """Set reverse TAB order."""
    self.tab_prev = {
        self.callsign: self.other_4,
        self.sent: self.callsign,
        self.other_1: self.sent,
        self.other_3: self.other_1,
        self.receive: self.other_3,
        self.other_2: self.receive,
        self.other_4: self.other_2,
    }


def specific_contest_check_dupe(self, call):
    """Dupe checking per band and active period/session."""
    mode_raw = str(self.radio_state.get("mode", "") or "")
    mode_bucket = normalize_mode(mode_raw)
    mode_list = mode_variants(mode_bucket, mode_raw)
    band = self.contact.get("Band", "")

    def _dupe_sum_on_period(period_start: datetime.datetime, period_end: datetime.datetime) -> dict:
        total = 0
        for mode in mode_list:
            result = self.database.check_dupe_on_period_mode(
                call,
                band,
                mode,
                period_start.strftime("%Y-%m-%d %H:%M:%S"),
                period_end.strftime("%Y-%m-%d %H:%M:%S"),
            )
            total += int((result or {}).get("isdupe", 0) or 0)
        return {"isdupe": total}

    def _dupe_sum_on_band_mode() -> dict:
        total = 0
        for mode in mode_list:
            result = self.database.check_dupe_on_band_mode(call, band, mode)
            total += int((result or {}).get("isdupe", 0) or 0)
        return {"isdupe": total}

    start_time = _start_date(self)
    if start_time is None:
        return _dupe_sum_on_band_mode()

    now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    idx = period_index(now, start_time)
    if idx is not None:
        bounds = period_bounds(idx, start_time)
        if bounds is not None:
            period_start, period_end = bounds
            return _dupe_sum_on_period(period_start, period_end)

    # Fallback outside defined windows.
    return _dupe_sum_on_band_mode()


def _current_mode_bucket(self) -> str:
    mode_bucket = normalize_mode(self.radio_state.get("mode", ""))
    if mode_bucket:
        return mode_bucket
    return normalize_mode(self.contact.get("Mode", ""))


def _next_serial_for_mode(self, mode_bucket: str) -> str:
    contacts = self.database.fetch_all_contacts_asc() or []
    count = 0
    for contact in contacts:
        if normalize_mode(contact.get("Mode", "")) == mode_bucket:
            count += 1
    return str(count + 1).zfill(3)


def _serial_mode_fallback(self) -> str:
    """Best-effort mode for serial prefill when radio mode is unavailable."""
    mode_bucket = _current_mode_bucket(self)
    if mode_bucket:
        return mode_bucket

    start_time = _start_date(self)
    if start_time is not None:
        now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
        idx = period_index(now, start_time)
        if idx is not None:
            pmode = period_mode(idx)
            if pmode:
                return pmode

    category = category_mode_bucket(self.contest_settings.get("ModeCategory", ""))
    if category in {"CW", "SSB"}:
        return category
    return "CW"


def _ensure_defaults(self) -> None:
    """Keep default entry fields populated after clearinputs/new contact."""
    own_locator = configured_own_locator4(self)
    if not self.other_3.text().strip():
        self.other_3.setText(own_locator)
    if not self.other_1.text().strip():
        self.other_1.setText(_next_serial_for_mode(self, _serial_mode_fallback(self)))


def post_clearinputs(self) -> None:
    """Called from MainWindow.clearinputs() after generic field clears."""
    _ensure_defaults(self)


def predupe(self):
    """Called after callsign entered."""
    _ensure_defaults(self)


def prefill(self):
    """Prefill sent serial, independent for CW and SSB."""
    _ensure_defaults(self)


def set_contact_vars(self):
    """Contest specific contact field mapping."""
    sent_serial = self.other_1.text().strip().zfill(3)
    recv_serial_input = self.other_2.text().strip()
    recv_serial = recv_serial_input.zfill(3) if recv_serial_input else ""
    own_locator = configured_own_locator4(self)
    self.other_3.setText(own_locator)
    recv_locator = normalize_locator4(self.other_4.text())
    recv_exchange = f"{recv_serial} {recv_locator}".strip()

    self.contact["SNT"] = self.sent.text()
    self.contact["RCV"] = self.receive.text()
    self.contact["SentNr"] = f"{sent_serial} {own_locator}".strip()
    self.contact["NR"] = recv_exchange

    _rcv_serial, locator4 = parse_received_exchange(recv_exchange)
    mode_bucket = _current_mode_bucket(self)
    band = normalize_band(self.contact.get("Band", ""), self.contact.get("Freq", 0))

    own_locator4 = normalize_locator4(own_locator)
    if (
        not locator4
        or locator4 == own_locator4
        or not mode_bucket
        or band not in {"80m", "40m"}
    ):
        self.contact["IsMultiplier1"] = 0
        _warn_if_invalid_exchange(self, recv_serial, recv_locator)
        _warn_if_invalid_own_locator(self, own_locator)
        _warn_if_outside_window(self, mode_bucket)
        return

    start_time = _start_date(self)
    if start_time is None:
        self.contact["IsMultiplier1"] = 0
        return

    now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    idx = period_index(now, start_time) or 0

    contacts = self.database.fetch_all_contacts_asc() or []
    seen = False
    for contact in contacts:
        old_ts = contact_timestamp(contact)
        old_idx = period_index(old_ts, start_time) if old_ts else None
        old_mode = normalize_mode(contact.get("Mode", ""))
        if (old_idx if old_idx is not None else 0) != idx or old_mode != mode_bucket:
            continue
        old_band = normalize_band(contact.get("Band", ""), contact.get("Freq", 0))
        if old_band != band:
            continue
        _old_serial, old_grid = parse_received_exchange(contact.get("NR", ""))
        if old_grid == locator4:
            seen = True
            break

    self.contact["IsMultiplier1"] = 0 if seen else 1
    _warn_if_invalid_exchange(self, recv_serial, recv_locator)
    _warn_if_invalid_own_locator(self, own_locator)


def _warn_if_start_unusual(self) -> None:
    start_time = _start_date(self)
    if start_time is None:
        return
    if start_time.hour != 13 or start_time.minute != 0:
        if not getattr(self, "_nrrl_vinter_start_warned", False):
            self.show_message_box(
                "NRRL Vintertest: set Start UTC to Saturday 13:00 UTC for correct periods.",
                blocking=False,
            )
            self._nrrl_vinter_start_warned = True


def _warn_if_invalid_exchange(self, recv_serial: str, recv_locator: str) -> None:
    recv_exchange = f"{recv_serial} {recv_locator}".strip()
    if (recv_serial or recv_locator) and parse_received_exchange(recv_exchange) == ("", ""):
        self.show_message_box(
            f"NRRL Vintertest: invalid received exchange '{recv_exchange}'. Use separate serial and 4-char locator.",
            blocking=False,
        )


def _warn_if_invalid_own_locator(self, locator4: str) -> None:
    if not normalize_locator4(locator4) and not getattr(self, "_nrrl_vinter_grid_warned", False):
        self.show_message_box(
            "NRRL Vintertest: set Station Settings -> GridSquare to a valid locator (first 4 chars used).",
            blocking=False,
        )
        self._nrrl_vinter_grid_warned = True


def _warn_if_outside_window(self, mode_bucket: str) -> None:
    if not mode_bucket:
        return
    start_time = _start_date(self)
    if start_time is None:
        return
    now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    idx = period_index(now, start_time)
    if idx is None or period_mode(idx) != mode_bucket:
        warned_modes = getattr(self, "_nrrl_vinter_outside_window_warned_modes", set())
        if mode_bucket in warned_modes:
            return
        self.show_message_box(
            f"NRRL Vintertest: {mode_bucket} QSO is outside official period (it will still be logged/scored).",
            blocking=False,
        )
        warned_modes.add(mode_bucket)
        self._nrrl_vinter_outside_window_warned_modes = warned_modes


def points(self):
    """Per-contact points during logging."""
    if self.contact_is_dupe > 0:
        return 0

    category_bucket = category_mode_bucket(self.contest_settings.get("ModeCategory", ""))
    mode_bucket = _current_mode_bucket(self)
    if not mode_bucket:
        return 0
    if category_bucket in {"CW", "SSB"} and mode_bucket != category_bucket:
        return 0
    band = normalize_band(self.contact.get("Band", ""), self.contact.get("Freq", 0))

    return qso_points_for_call_and_band(self.contact.get("Call", ""), band)


def show_mults(self):
    """Return multiplier count for score panel."""
    start_time = _start_date(self)
    if start_time is None:
        return 0
    scores = calculate_scores_from_contacts(
        self.database.fetch_all_contacts_asc() or [],
        start_time,
        self.contest_settings.get("ModeCategory", ""),
        configured_own_locator4(self),
    )
    category_bucket = category_mode_bucket(self.contest_settings.get("ModeCategory", ""))
    if category_bucket == "CW":
        return scores["cw_mults"]
    if category_bucket == "SSB":
        return scores["ssb_mults"]
    return scores["cw_mults"] + scores["ssb_mults"]


def show_qso(self):
    """Return qso count."""
    result = self.database.fetch_qso_count()
    if result:
        return int(result.get("qsos", 0))
    return 0


def calc_score(self):
    """Return calculated score."""
    start_time = _start_date(self)
    if start_time is None:
        return 0
    scores = calculate_scores_from_contacts(
        self.database.fetch_all_contacts_asc() or [],
        start_time,
        self.contest_settings.get("ModeCategory", ""),
        configured_own_locator4(self),
    )
    return int(scores["total_score"])


def adif(self):
    """Generate ADIF."""
    gen_adif(self, cabrillo_name, contest_id)


def output_cabrillo_line(line_to_output, ending, file_descriptor, file_encoding):
    """Write line with safe encoding."""
    print(
        line_to_output.encode(file_encoding, errors="ignore").decode(),
        end=ending,
        file=file_descriptor,
    )


def _mode_contacts_for_export(self, mode_bucket: str) -> list[dict]:
    contacts = self.database.fetch_all_contacts_asc() or []
    selected = []
    for contact in contacts:
        norm_mode = normalize_mode(contact.get("Mode", ""))
        if norm_mode == mode_bucket:
            selected.append(contact)
    return selected


def _write_cabrillo_file(self, file_encoding: str, mode_bucket: str, scores: dict) -> str:
    now = datetime.datetime.now()
    date_time = now.strftime("%Y-%m-%d_%H-%M-%S")
    filename = (
        str(Path.home())
        + "/"
        + f"{self.station.get('Call', '').upper()}_{cabrillo_name}_{mode_bucket}_{date_time}.log"
    )

    if mode_bucket == "CW":
        claimed_score = scores["cw_score"]
    else:
        claimed_score = scores["ssb_score"]

    log = _mode_contacts_for_export(self, mode_bucket)

    with open(filename, "w", encoding=file_encoding, newline="") as file_descriptor:
        output_cabrillo_line("START-OF-LOG: 3.0", "\r\n", file_descriptor, file_encoding)
        output_cabrillo_line(
            f"LOCATION: {self.station.get('ARRLSection', '')}",
            "\r\n",
            file_descriptor,
            file_encoding,
        )
        output_cabrillo_line(
            f"CALLSIGN: {self.station.get('Call', '')}",
            "\r\n",
            file_descriptor,
            file_encoding,
        )
        if self.station.get("Club", ""):
            output_cabrillo_line(
                f"CLUB: {self.station.get('Club', '').upper()}",
                "\r\n",
                file_descriptor,
                file_encoding,
            )
        output_cabrillo_line(
            f"CONTEST: {cabrillo_name}", "\r\n", file_descriptor, file_encoding
        )
        output_cabrillo_line(
            f"CATEGORY-OPERATOR: {self.contest_settings.get('OperatorCategory', '')}",
            "\r\n",
            file_descriptor,
            file_encoding,
        )
        output_cabrillo_line(
            f"CATEGORY-ASSISTED: {self.contest_settings.get('AssistedCategory', '')}",
            "\r\n",
            file_descriptor,
            file_encoding,
        )
        output_cabrillo_line(
            f"CATEGORY-BAND: {self.contest_settings.get('BandCategory', '')}",
            "\r\n",
            file_descriptor,
            file_encoding,
        )
        output_cabrillo_line(
            f"CATEGORY-MODE: {mode_bucket}", "\r\n", file_descriptor, file_encoding
        )
        output_cabrillo_line(
            f"CATEGORY-POWER: {self.contest_settings.get('PowerCategory', '')}",
            "\r\n",
            file_descriptor,
            file_encoding,
        )
        if self.contest_settings.get("StationCategory", ""):
            output_cabrillo_line(
                f"CATEGORY-STATION: {self.contest_settings.get('StationCategory', '')}",
                "\r\n",
                file_descriptor,
                file_encoding,
            )
        output_cabrillo_line(
            f"CATEGORY-TRANSMITTER: {self.contest_settings.get('TransmitterCategory', '')}",
            "\r\n",
            file_descriptor,
            file_encoding,
        )
        output_cabrillo_line(
            f"CLAIMED-SCORE: {claimed_score}", "\r\n", file_descriptor, file_encoding
        )

        ops = ""
        list_of_ops = self.database.get_ops()
        for op in list_of_ops:
            ops += f"{op.get('Operator', '')}, "
        if self.station.get("Call", "") not in ops:
            ops += f"@{self.station.get('Call', '')}"
        else:
            ops = ops.rstrip(", ")
        output_cabrillo_line(f"OPERATORS: {ops}", "\r\n", file_descriptor, file_encoding)

        output_cabrillo_line(
            f"NAME: {self.station.get('Name', '')}", "\r\n", file_descriptor, file_encoding
        )
        output_cabrillo_line(
            f"ADDRESS: {self.station.get('Street1', '')}",
            "\r\n",
            file_descriptor,
            file_encoding,
        )
        output_cabrillo_line(
            f"ADDRESS-CITY: {self.station.get('City', '')}",
            "\r\n",
            file_descriptor,
            file_encoding,
        )
        output_cabrillo_line(
            f"ADDRESS-STATE-PROVINCE: {self.station.get('State', '')}",
            "\r\n",
            file_descriptor,
            file_encoding,
        )
        output_cabrillo_line(
            f"ADDRESS-POSTALCODE: {self.station.get('Zip', '')}",
            "\r\n",
            file_descriptor,
            file_encoding,
        )
        output_cabrillo_line(
            f"ADDRESS-COUNTRY: {self.station.get('Country', '')}",
            "\r\n",
            file_descriptor,
            file_encoding,
        )
        if self.station.get("GridSquare", ""):
            output_cabrillo_line(
                f"GRID-LOCATOR: {self.station.get('GridSquare', '')}",
                "\r\n",
                file_descriptor,
                file_encoding,
            )
        output_cabrillo_line(
            f"EMAIL: {self.station.get('Email', '')}",
            "\r\n",
            file_descriptor,
            file_encoding,
        )

        output_cabrillo_line(
            f"SOAPBOX: CW points {scores['cw_points']} mults {scores['cw_mults']} score {scores['cw_score']}",
            "\r\n",
            file_descriptor,
            file_encoding,
        )
        output_cabrillo_line(
            f"SOAPBOX: SSB points {scores['ssb_points']} mults {scores['ssb_mults']} score {scores['ssb_score']}",
            "\r\n",
            file_descriptor,
            file_encoding,
        )
        output_cabrillo_line(
            f"SOAPBOX: TOTAL SCORE {scores['total_score']}",
            "\r\n",
            file_descriptor,
            file_encoding,
        )

        output_cabrillo_line(
            f"CREATED-BY: Not1MM v{__version__} - NRRL Vintertest plugin v{__plugin_version__}",
            "\r\n",
            file_descriptor,
            file_encoding,
        )

        for contact in log:
            the_date_and_time = contact.get("TS", "")
            themode = normalize_mode(contact.get("Mode", ""))
            frequency = str(round(contact.get("Freq", "0"))).rjust(5)
            loggeddate = the_date_and_time[:10]
            loggedtime = the_date_and_time[11:13] + the_date_and_time[14:16]
            output_cabrillo_line(
                f"QSO: {frequency} {themode} {loggeddate} {loggedtime} "
                f"{contact.get('StationPrefix', '').ljust(13)} "
                f"{str(contact.get('SNT', '')).ljust(3)} "
                f"{str(contact.get('SentNr', '')).ljust(12)} "
                f"{contact.get('Call', '').ljust(13)} "
                f"{str(contact.get('RCV', '')).ljust(3)} "
                f"{str(contact.get('NR', '')).ljust(12)}",
                "\r\n",
                file_descriptor,
                file_encoding,
            )

        output_cabrillo_line("END-OF-LOG:", "\r\n", file_descriptor, file_encoding)

    return filename


def cabrillo(self, file_encoding):
    """Generate Cabrillo file(s)."""
    logger.debug("******Cabrillo*****")
    logger.debug("Station: %s", f"{self.station}")
    logger.debug("Contest: %s", f"{self.contest_settings}")

    start_time = _start_date(self)
    if start_time is None:
        self.show_message_box("NRRL Vintertest: invalid StartDate.")
        return

    scores = calculate_scores_from_contacts(
        self.database.fetch_all_contacts_asc() or [],
        start_time,
        self.contest_settings.get("ModeCategory", ""),
        configured_own_locator4(self),
    )

    category_bucket = category_mode_bucket(self.contest_settings.get("ModeCategory", ""))
    targets = ["CW", "SSB"] if category_bucket == "MIXED" else [category_bucket]

    try:
        files = []
        for target in targets:
            files.append(_write_cabrillo_file(self, file_encoding, target, scores))
        if len(files) == 1:
            self.show_message_box(f"Cabrillo saved to: {files[0]}")
        else:
            self.show_message_box("Cabrillo saved to:\n" + "\n".join(files))
    except IOError as exception:
        logger.critical("cabrillo: IO error: %s", exception)
        self.show_message_box(f"Error saving Cabrillo: {exception}")


def recalculate_mults(self):
    """Recalculate points and multipliers for all logged QSOs in contest."""
    contacts = self.database.fetch_all_contacts_asc() or []
    if not contacts:
        return

    start_time = _start_date(self)
    own_locator4 = normalize_locator4(configured_own_locator4(self))
    category_bucket = category_mode_bucket(self.contest_settings.get("ModeCategory", ""))
    seen = {"CW": set(), "SSB": set()}
    seen_qso = set()

    def _sort_key(contact: dict):
        ts = contact_timestamp(contact)
        return ts if ts is not None else datetime.datetime.max

    for contact in sorted(contacts, key=_sort_key):
        mode_bucket = normalize_mode(contact.get("Mode", ""))
        if mode_bucket not in {"CW", "SSB"}:
            contact["Points"] = 0
            contact["IsMultiplier1"] = 0
            self.database.change_contact(contact)
            continue

        if category_bucket in {"CW", "SSB"} and mode_bucket != category_bucket:
            contact["Points"] = 0
            contact["IsMultiplier1"] = 0
            self.database.change_contact(contact)
            continue

        band = normalize_band(contact.get("Band", ""), contact.get("Freq", 0))
        ts = contact_timestamp(contact)
        idx = period_index(ts, start_time) if (start_time and ts) else None
        qso_key = (
            idx if idx is not None else 0,
            str(contact.get("Call", "")).strip().upper(),
            band,
            mode_bucket,
        )
        if qso_key in seen_qso:
            contact["Points"] = 0
        else:
            seen_qso.add(qso_key)
            contact["Points"] = qso_points_for_call_and_band(contact.get("Call", ""), band)

        contact["IsMultiplier1"] = 0
        _serial, locator4 = parse_received_exchange(contact.get("NR", ""))
        if (
            contact["Points"] > 0
            and locator4
            and locator4 != own_locator4
            and band in {"80m", "40m"}
        ):
            mult_key = ((idx if idx is not None else 0), band, locator4)
            if mult_key not in seen[mode_bucket]:
                seen[mode_bucket].add(mult_key)
                contact["IsMultiplier1"] = 1

        self.database.change_contact(contact)


def set_self(the_outie):
    """Set alter ego."""
    globals()["ALTEREGO"] = the_outie
