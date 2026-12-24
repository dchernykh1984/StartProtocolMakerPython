"""Pure-logic helpers for Start Protocol Maker (no GUI dependencies)."""

from __future__ import annotations

import re
import time
import unicodedata
from collections import Counter

from app.paths import app_path

# ---------------------------------------------------------------------------
# time helpers
# ---------------------------------------------------------------------------


def get_time_from_seconds(original_time: float) -> str:
    """Format float seconds as 'D HH:MM:SS.mmm' (port of C++ getTimeFromSeconds)."""
    original_seconds = int(original_time)
    original_ms = original_time - original_seconds
    seconds = original_seconds % 60
    minutes = (original_seconds // 60) % 60
    hours = (original_seconds // 3600) % 24
    days = original_seconds // 86400
    milliseconds = int(original_ms * 1000)
    ms_str = str(milliseconds).zfill(3)
    return f"{days} {hours:02d}:{minutes:02d}:{seconds:02d}.{ms_str}"


def current_local_seconds() -> float:
    """Return current local time as float seconds (matches C++ _ftime - timezone)."""
    return time.time() - time.timezone


# ---------------------------------------------------------------------------
# field parsing
# ---------------------------------------------------------------------------

_FIELD_BREAKS = re.compile(r"[#\r\n\v\f\x1c-\x1e\x85\u2028\u2029]+")


def _protocol_text(value: str) -> str:
    """The legacy format has no escaping for field or record separators."""
    return _FIELD_BREAKS.sub(" ", value)


def get_field(line: str, idx: int, sep: str = "#") -> str:
    """Return idx-th token from a sep-delimited string."""
    parts = line.split(sep)
    return parts[idx] if idx < len(parts) else ""


def get_n_fields(line: str, sep: str = "#") -> int:
    """Number of sep-delimited fields (mirrors C++ getNumberOfFields)."""
    return len(line.split(sep)) - 1


def parse_competitor_line(line: str) -> dict[str, str]:
    """Parse a start-protocol line into a field dict."""
    f = lambda i: get_field(line, i)  # noqa: E731
    return {
        "number": f(0),
        "name": f(1),
        "group_and_laps": f(2) + ("#" + f(3) if f(3) else ""),
        "group": f(2),
        "laps": f(3),
        "stage": f(4),
        "year_of_birth": f(5),
        "team": f(6),
        "city": f(7),
        "comment": f(8) if get_n_fields(line) > 8 else "",
        "time_shift": f(9) if get_n_fields(line) > 9 else "0 00:00:00.000",
        # The site registrations the line belongs to. A line this version writes always
        # has the field (11 separators); an older writer's line does not, and the site
        # tells "unlinked" (present, empty) from "unknown" (absent).
        "refs": f(REFS_FIELD) if has_refs_field(line) else "",
        # The rider's timing chips (field 11), read by the chronometers; absent from
        # lines written before the field existed.
        "chips": f(CHIPS_FIELD) if has_chips_field(line) else "",
    }


def build_competitor_line(
    number: str,
    name: str,
    group_with_laps: str,
    stage: str,
    year_of_birth: str,
    team: str,
    city: str,
    comment: str,
    time_shift: str,
    refs: str = "",
    chips: str = "",
) -> str:
    """Build the #-delimited line stored in listBoxCompetitorsListSaveAs.

    The site-registration and chip fields are always written, even empty, so the line
    says it was written by a program that knows them.
    """
    # A group without a lap count is just its name (the combo box shows it so); the
    # laps field must still be there, empty, or every later field lands one place early.
    group, _, laps = group_with_laps.partition("#")
    fields = [
        number,
        name,
        group,
        laps,
        stage,
        year_of_birth,
        team,
        city,
        comment,
        time_shift,
        join_refs(split_refs(refs)),
        format_chips(chips),
    ]
    return "#".join(_protocol_text(value) for value in fields) + "#"


# ---------------------------------------------------------------------------
# site registration references (field 10)
# ---------------------------------------------------------------------------

REFS_FIELD = 10
_REF_SEPARATORS = re.compile(r"[\s,;]+")


def has_refs_field(line: str) -> bool:
    return get_n_fields(line) > REFS_FIELD


def split_refs(text: str) -> list[str]:
    """Tokens of a refs field, in order, without blanks, duplicates or a '#'."""
    tokens = [t for t in _REF_SEPARATORS.split(text.replace("#", " ")) if t]
    return list(dict.fromkeys(tokens))


def join_refs(tokens: list[str]) -> str:
    return ",".join(tokens)


def set_refs(line: str, refs: str) -> str:
    """The line with its refs field replaced, every other field kept as it is."""
    parts = line.split("#")
    value = join_refs(split_refs(refs))
    if has_refs_field(line):
        parts[REFS_FIELD] = value
        return "#".join(parts)
    while len(parts) < REFS_FIELD + 1:
        parts.append("")
    return "#".join([*parts[:REFS_FIELD], value, ""])


# ---------------------------------------------------------------------------
# timing chips (field 11)
# ---------------------------------------------------------------------------

CHIPS_FIELD = 11
# A semicolon separates the riders of a team, in stage order; a comma separates the
# ids of one rider.
_RIDER_SEPARATOR = ";"
_NOT_CHIP_CHARS = re.compile(r"[^A-Za-z0-9]")


def has_chips_field(line: str) -> bool:
    return get_n_fields(line) > CHIPS_FIELD


def _normalise_chip(token: str) -> str:
    return _NOT_CHIP_CHARS.sub("", token).upper()


# Full-width forms of the printable ASCII characters, as a PDF or an East Asian input
# method types them: U+FF01..U+FF5E is "!".."~" shifted by 0xFEE0.
_FULL_WIDTH = range(0xFF01, 0xFF5F)
_FULL_WIDTH_SHIFT = 0xFEE0


def _plain_char(c: str) -> str:
    # An invisible format character (zero-width space, BOM) becomes a space, not
    # nothing: between two pasted ids it is a separator the eye cannot see, and as a
    # space inside an id it makes the save show the joined result.
    if c.isspace() or unicodedata.category(c) == "Cf":
        return " "
    if ord(c) in _FULL_WIDTH:
        return chr(ord(c) - _FULL_WIDTH_SHIFT)
    return c


def _plain_chip_text(text: str) -> str:
    """Typed text with what copying adds made plain, and nothing else changed.

    Any space (a non-breaking one from a PDF) and any invisible format character
    (zero-width space, byte-order mark) becomes a space, a full-width letter, digit
    or comma its ASCII self. Not NFKC: it would also turn a numero sign into "No" and a
    Roman numeral into letters without a word. A Cyrillic letter stays, and is
    reported.
    """
    return "".join(map(_plain_char, text))


def _foreign(c: str) -> bool:
    """A letter or digit outside ASCII: a keyboard in the wrong layout, not a typo.

    Punctuation outside ASCII (an en dash from a PDF) is dropped like a hyphen.
    """
    return not c.isascii() and unicodedata.category(c)[0] in "LN"


def _raw_riders(text: str) -> list[list[str]]:
    """The typed ids of each rider as typed: riders between semicolons, ids between
    commas, stripped, empty ones dropped. A semicolon with nothing after it at the end
    starts no rider. Every other chip helper starts here."""
    riders = [
        [t.strip() for t in part.split(",") if t.strip()]
        for part in _plain_chip_text(text).split(_RIDER_SEPARATOR)
    ]
    while riders and not riders[-1]:
        riders.pop()
    return riders


def _chip_key(token: str) -> str:
    """How an id is compared: normalised, or as typed when it holds a foreign letter
    (dropping the letter could turn it into another chip's id)."""
    return token if any(map(_foreign, token)) else _normalise_chip(token)


def _unique_riders(riders: list[list[str]]) -> list[list[str]]:
    """The ids of each rider, as compared, without repeats across riders.

    A rider without chips (nothing between two semicolons) is an empty
    group that keeps the riders after it on their own stage.
    """
    seen: set[str] = set()
    groups: list[list[str]] = []
    for tokens in riders:
        group = []
        for token in tokens:
            key = _chip_key(token)
            if key and key not in seen:
                seen.add(key)
                group.append(key)
        groups.append(group)
    return groups


def _join_riders(groups: list[list[str]], ids: str = ",", riders: str = ";") -> str:
    """Field 11 by default; the form shows it with spaces after the separators."""
    return riders.join(ids.join(g) for g in groups)


def format_chips(text: str) -> str:
    """Field 11 as written: ids of a rider joined by commas, riders by semicolons.

    A space inside an id is dropped like any punctuation, whatever the grouping a
    label printed; only a comma or a semicolon starts the next id. A foreign id stays
    as typed: dropping its letter would write another chip's id without a word, for
    any caller that skipped the form's check. A rider without chips is nothing
    between two semicolons; no chips at all is the empty field.
    """
    groups = _unique_riders(_raw_riders(text))
    # Riders without chips at the end need no place: a team counts its riders by
    # its members, and readers bind nothing to them.
    while groups and not groups[-1]:
        groups.pop()
    return _join_riders(groups)


def cleaned_chip_text(text: str) -> str | None:
    """The ids as they will be saved, when cleaning dropped something on the way.

    Upper-casing is safe and returns None. A dropped space or dash may hide two ids
    pasted without a comma or one id cut in two, and a dropped repeat may leave a
    relay rider without chips; only the registrar can tell, so the form shows the
    result and asks for Save again.
    """
    riders = _raw_riders(text)
    tokens = [t for rider in riders for t in rider]
    groups = _unique_riders(riders)
    cleaned = any(_normalise_chip(t) != t.upper() for t in tokens)
    repeated = sum(map(len, groups)) < len(tokens)
    if not (cleaned or repeated):
        return None
    return _join_riders(groups, ", ", "; ")


def foreign_chip_tokens(text: str) -> list[str]:
    """Typed ids holding a letter or digit outside ASCII."""
    return [t for rider in _raw_riders(text) for t in rider if any(map(_foreign, t))]


def describe_foreign_chip(token: str) -> str:
    """The token and the names of its foreign letters, for the message."""
    names = (unicodedata.name(c, f"U+{ord(c):04X}") for c in token if _foreign(c))
    return f"{token}  ({', '.join(dict.fromkeys(names))})"


def chip_bibs(line: str) -> list[tuple[str, str | None]]:
    """(chip, bib) for every chip a start protocol line binds, as the chronometers do.

    A line with N > 1 stages and a numeric bib numbers its riders bib, bib + 1, ...,
    the way FinishProtocolGenerator and the site do, so the k-th rider's chips bind
    to bib + k; a rider past the last stage binds nothing, and its chips come with
    None so the desk can be told. Any other line binds every chip to its bib; a line
    without a bib binds nothing. No repeats are dropped across riders: a reader
    binds a chip listed for two riders to two bibs. A foreign id stays as typed.
    """
    fields = line.split("#")
    bib = fields[0].strip()
    if not bib or bib == NOT_PAID or not has_chips_field(line):
        return []
    stages = _relay_stages(fields)
    pairs: list[tuple[str, str | None]] = []
    for k, tokens in enumerate(_raw_riders(fields[CHIPS_FIELD])):
        rider_bib: str | None = bib
        if stages:
            rider_bib = None if k >= stages else str(int(bib) + k) if k else bib
        pairs.extend((c, rider_bib) for c in dict.fromkeys(map(_chip_key, tokens)) if c)
    return pairs


def _relay_stages(fields: list[str]) -> int:
    """N for a relay of N > 1 stages with a numeric bib (riders bib + k), else 0."""
    stage = fields[4].strip() if len(fields) > 4 else ""
    bib = fields[0].strip()
    return int(stage) if stage.isdecimal() and int(stage) > 1 and bib.isdecimal() else 0


def chip_ids(line: str) -> frozenset[str]:
    """The chip ids a line carries, compared the way every other check compares them."""
    if not has_chips_field(line):
        return frozenset()
    riders = _raw_riders(line.split("#")[CHIPS_FIELD])
    return frozenset(filter(None, (_chip_key(t) for rider in riders for t in rider)))


def chip_rows(items: list[str]) -> tuple[int, int]:
    """In one pass over the protocol: the first line whose chips need a fix, and the
    first whose chip a line above binds to another bib; -1 where there is none.

    A fix is needed for a character outside ASCII -- a line copied verbatim from a
    file made elsewhere never met the form's check -- or a relay rider with chips
    past the last stage (a reserve without chips there is fine). The same chip twice
    for one bib is not ambiguous, and a line without a bib binds nothing.
    """
    problem = twice = -1
    owner: dict[str, str] = {}
    for row, line in enumerate(items):
        if not has_chips_field(line):
            continue
        pairs = chip_bibs(line)
        if problem < 0 and (
            not get_field(line, CHIPS_FIELD).isascii()
            or any(bib is None for _, bib in pairs)
        ):
            problem = row
        if twice < 0 and any(
            bib is not None and owner.setdefault(chip, bib) != bib
            for chip, bib in pairs
        ):
            twice = row
    return problem, twice


def chips_added(before: str, after: str) -> str:
    """The ids in ``after`` that ``before`` did not have, as typed.

    What a registrar typed or scanned into a field the form had filled with
    ``before``: an id of the filled text stays out even when the text around it was
    edited, so a line's own chips never pass for a scan.
    """
    had = {_chip_key(t) for rider in _raw_riders(before) for t in rider}
    added = (t for rider in _raw_riders(after) for t in rider if _chip_key(t))
    return ", ".join(dict.fromkeys(t for t in added if _chip_key(t) not in had))


def place_typed_chips(text: str, typed: str, team_size: int) -> str:
    """The team's chip text with the ids typed since it was filled moved onto the
    member added last (rider ``team_size`` - 1; the first on a form with no team).

    Typed text lands after whatever the field ends with, which for a team saved
    without chips is the first rider; the desk scans each member after adding them,
    so the last member is where such ids belong.
    """
    keys = {_chip_key(t) for rider in _raw_riders(typed) for t in rider}
    riders = [[t for t in r if _chip_key(t) not in keys] for r in _raw_riders(text)]
    riders += [[] for _ in range(team_size - len(riders))]
    riders = riders or [[]]
    riders[max(team_size - 1, 0)] += [t for rider in _raw_riders(typed) for t in rider]
    return _join_riders(riders, ", ", "; ")


def rider_had_chips(text: str, rider: int) -> bool:
    """Whether the given rider (from 0) of a chip text has any id."""
    riders = _raw_riders(text)
    return rider < len(riders) and any(map(_chip_key, riders[rider]))


def merge_chip_text(team_chips: str, member_chips: str, team_size: int = 0) -> str:
    """The team's chips with the added member's ids at the member's place, for the form.

    The member's place comes after ``team_size`` riders (the members the team already
    has), not after the riders its chip field lists: a team saved without chips has
    an empty field, and counting from it would put the member on another rider's
    stage. Chips already in that place were scanned ahead for this member -- on a
    form with no team yet, whatever was typed there -- and the member's own join
    them; riders scanned ahead for later members stay after it. Nothing is cleaned,
    repeats included: the ids stay as typed, so the save still stops on a foreign
    letter and shows what cleaning would drop.
    """
    riders = _raw_riders(team_chips)
    riders += [[] for _ in range(team_size - len(riders))]
    member = _raw_riders(member_chips) or [[]]
    if len(riders) > team_size:
        riders[team_size] = riders[team_size] + member[0]
        riders[team_size + 1 : team_size + 1] = member[1:]
    else:
        riders += member
    return _join_riders(riders, ", ", "; ")


# ---------------------------------------------------------------------------
# number management
# ---------------------------------------------------------------------------


def _parse_number_range(numbers_item: str) -> tuple[int, int]:
    """Parse 'min-max[#first#delay]' -> (min, max)."""
    interval = numbers_item.split("#")[0] if "#" in numbers_item else numbers_item
    m = re.match(r"(\d+)-(\d+)", interval.strip())
    if not m:
        return 0, -1
    return int(m.group(1)), int(m.group(2))


def get_next_number(  # noqa: C901
    group_index: int,
    open_items: list[str],
    save_as_items: list[str],
    numbers_items: list[str],
    use_all_numbers: bool,
) -> str | None:
    """
    Find the next free number for the group at group_index.
    Returns the number string or None if no free number exists.
    Port of C++ buttonGetNumber_Click logic.
    """
    if group_index < 0 or group_index >= len(numbers_items):
        return None
    first_n, last_n = _parse_number_range(numbers_items[group_index])
    if first_n > last_n:
        return None

    all_numbers: set[int] = set(range(first_n, last_n + 1))

    def _extract_number(item: str) -> int | None:
        raw = item.split("#")[0] if "#" in item else item
        try:
            return int(raw.strip())
        except ValueError:
            return None

    def _taken(item: str) -> range:
        # A line of N stages is a relay team: its riders wear number .. number + N - 1.
        n = _extract_number(item)
        if n is None:
            return range(0)
        count = _relay_stages(item.split("#")) or 1
        # Only the group's own bibs: a date read as a stage count walks a billion.
        return range(max(n, first_n), min(n + count, last_n + 1))

    for item in save_as_items:
        all_numbers.difference_update(_taken(item))

    if not use_all_numbers:
        for item in open_items:
            all_numbers.difference_update(_taken(item))

    if not all_numbers:
        return None
    return str(min(all_numbers))


def auto_shift_time(
    number_str: str, first_number_str: str, single_time_str: str
) -> str | None:
    """
    Calculate start delay for a competitor.
    Returns formatted time string or None if inputs are invalid.
    Port of C++ buttonAutoUpdateDelayFromStart_Click logic.
    """
    try:
        number = int(number_str.strip())
        first_number = int(first_number_str.strip())
        single_time = int(single_time_str.strip())
    except ValueError, AttributeError:
        return None
    if single_time < 0:
        return None
    delay_sec = (number - first_number) * single_time
    return get_time_from_seconds(max(0.0, float(delay_sec)))


# ---------------------------------------------------------------------------
# duplicate detection
# ---------------------------------------------------------------------------


def check_duplicate_fields(
    items: list[str],
    field_idx: int,
    split_by_space: bool,
    start_from: int = 0,
) -> tuple[bool, int]:
    """
    Check for duplicate values in field_idx across items[start_from:].
    Returns (duplicates_found, first_duplicate_index_in_saveas or -1).
    Port of C++ chechDoubleNumbersInSaveAsList logic.
    """
    values: list[str] = []
    for item in items[start_from:]:
        if get_n_fields(item) >= field_idx + 1:
            val = get_field(item, field_idx).lower()
            if split_by_space:
                # A site comment that began with a line break starts with a space.
                val = (val.split() or [""])[0]
            # NOT_PAID is no bib yet: two riders who carry it share none.
            values.append("" if val == NOT_PAID.lower() else val)
        else:
            values.append("")

    # quick check; an empty field -- no mail, no name -- repeats nothing
    filled = [value for value in values if value]
    if len(set(filled)) == len(filled):
        return False, -1

    for i in range(len(values)):
        for j in range(i + 1, len(values)):
            if values[i] and values[i] == values[j]:
                stage_i = get_field(items[start_from + i], 4)
                stage_j = get_field(items[start_from + j], 4)
                if stage_i == stage_j:
                    return True, start_from + i
    return True, -1


# ---------------------------------------------------------------------------
# backup file I/O
# ---------------------------------------------------------------------------

_SECTION_OPEN = "List of opened competitors"
_SECTION_SAVE = "List of competitors to save"
_SECTION_GROUPS = "List of groups"
_SECTION_NUMBERS = "List of numbers"
_SECTION_REGEXP_FROM = "RegExp From"
_SECTION_REGEXP_TO = "RegExp To"
_SECTION_FTP = "FTP Configuration"
_SECTION_HTTP = "HTTP Configuration"
_TAG_START_FILE = "StartProtocolFile"
_TAG_USE_ALL = "UseAllNumbers"
_TAG_AUTO_SHIFT = "AutoShift"
_TAG_FIRST_NUMBER = "FirstNumber"
_TAG_DELAY = "DelayPerNumber"
_TAG_DEVICE_ID = "DeviceId"
_TAG_CLIENT_REVISION = "ClientRevision"
_TAG_AUTO_SEND = "AutoSend"


def _read_section(
    lines: list[str], start: int, terminators: set[str]
) -> tuple[list[str], int]:
    """Read lines until a terminator is hit. Returns (section_lines, new_idx)."""
    result: list[str] = []
    i = start
    while i < len(lines) and lines[i] not in terminators:
        result.append(lines[i])
        i += 1
    return result, i


def load_backup(path: str) -> dict:  # noqa: C901
    """
    Load a StartProtocolMaker backup file.
    Returns a dict with keys: open_items, save_items, groups, numbers,
    regexp_from, regexp_to, ftp_address, start_protocol_file,
    use_all_numbers, auto_shift, auto_send.
    Port of C++ loadBackup logic.
    """
    result: dict = {
        "open_items": [],
        "save_items": [],
        "groups": [],
        "numbers": [],
        "regexp_from": "",
        "regexp_to": "",
        "ftp_address": "",
        "http_site_url": "",
        "http_token": "",
        "device_id": "",
        "client_revision": 0,
        "start_protocol_file": "",
        "use_all_numbers": False,
        "auto_shift": False,
        "auto_send": False,
        "first_number": "",
        "delay": "",
    }

    p = app_path(path)
    if not p.exists():
        return result

    # A byte order mark before the first line: Notepad before Windows 10 1903 writes
    # one, a later Notepad on "UTF-8 with BOM", PowerShell 5.1 on -Encoding UTF8.
    # FF FE or FE FF is UTF-16's: Notepad's "Unicode", "UTF-16 LE" and "UTF-16 BE",
    # `>` in Windows PowerShell 5.1.
    utf16 = p.read_bytes()[:2] in (b"\xff\xfe", b"\xfe\xff")
    for enc in ("utf-16",) if utf16 else ("utf-8-sig", "cp1251", "latin-1"):
        try:
            text = p.read_text(encoding=enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        return result

    lines = text.splitlines()
    if not lines or lines[0] != _SECTION_OPEN:
        return result

    i = 1
    open_items, i = _read_section(lines, i, {_SECTION_SAVE})
    if i >= len(lines):
        return result
    result["open_items"] = open_items
    i += 1  # skip _SECTION_SAVE

    save_items, i = _read_section(lines, i, {_SECTION_GROUPS})
    if i >= len(lines):
        return result
    result["save_items"] = save_items
    i += 1  # skip _SECTION_GROUPS

    all_after_groups = {_SECTION_NUMBERS, _SECTION_FTP, _SECTION_REGEXP_FROM}
    groups, i = _read_section(lines, i, all_after_groups)
    result["groups"] = groups

    if i < len(lines) and lines[i] == _SECTION_NUMBERS:
        i += 1
        numbers, i = _read_section(lines, i, {_SECTION_REGEXP_FROM, _SECTION_FTP})
        # pad numbers to match groups length
        while len(numbers) < len(groups):
            numbers.append("")
        result["numbers"] = numbers
    else:
        result["numbers"] = [""] * len(groups)

    if i < len(lines) and lines[i] == _SECTION_REGEXP_FROM:
        i += 1
        rf_lines, i = _read_section(lines, i, {_SECTION_REGEXP_TO, _SECTION_FTP})
        result["regexp_from"] = "\n".join(rf_lines)

    if i < len(lines) and lines[i] == _SECTION_REGEXP_TO:
        i += 1
        rt_lines, i = _read_section(lines, i, {_SECTION_FTP})
        result["regexp_to"] = "\n".join(rt_lines)

    if i < len(lines) and lines[i] == _SECTION_FTP:
        i += 1
        if i < len(lines):
            result["ftp_address"] = lines[i]
            i += 1

    if i < len(lines) and lines[i] == _SECTION_HTTP:
        i += 1
        if i < len(lines):
            result["http_site_url"] = lines[i]
            i += 1
        if i < len(lines):
            result["http_token"] = lines[i]
            i += 1

    if i < len(lines) and lines[i] == _TAG_START_FILE:
        i += 1
        if i < len(lines):
            result["start_protocol_file"] = lines[i]
            i += 1

    if i < len(lines) and lines[i] == _TAG_USE_ALL:
        result["use_all_numbers"] = True
        i += 1

    if i < len(lines) and lines[i] == _TAG_AUTO_SHIFT:
        result["auto_shift"] = True
        i += 1

    if i < len(lines) and lines[i] == _TAG_FIRST_NUMBER:
        i += 1
        if i < len(lines):
            result["first_number"] = lines[i]
            i += 1

    if i < len(lines) and lines[i] == _TAG_DELAY:
        i += 1
        if i < len(lines):
            result["delay"] = lines[i]
            i += 1

    if i < len(lines) and lines[i] == _TAG_DEVICE_ID:
        i += 1
        if i < len(lines):
            result["device_id"] = lines[i]
            i += 1

    if i < len(lines) and lines[i] == _TAG_CLIENT_REVISION:
        i += 1
        if i < len(lines):
            try:
                result["client_revision"] = int(lines[i])
            except ValueError:
                result["client_revision"] = 0
            i += 1

    if i < len(lines) and lines[i] == _TAG_AUTO_SEND:
        result["auto_send"] = True
        i += 1

    return result


def _append_tag_value(lines: list[str], tag: str, value: str | int) -> None:
    """Append tag + value pair only when value is truthy."""
    if value:
        lines.append(tag)
        lines.append(str(value))


def save_backup(
    path: str,
    open_items: list[str],
    save_items: list[str],
    groups: list[str],
    numbers: list[str],
    regexp_from: str,
    regexp_to: str,
    ftp_address: str,
    start_protocol_file: str,
    use_all_numbers: bool,
    auto_shift: bool,
    http_site_url: str = "",
    http_token: str = "",
    device_id: str = "",
    client_revision: int = 0,
    first_number: str = "",
    delay: str = "",
    auto_send: bool = False,
) -> None:
    """Write a backup file. Port of C++ saveBackupFile logic."""
    p = app_path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    lines.append(_SECTION_OPEN)
    lines.extend(open_items)
    lines.append(_SECTION_SAVE)
    lines.extend(save_items)
    lines.append(_SECTION_GROUPS)
    lines.extend(groups)
    lines.append(_SECTION_NUMBERS)
    lines.extend(numbers)
    lines.append(_SECTION_REGEXP_FROM)
    if regexp_from:
        lines.extend(regexp_from.splitlines())
    lines.append(_SECTION_REGEXP_TO)
    if regexp_to:
        lines.extend(regexp_to.splitlines())
    lines.append(_SECTION_FTP)
    lines.append(ftp_address)
    if http_site_url or http_token:
        lines.append(_SECTION_HTTP)
        lines.append(http_site_url)
        lines.append(http_token)
    _append_tag_value(lines, _TAG_START_FILE, start_protocol_file)
    if use_all_numbers:
        lines.append(_TAG_USE_ALL)
    if auto_shift:
        lines.append(_TAG_AUTO_SHIFT)
    _append_tag_value(lines, _TAG_FIRST_NUMBER, first_number)
    _append_tag_value(lines, _TAG_DELAY, delay)
    _append_tag_value(lines, _TAG_DEVICE_ID, device_id)
    _append_tag_value(lines, _TAG_CLIENT_REVISION, client_revision)
    # Tags are read back in this exact order, so a new one must stay last to keep
    # backups written by older versions readable.
    if auto_send:
        lines.append(_TAG_AUTO_SEND)
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")


#: What stands in the bib column for somebody who signed up but has not paid.
#: The pre-registration list carries no bibs -- they are handed out at the start
#: -- so the column is free until the referee registers the rider on the day,
#: which is exactly the moment this has to be visible. The real bib overwrites
#: it at that point.
NOT_PAID = "NOT_PAID"


def participant_to_open_line(
    participant: dict, categories: list[dict], require_payment: bool = False
) -> str:
    """Convert an API participant dict to a start-protocol open-list line.

    ``require_payment`` comes from the competition, not the participant, and both
    are needed: ``is_paid`` on its own is not the question. On an event that
    charges nothing the flag is set at sign-up, so it normally reads true -- but
    not always, and a rider on a free event must never be marked a debtor on the
    strength of one stray false.
    """
    cat_id = participant.get("category_id")
    cat_name = participant.get("category_name", "")
    laps = ""
    if cat_id is not None:
        for cat in categories:
            if cat.get("id") == cat_id:
                laps_val = cat.get("laps")
                if laps_val is not None:
                    laps = str(laps_val)
                if not cat_name:
                    cat_name = cat.get("name", "")
                break
    # Always include the # separator so field positions are consistent with
    # parse_competitor_line expectations (group=f(2), laps=f(3), stage=f(4)).
    group_with_laps = f"{_protocol_text(cat_name)}#{laps}"
    p_names = participant.get("participant_names", "")
    if p_names:
        name = p_names
        year_of_birth = participant.get("participant_birth_years", "") or str(
            participant.get("birth_year", "")
        )
        city = participant.get("participant_cities", "") or participant.get("city", "")
    else:
        last = participant.get("last_name", "")
        first = participant.get("first_name", "")
        name = f"{last} {first}".strip()
        year_of_birth = str(participant.get("birth_year", ""))
        city = participant.get("city", "")
    unpaid = require_payment and not participant.get("is_paid", True)
    return build_competitor_line(
        number=NOT_PAID if unpaid else "",
        name=name,
        group_with_laps=group_with_laps,
        stage="1",
        year_of_birth=year_of_birth,
        team=participant.get("team", ""),
        city=city,
        # The legacy protocol has no escaping: '#' separates fields, and any
        # splitlines() separator breaks protocol or backup records.
        comment=participant.get("additional_info", ""),
        time_shift="0 00:00:00.000",
        refs=registration_ref(participant),
    )


def participant_merge_key(line: str) -> tuple[str, str, str]:
    """(last name, first name, year), lower case: how unreferenced lines match."""
    parts = line.split("#")
    name = parts[1] if len(parts) > 1 else ""
    name_split = name.split(" ", 1)
    last_name = name_split[0].lower()
    first_name = name_split[1].lower() if len(name_split) > 1 else ""
    year = parts[5] if len(parts) > 5 else ""
    return (last_name, first_name, year)


def refreshed_line(line: str, site_line: str) -> str:
    """An open-list line with its registration as the site has it now -- the name, the
    category, its laps, the payment --; the number, stage, delay and chips stay."""
    mine, site = parse_competitor_line(line), parse_competitor_line(site_line)
    numbered = mine["number"] not in ("", NOT_PAID)
    return build_competitor_line(
        number=mine["number"] if numbered else site["number"],
        name=site["name"],
        group_with_laps=site["group_and_laps"],
        stage=mine["stage"],
        year_of_birth=site["year_of_birth"],
        team=site["team"],
        city=site["city"],
        comment=site["comment"],
        time_shift=mine["time_shift"],
        refs=mine["refs"],
        chips=mine["chips"],
    )


def _rows_by_refs(lines: list[str]) -> dict[tuple[str, ...], list[int]]:
    rows: dict[tuple[str, ...], list[int]] = {}
    for i, line in enumerate(lines):
        refs = split_refs(parse_competitor_line(line)["refs"])
        rows.setdefault(tuple(refs), []).append(i)
    return rows


def merge_open_lines(
    existing: list[str], incoming: list[str]
) -> tuple[list[str], int, int]:
    """Merge the site's lines into the open list: (new list, added, ambiguous).

    A line with a reference matches only a line with the same reference -- two
    registrations of one person (two distances) are two lines even with equal names --
    and takes what the site says of it now (``refreshed_line``), in its place.
    The name/year key is a fallback for an old line that has no reference yet, and only
    when exactly one such line fits and exactly one site line has that key; that line
    then takes the reference. Anything less
    certain is added, and counted as ambiguous, never merged silently.
    """
    result = list(existing)
    rows_of = _rows_by_refs(result)
    known_refs = {ref for refs in rows_of for ref in refs}
    # How many referenced site lines share each name/year key: an old line is linked
    # only when the match is one-to-one from both sides, whatever order the site sends.
    incoming_keys: dict[tuple[str, str, str], int] = {}
    for line in incoming:
        if "#" in line and split_refs(parse_competitor_line(line)["refs"]):
            key = participant_merge_key(line)
            incoming_keys[key] = incoming_keys.get(key, 0) + 1
    added = ambiguous = 0
    for line in incoming:
        if "#" not in line:
            continue
        refs = split_refs(parse_competitor_line(line)["refs"])
        if refs and set(refs) & known_refs:
            for i in rows_of.get(tuple(refs), []):
                result[i] = refreshed_line(result[i], line)
            continue
        key = participant_merge_key(line)
        same_key = [
            i
            for i, old in enumerate(result)
            if "#" in old and participant_merge_key(old) == key
        ]
        if not refs:
            if not same_key:
                result.append(line)
                added += 1
            continue
        unlinked = [
            i
            for i in same_key
            if not split_refs(parse_competitor_line(result[i])["refs"])
        ]
        if len(unlinked) == 1 and incoming_keys[key] == 1:
            linked = set_refs(result[unlinked[0]], join_refs(refs))
            result[unlinked[0]] = refreshed_line(linked, line)
        else:
            result.append(line)
            added += 1
            ambiguous += len(unlinked) > 0
        known_refs.update(refs)
    return result, added, ambiguous


def duplicate_ref_row(items: list[str]) -> int:
    """Of two protocol lines with one registration, the one to delete, or -1: the one
    still without a bib -- a copy taken from the open list once more --, else the older,
    the line a rider opened and saved anew was, as with a repeated bib."""
    first: dict[str, int] = {}
    for row, line in enumerate(items):
        refs = split_refs(parse_competitor_line(line)["refs"])
        if above := [first[ref] for ref in refs if ref in first]:
            pair = (min(above), row)
            return min(pair, key=lambda r: get_field(items[r], 0) not in ("", NOT_PAID))
        first.update(dict.fromkeys(refs, row))
    return -1


def registration_ref(participant: dict) -> str:
    """``r<id>`` for a participant the site sent with its registration id, else ""."""
    pid = participant.get("id")
    return f"r{pid}" if isinstance(pid, int) and not isinstance(pid, bool) else ""


DEFAULT_NUMBER_RANGE = "1-200"


def category_number_range(category: dict, default: str = DEFAULT_NUMBER_RANGE) -> str:
    """Return a category's bib range as ``bib_from-bib_to``, or ``default`` if unset.

    The ``get number`` button picks the next free bib from this range, so a group synced
    from the site must carry the site's bib range instead of a made-up default.
    """
    bib_from = category.get("bib_from")
    bib_to = category.get("bib_to")
    if bib_from is None or bib_to is None:
        return default
    return f"{bib_from}-{bib_to}"


def merge_number_range(site_range: str, local_range: str) -> str:
    """Combine the site's bib range with the group's local start-shift override.

    The interval belongs to the site: an organizer can widen or move a category's bibs
    between downloads, and "Get number" has to follow. The optional ``#first#delay``
    suffix is the referee's own AutoShift setting for that group and has to survive a
    re-download. An empty ``site_range`` means the category carries no range at all, so
    the local value is kept untouched rather than replaced by a made-up default.
    """
    if not site_range:
        return local_range
    interval = site_range.split("#")[0]
    suffix = local_range.split("#")[1:]
    if not suffix:
        return interval
    if interval.strip() != local_range.split("#")[0].strip():
        # Only a moved interval can strand the first bib. While it stands still, a
        # first outside it is a deliberate offset (bib 101 starting one step after
        # the previous group's 100) and must survive every download.
        suffix[0] = _rebased_first_number(interval, suffix[0])
    return "#".join([interval, *suffix])


def _rebased_first_number(interval: str, first: str) -> str:
    """Keep an AutoShift ``first`` bib meaningful after the interval has moved.

    ``auto_shift_time`` computes ``(number - first) * delay``, so a ``first`` left over
    from a renumbered category shifts the whole group by the distance between the old
    and the new bibs -- 1 kept against a new 101-150 range starts rider 101 an hour and
    forty minutes late at a 60s step. A ``first`` still inside the interval is a
    deliberate offset and is kept; otherwise it falls back to the first bib. Called
    only for an interval that actually changed. Blank and non-numeric values are left
    alone: they disable the override, and turning one into a live setting would change
    more than the interval.
    """
    low, high = _parse_number_range(interval)
    if low > high:
        return first
    try:
        value = int(first.strip())
    except ValueError:
        return first
    return first if low <= value <= high else str(low)


def categories_to_group_rows(
    categories: list[dict], default_range: str = DEFAULT_NUMBER_RANGE
) -> list[tuple[str, str]]:
    """Convert API categories to ``(group_text, number_range)`` rows.

    ``group_text`` is ``name#laps`` when the category has a lap count, else just
    ``name`` (mirroring how the UI stores manually added groups); ``number_range`` is
    the category's ``bib_from-bib_to``. Nameless categories are skipped and duplicate
    group texts collapsed, keeping first-seen order.
    """
    rows: list[tuple[str, str]] = []
    seen: set[str] = set()
    for cat in categories:
        name = _protocol_text(cat.get("name") or "").strip()
        if not name:
            continue
        laps_val = cat.get("laps")
        group = f"{name}#{laps_val}" if laps_val is not None else name
        if group not in seen:
            seen.add(group)
            rows.append((group, category_number_range(cat, default_range)))
    return rows


def other_laps(site_groups: list[str], protocol: list[str]) -> list[str]:
    """The groups of the start protocol that the site gives another lap count: a race
    shortened on its day left those registered before at the old one, unsaid."""
    laps: dict[str, list[str]] = {}
    for group in site_groups:
        name, _, count = group.partition("#")
        laps.setdefault(name, []).append(count)
    riders: Counter[tuple[str, str]] = Counter()
    for line in protocol:
        group, count = get_field(line, 2), get_field(line, 3)
        if count not in laps.get(group, [count]):
            riders[group, count] += 1
    return [
        f"{group}: {n} rider(s) of the start protocol with {count or 'no'} lap(s), "
        f"{' or '.join(c or 'no' for c in laps[group])} on the site"
        for (group, count), n in riders.items()
    ]


def write_start_protocol(path: str, save_items: list[str]) -> None:
    """Write save_items to a start protocol file (one line per competitor)."""
    content = "\n".join(save_items)
    app_path(path).write_text(content + "\n" if content else "", encoding="utf-8")
