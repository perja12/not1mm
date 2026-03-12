"""NRRL Fylkestest contest plugin."""

# pylint: disable=invalid-name, unused-argument, unused-variable, c-extension-no-member, unused-import

import csv
import datetime
import logging
import re
from pathlib import Path

from not1mm.lib.plugin_common import gen_adif, imp_adif, get_points
from not1mm.lib.version import __version__
import not1mm.fsutils as fsutils

logger = logging.getLogger(__name__)

__plugin_version__ = "0.1"

EXCHANGE_HINT = "Own county + letter (OSL A)"

name = "NRRL Fylkestest"
contest_id = "NRRLFYLKE"
cabrillo_name = "NRRLFYLKE"
mode = "CW"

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

advance_on_space = [True, True, True, True, True, True, True]

# 5 Contest specific dupe check (period based).
dupe_type = 5

COUNTY_CODES = {
    "OSL": "A",
    "OST": "O",
    "AKE": "H",
    "INN": "E",
    "BUS": "K",
    "VES": "Y",
    "TEL": "Z",
    "AGD": "I",
    "ROG": "R",
    "VED": "D",
    "MOR": "M",
    "TRO": "U",
    "NOR": "W",
    "TRM": "T",
    "FIN": "X",
    "JAN": "J",
    "BJO": "B",
    "SVA": "S",
}

COUNTY_RE = re.compile(r"^[A-Z]{3}$")
LETTER_RE = re.compile(r"^[A-Z]$")


def _load_county_codes() -> dict[str, str]:
    """Load county codes from CSV file when available."""
    candidates = [
        Path(__file__).resolve().parents[2] / "nrrl_fylkestest_codes.csv",
        fsutils.APP_DATA_PATH / "nrrl_fylkestest_codes.csv",
    ]
    for candidate in candidates:
        if not candidate.exists():
            continue
        try:
            with open(candidate, "rt", encoding="utf-8") as handle:
                reader = csv.reader(handle, delimiter=";")
                mapping: dict[str, str] = {}
                for row in reader:
                    if not row or row[0].startswith("#"):
                        continue
                    if len(row) < 3:
                        continue
                    _county_name, letter, abbrev = row[0], row[1], row[2]
                    if not abbrev or not letter:
                        continue
                    mapping[abbrev.strip().upper()] = letter.strip().upper()
                if mapping:
                    return mapping
        except (OSError, UnicodeDecodeError):
            logger.warning("Failed to read county codes from %s", candidate)
    return COUNTY_CODES


COUNTY_MAP = _load_county_codes()
COUNTY_LETTERS = set(COUNTY_MAP.values())


def parse_exchange(exchange: str) -> tuple[str, str]:
    """Return (county_abbrev, county_letter) for a valid exchange."""
    parts = str(exchange).strip().upper().split()
    if len(parts) != 2:
        return "", ""
    county, letter = parts
    if not COUNTY_RE.match(county):
        return "", ""
    if not LETTER_RE.match(letter):
        return "", ""
    if county not in COUNTY_MAP:
        return "", ""
    return county, letter


def validate_exchange_parts(county: str, letter: str) -> bool:
    """Return True if county and letter are valid."""
    county = county.strip().upper()
    letter = letter.strip().upper()
    if not COUNTY_RE.match(county):
        return False
    if not LETTER_RE.match(letter):
        return False
    if county not in COUNTY_MAP:
        return False
    if letter not in COUNTY_LETTERS:
        return False
    return True


def is_valid_county_code(county: str) -> bool:
    """Return True if county code is valid."""
    county = county.strip().upper()
    return bool(COUNTY_RE.match(county) and county in COUNTY_MAP)


def is_valid_county_letter(letter: str) -> bool:
    """Return True if county letter is valid."""
    letter = letter.strip().upper()
    return bool(LETTER_RE.match(letter) and letter in COUNTY_LETTERS)


def extract_county_abbrev(exchange: str) -> str:
    """Extract county abbreviation from an exchange string."""
    county, _ = parse_exchange(exchange)
    if county and county in COUNTY_MAP:
        return county
    return ""


def extract_county_letter(exchange: str) -> str:
    """Extract county letter from an exchange string."""
    county, letter = parse_exchange(exchange)
    if county and letter and letter in COUNTY_LETTERS:
        return letter
    return ""


def build_sent_exchange(
    previous_county: str, own_county: str, own_letter: str
) -> str:
    """Build the sent exchange for the next QSO."""
    county = previous_county.strip().upper() if previous_county else ""
    if not county:
        county = own_county.strip().upper()
    if not county or not own_letter:
        return ""
    return f"{county} {own_letter.strip().upper()}"


def build_periods(start_time: datetime.datetime) -> list[tuple[datetime.datetime, datetime.datetime]]:
    """Return the four contest periods."""
    return [
        (start_time, start_time + datetime.timedelta(hours=2)),
        (start_time + datetime.timedelta(hours=6), start_time + datetime.timedelta(hours=8)),
        (start_time + datetime.timedelta(hours=24), start_time + datetime.timedelta(hours=26)),
        (start_time + datetime.timedelta(hours=30), start_time + datetime.timedelta(hours=32)),
    ]


def period_index(
    timestamp: datetime.datetime, start_time: datetime.datetime
) -> int | None:
    """Return 1-based period index for a timestamp, or None."""
    for idx, (period_start, period_end) in enumerate(build_periods(start_time), start=1):
        if period_start <= timestamp < period_end:
            return idx
    return None


def calculate_mults_from_contacts(
    contacts: list[dict], start_time: datetime.datetime, own_letter: str
) -> int:
    """Count multipliers by period and band, excluding own county letter."""
    seen: set[tuple[int, str, str]] = set()
    for contact in contacts:
        ts = contact.get("TS", "")
        band = contact.get("Band", "")
        if not ts or not band:
            continue
        try:
            ts_value = datetime.datetime.strptime(ts, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
        idx = period_index(ts_value, start_time)
        if idx is None:
            continue
        letter = extract_county_letter(contact.get("NR", ""))
        if not letter or letter == own_letter:
            continue
        seen.add((idx, band, letter))
    return len(seen)


def init_contest(self):
    """setup plugin"""
    set_tab_next(self)
    set_tab_prev(self)
    interface(self)
    self.next_field = self.other_2
    self.setTabOrder(self.callsign, self.other_2)
    self.setTabOrder(self.other_2, self.other_4)
    self.setTabOrder(self.other_4, self.callsign)
    for field in (self.other_1, self.other_2, self.other_3, self.other_4):
        field.textChanged.connect(lambda _text=None: validate_fields(self))
    _warn_if_start_outside_window(self)


def interface(self):
    """Setup user interface"""
    self.field1.show()
    self.field2.show()
    self.field3.show()
    self.field4.show()
    self.field5.show()
    self.field6.show()
    self.snt_label.setText("SNT")
    self.field1.setAccessibleName("RST Sent")
    self.other_label.setText("Sent Fylke")
    self.field3.setAccessibleName("Sent county code")
    self.exch_label.setText("Rcvd Fylke")
    self.field4.setAccessibleName("Received county code")
    self.other_label2.setText("Sent Bokstav")
    self.field5.setAccessibleName("Sent county letter")
    self.exch_label2.setText("Rcvd Bokstav")
    self.field6.setAccessibleName("Received county letter")
    self.other_1.setMaxLength(3)
    self.other_2.setMaxLength(3)
    self.other_3.setMaxLength(1)
    self.other_4.setMaxLength(1)


def reset_label(self):
    """reset label after field cleared"""


def set_tab_next(self):
    """Set TAB Advances"""
    self.tab_next = {
        self.callsign: self.other_2,
        self.sent: self.receive,
        self.receive: self.other_1,
        self.other_1: self.other_3,
        self.other_3: self.other_2,
        self.other_2: self.other_4,
        self.other_4: self.callsign,
    }


def set_tab_prev(self):
    """Set TAB Advances"""
    self.tab_prev = {
        self.callsign: self.other_4,
        self.sent: self.callsign,
        self.receive: self.sent,
        self.other_1: self.receive,
        self.other_3: self.other_1,
        self.other_2: self.other_3,
        self.other_4: self.other_2,
    }


def _start_date(self) -> datetime.datetime | None:
    start_date = self.contest_settings.get("StartDate", "")
    try:
        return datetime.datetime.strptime(start_date, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        logger.warning("Invalid StartDate: %s", start_date)
        return None


def specific_contest_check_dupe(self, call):
    """Dupe checking per band and period."""
    mode = self.radio_state.get("mode", "")
    start_time = _start_date(self)
    if start_time is None:
        return self.database.check_dupe_on_band_mode(
            call, self.contact.get("Band", ""), mode
        )

    now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    for period_start, period_end in build_periods(start_time):
        if period_start <= now < period_end:
            return self.database.check_dupe_on_period_mode(
                call,
                self.contact.get("Band", ""),
                mode,
                period_start.strftime("%Y-%m-%d %H:%M:%S"),
                period_end.strftime("%Y-%m-%d %H:%M:%S"),
            )
    return self.database.check_dupe_on_band_mode(call, self.contact.get("Band", ""), mode)


def set_contact_vars(self):
    """Contest Specific"""
    sent_county = self.other_1.text().upper().strip()
    sent_letter = self.other_3.text().upper().strip()
    rcv_county = self.other_2.text().upper().strip()
    rcv_letter = self.other_4.text().upper().strip()
    sent_exchange = f"{sent_county} {sent_letter}".strip()
    rcv_exchange = f"{rcv_county} {rcv_letter}".strip()
    _warn_if_invalid_exchange(self, sent_county, sent_letter, rcv_county, rcv_letter)
    _warn_if_outside_window(self)

    self.contact["SNT"] = self.sent.text()
    self.contact["RCV"] = self.receive.text()
    self.contact["SentNr"] = sent_exchange
    self.contact["NR"] = rcv_exchange

    _own_county, own_letter = parse_exchange(
        self.contest_settings.get("SentExchange", "")
    )
    if not rcv_letter or rcv_letter == own_letter:
        self.contact["IsMultiplier1"] = 0
        return

    start_time = _start_date(self)
    if start_time is None:
        self.contact["IsMultiplier1"] = 0
        return

    now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    for period_start, period_end in build_periods(start_time):
        if period_start <= now < period_end:
            period_start_str = period_start.strftime("%Y-%m-%d %H:%M:%S")
            period_end_str = period_end.strftime("%Y-%m-%d %H:%M:%S")
            band = self.contact.get("Band", "")
            query = (
                "select count(*) as county_count from dxlog "
                f"where ContestNR = {self.pref.get('contest', '1')} "
                f"and Band = '{band}' "
                f"and TS >= '{period_start_str}' and TS <= '{period_end_str}' "
                f"and NR like '% {rcv_letter}';"
            )
            result = self.database.exec_sql(query)
            count = int(result.get("county_count", 0)) if result else 0
            self.contact["IsMultiplier1"] = 1 if count == 0 else 0
            return
    self.contact["IsMultiplier1"] = 0


def predupe(self):
    """called after callsign entered"""


def _last_received_county(self) -> str:
    query = (
        "select NR from dxlog "
        f"where ContestNR = {self.pref.get('contest', '1')} "
        "order by TS desc limit 1;"
    )
    result = self.database.exec_sql(query)
    if not result:
        return ""
    return extract_county_abbrev(result.get("NR", ""))


def prefill(self):
    """Prefill sent exchange using last received county."""
    own_county, own_letter = parse_exchange(
        self.contest_settings.get("SentExchange", "")
    )
    previous_county = _last_received_county(self)
    exchange = build_sent_exchange(previous_county, own_county, own_letter)
    county, letter = parse_exchange(exchange)
    if not self.other_1.text():
        self.other_1.setText(county)
    if not self.other_3.text():
        self.other_3.setText(letter)
    validate_fields(self)


def _apply_field_state(field, is_valid: bool) -> None:
    """Apply validation style to input fields."""
    if is_valid:
        field.setStyleSheet("text-transform: uppercase;")
    else:
        field.setStyleSheet("text-transform: uppercase; border: 2px solid #c00;")


def validate_fields(self) -> None:
    """Validate county and letter fields and mark invalid ones."""
    sent_county = self.other_1.text()
    sent_letter = self.other_3.text()
    rcv_county = self.other_2.text()
    rcv_letter = self.other_4.text()

    _apply_field_state(
        self.other_1, True if not sent_county else is_valid_county_code(sent_county)
    )
    _apply_field_state(
        self.other_3, True if not sent_letter else is_valid_county_letter(sent_letter)
    )
    _apply_field_state(
        self.other_2, True if not rcv_county else is_valid_county_code(rcv_county)
    )
    _apply_field_state(
        self.other_4, True if not rcv_letter else is_valid_county_letter(rcv_letter)
    )


def _warn_if_start_outside_window(self) -> None:
    """Warn if Start UTC doesn't align with contest periods."""
    start_time = _start_date(self)
    if start_time is None:
        return
    if start_time.hour != 7 or start_time.minute != 0:
        if not getattr(self, "_nrrl_start_warned", False):
            self.show_message_box(
                "NRRL Fylkestest: Start UTC should be Saturday 07:00 UTC for correct periods.",
                blocking=False,
            )
            self._nrrl_start_warned = True


def _warn_if_outside_window(self) -> None:
    """Warn if a QSO is logged outside contest periods."""
    start_time = _start_date(self)
    if start_time is None:
        return
    now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    if period_index(now, start_time) is None:
        self.show_message_box(
            "NRRL Fylkestest: QSO time is outside contest periods.",
            blocking=False,
        )


def _warn_if_invalid_exchange(
    self, sent_county: str, sent_letter: str, rcv_county: str, rcv_letter: str
) -> None:
    """Warn when county codes/letters are invalid."""
    if sent_county and not is_valid_county_code(sent_county):
        self.show_message_box(
            f"NRRL Fylkestest: invalid sent county code '{sent_county}'.",
            blocking=False,
        )
    if sent_letter and not is_valid_county_letter(sent_letter):
        self.show_message_box(
            f"NRRL Fylkestest: invalid sent county letter '{sent_letter}'.",
            blocking=False,
        )
    if rcv_county and not is_valid_county_code(rcv_county):
        self.show_message_box(
            f"NRRL Fylkestest: invalid received county code '{rcv_county}'.",
            blocking=False,
        )
    if rcv_letter and not is_valid_county_letter(rcv_letter):
        self.show_message_box(
            f"NRRL Fylkestest: invalid received county letter '{rcv_letter}'.",
            blocking=False,
        )


def points(self):
    """Calc points."""
    if self.contact_is_dupe > 0:
        return 0
    return 2


def show_mults(self):
    """Return display string for mults."""
    start_time = _start_date(self)
    if start_time is None:
        return 0
    _own_county, own_letter = parse_exchange(
        self.contest_settings.get("SentExchange", "")
    )
    contacts = self.database.fetch_all_contacts_asc()
    if not contacts:
        return 0
    return calculate_mults_from_contacts(contacts, start_time, own_letter)


def show_qso(self):
    """Return qso count"""
    result = self.database.fetch_qso_count()
    if result:
        return int(result.get("qsos", 0))
    return 0


def calc_score(self):
    """Return calculated score"""
    mults = show_mults(self)
    result = self.database.fetch_points()
    if result is not None:
        score = result.get("Points", "0")
        if score is None:
            score = "0"
        contest_points = int(score)
        return contest_points * int(mults)
    return 0


def adif(self):
    """Call the generate ADIF function"""
    gen_adif(self, cabrillo_name, contest_id)


def output_cabrillo_line(line_to_output, ending, file_descriptor, file_encoding):
    """"""
    print(
        line_to_output.encode(file_encoding, errors="ignore").decode(),
        end=ending,
        file=file_descriptor,
    )


def cabrillo(self, file_encoding):
    """Generates Cabrillo file."""
    logger.debug("******Cabrillo*****")
    logger.debug("Station: %s", f"{self.station}")
    logger.debug("Contest: %s", f"{self.contest_settings}")
    now = datetime.datetime.now()
    date_time = now.strftime("%Y-%m-%d_%H-%M-%S")
    filename = (
        str(Path.home())
        + "/"
        + f"{self.station.get('Call', '').upper()}_{cabrillo_name}_{date_time}.log"
    )
    logger.debug("%s", filename)
    log = self.database.fetch_all_contacts_asc()
    try:
        with open(filename, "w", encoding=file_encoding, newline="") as file_descriptor:
            output_cabrillo_line(
                "START-OF-LOG: 3.0",
                "\r\n",
                file_descriptor,
                file_encoding,
            )
            output_cabrillo_line(
                f"LOCATION: {self.station.get('ARRLSection', '')}",
                "\r\n",
                file_descriptor,
                file_encoding,
            )
            output_cabrillo_line(
                f"CALLSIGN: {self.station.get('Call','')}",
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
                f"CONTEST: {cabrillo_name}",
                "\r\n",
                file_descriptor,
                file_encoding,
            )
            output_cabrillo_line(
                f"CATEGORY-OPERATOR: {self.contest_settings.get('OperatorCategory','')}",
                "\r\n",
                file_descriptor,
                file_encoding,
            )
            output_cabrillo_line(
                f"CATEGORY-ASSISTED: {self.contest_settings.get('AssistedCategory','')}",
                "\r\n",
                file_descriptor,
                file_encoding,
            )
            output_cabrillo_line(
                f"CATEGORY-BAND: {self.contest_settings.get('BandCategory','')}",
                "\r\n",
                file_descriptor,
                file_encoding,
            )
            output_cabrillo_line(
                f"CATEGORY-MODE: {self.contest_settings.get('ModeCategory','')}",
                "\r\n",
                file_descriptor,
                file_encoding,
            )
            output_cabrillo_line(
                f"CATEGORY-POWER: {self.contest_settings.get('PowerCategory','')}",
                "\r\n",
                file_descriptor,
                file_encoding,
            )
            if self.contest_settings.get("StationCategory", ""):
                output_cabrillo_line(
                    f"CATEGORY-STATION: {self.contest_settings.get('StationCategory','')}",
                    "\r\n",
                    file_descriptor,
                    file_encoding,
                )
            output_cabrillo_line(
                f"CATEGORY-TRANSMITTER: {self.contest_settings.get('TransmitterCategory','')}",
                "\r\n",
                file_descriptor,
                file_encoding,
            )
            output_cabrillo_line(
                f"CLAIMED-SCORE: {calc_score(self)}",
                "\r\n",
                file_descriptor,
                file_encoding,
            )
            ops = ""
            list_of_ops = self.database.get_ops()
            for op in list_of_ops:
                ops += f"{op.get('Operator', '')}, "
            if self.station.get("Call", "") not in ops:
                ops += f"@{self.station.get('Call','')}"
            else:
                ops = ops.rstrip(", ")
            output_cabrillo_line(
                f"OPERATORS: {ops}",
                "\r\n",
                file_descriptor,
                file_encoding,
            )
            output_cabrillo_line(
                f"NAME: {self.station.get('Name', '')}",
                "\r\n",
                file_descriptor,
                file_encoding,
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
                    f"GRID-LOCATOR: {self.station.get('GridSquare','')}",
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
            if self.contest_settings.get("Soapbox", ""):
                output_cabrillo_line(
                    f"SOAPBOX: {self.contest_settings.get('Soapbox', '')}",
                    "\r\n",
                    file_descriptor,
                    file_encoding,
                )
            output_cabrillo_line(
                f"CREATED-BY: Not1MM v{__version__} - NRRL Fylkestest plugin v{__plugin_version__}",
                "\r\n",
                file_descriptor,
                file_encoding,
            )
            for contact in log:
                the_date_and_time = contact.get("TS", "")
                themode = contact.get("Mode", "")
                frequency = str(round(contact.get("Freq", "0"))).rjust(5)
                loggeddate = the_date_and_time[:10]
                loggedtime = the_date_and_time[11:13] + the_date_and_time[14:16]
                output_cabrillo_line(
                    f"QSO: {frequency} {themode} {loggeddate} {loggedtime} "
                    f"{contact.get('StationPrefix', '').ljust(13)} "
                    f"{str(contact.get('SNT', '')).ljust(3)} "
                    f"{str(contact.get('SentNr', '')).ljust(6)} "
                    f"{contact.get('Call', '').ljust(13)} "
                    f"{str(contact.get('RCV', '')).ljust(3)} "
                    f"{str(contact.get('NR', '')).ljust(6)}",
                    "\r\n",
                    file_descriptor,
                    file_encoding,
                )
            output_cabrillo_line("END-OF-LOG:", "\r\n", file_descriptor, file_encoding)
        self.show_message_box(f"Cabrillo saved to: {filename}")
    except IOError as exception:
        logger.critical("cabrillo: IO error: %s, writing to %s", exception, filename)
        self.show_message_box(f"Error saving Cabrillo: {exception} {filename}")
        return


def recalculate_mults(self):
    """Recalculate multipliers after edits."""
    return


def set_self(the_outie):
    """..."""
    globals()["ALTEREGO"] = the_outie
