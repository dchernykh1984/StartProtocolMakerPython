"""Qt-level tests for the load-from-site handlers in MainWindow.

The pure conversion helper (categories_to_group_rows) is tested in test_models;
here we verify the handlers wire it to the widgets correctly -- in
particular that Replace still syncs groups when the site has no participants yet.
main_window is excluded from coverage, so these guard against silent handler drift.
"""

from __future__ import annotations

import io
import json
import os
import threading
import time
import urllib.error
import urllib.request
from email.message import Message

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from app import main_window as mw
from app import paths
from app import search as app_search
from app.models import (
    build_competitor_line,
    parse_competitor_line,
    write_start_protocol,
)

_app = QApplication.instance() or QApplication([])

# Captured before the fixture stubs it out, for the tests that check what is saved.
_REAL_WRITE_BACKUP = mw.MainWindow._write_backup
_REAL_START = mw._Worker.start


def _empty_backup() -> dict:
    return {
        "open_items": [],
        "save_items": [],
        "groups": [],
        "numbers": [],
        "regexp_from": "",
        "regexp_to": "",
        "ftp_address": "",
        "http_site_url": "https://s",
        "http_token": "tok",
        "device_id": "dev",
        "client_revision": 0,
        "start_protocol_file": "",
        "use_all_numbers": False,
        "auto_shift": False,
        "first_number": "",
        "delay": "",
    }


@pytest.fixture
def win(monkeypatch):
    # Never touch disk: stub the backup/protocol writers and the backup loader.
    monkeypatch.setattr(mw, "load_backup", lambda path: _empty_backup())
    monkeypatch.setattr(
        mw.MainWindow, "_write_backup", lambda self, folder, filename: None
    )
    monkeypatch.setattr(mw, "write_start_protocol", lambda *a, **k: None)
    # A send has its answer when it returns; the tests of the thread put it back.
    monkeypatch.setattr(mw._Worker, "start", mw._Worker.run)
    w = mw.MainWindow()
    monkeypatch.setattr(mw.QMessageBox, "information", lambda *a, **k: None)
    monkeypatch.setattr(mw.QMessageBox, "warning", lambda *a, **k: None)
    yield w
    w.deleteLater()


_UNWRITABLE = [
    # Read-only, or held open by Excel on Windows.
    (
        PermissionError(13, "Permission denied", "start.txt"),
        'Cannot save "start.txt": Permission denied.\n',
    ),
    # Its folder is gone: a USB stick pulled out.
    (
        FileNotFoundError(2, "No such file or directory", "start.txt"),
        'Cannot save: directory for "start.txt" does not exist.\n',
    ),
    # An error without an errno is said by its text.
    (OSError("the disk is full"), 'Cannot save "start.txt": the disk is full.\n'),
]


@pytest.mark.parametrize(("error", "said"), _UNWRITABLE)
def test_a_start_protocol_file_that_cannot_be_written_is_said(
    win, monkeypatch, error, said
):
    # The list is kept, the referee told, and the automatic upload of that list is
    # still queued.
    def refuse(path, items):
        raise error

    warned: list[str] = []
    queued: list[bool] = []
    monkeypatch.setattr(mw, "write_start_protocol", refuse)
    monkeypatch.setattr(
        mw.QMessageBox, "warning", lambda parent, t, text: warned.append(text)
    )
    monkeypatch.setattr(win, "_schedule_auto_send", lambda: queued.append(True))
    win._start_protocol_file = "start.txt"
    win._save_all_data()
    win._on_save_start()
    assert len(warned) == 2
    assert all(said in text for text in warned)
    assert queued == [True]


@pytest.mark.parametrize(("error", "said"), _UNWRITABLE)
def test_upload_sends_nothing_when_the_start_protocol_cannot_be_written(
    win, monkeypatch, error, said
):
    # The file on disk is the old one: the finish computer must not pull it as new.
    def refuse(path, items):
        raise error

    warned: list[str] = []
    connected: list[tuple] = []
    monkeypatch.setattr(mw, "write_start_protocol", refuse)
    monkeypatch.setattr(
        mw.QMessageBox, "warning", lambda parent, t, text: warned.append(text)
    )
    monkeypatch.setattr(mw.ftplib, "FTP", lambda *args: connected.append(args))
    win._start_protocol_file = "start.txt"
    win._edit_ftp_address.setText("ftp://h/d/#l#p")
    win._on_upload()
    assert connected == []
    assert len(warned) == 1
    assert said in warned[0]


def _full_disk(**kwargs):
    raise OSError(28, "No space left on device")


def test_a_backup_that_cannot_be_written_is_said_and_the_save_goes_on(win, monkeypatch):
    # A full disk: the start protocol may still go elsewhere, and the upload is owed.
    warned: list[str] = []
    written: list[str] = []
    queued: list[bool] = []
    monkeypatch.setattr(mw.MainWindow, "_write_backup", _REAL_WRITE_BACKUP)
    monkeypatch.setattr(mw, "save_backup", _full_disk)
    monkeypatch.setattr(
        mw, "write_start_protocol", lambda path, items: written.append(path)
    )
    monkeypatch.setattr(
        mw.QMessageBox, "warning", lambda parent, t, text: warned.append(text)
    )
    monkeypatch.setattr(win, "_schedule_auto_send", lambda: queued.append(True))
    win._start_protocol_file = "start.txt"
    win._save_all_data()
    assert len(warned) == 1  # both backups in one warning
    assert warned[0].count("Cannot write the backup") == 2
    assert "No space left on device" in warned[0]
    assert written == ["start.txt"]
    assert queued == [True]


@pytest.mark.parametrize(
    ("handler", "title", "schedules"),
    [("_on_backup", "Backup", False), ("_on_save_config", "Save config", True)],
)
def test_backup_and_save_config_say_a_backup_that_cannot_be_written(
    win, monkeypatch, handler, title, schedules
):
    warned: list[tuple[str, str]] = []
    queued: list[bool] = []
    monkeypatch.setattr(mw.MainWindow, "_write_backup", _REAL_WRITE_BACKUP)
    monkeypatch.setattr(mw, "save_backup", _full_disk)
    monkeypatch.setattr(
        mw.QMessageBox, "warning", lambda parent, t, text: warned.append((t, text))
    )
    monkeypatch.setattr(win, "_schedule_auto_send", lambda: queued.append(True))
    getattr(win, handler)()
    assert len(warned) == 1
    assert warned[0][0] == title
    assert warned[0][1].startswith('Cannot write the backup "')
    assert queued == ([True] if schedules else [])


def _group_rows(win) -> list[tuple[str, str]]:
    rows = []
    for i in range(win._list_groups.count()):
        item = win._list_groups.item(i)
        rows.append((item.text(), item.data(Qt.ItemDataRole.UserRole)))
    return rows


# -- Replace syncs groups even with no participants (review point 1) -------


@pytest.mark.parametrize(
    "load_method", ["_on_replace_from_site", "_on_merge_from_site"]
)
@pytest.mark.parametrize("edit_before_save", [False, True])
@pytest.mark.parametrize(
    ("info", "expected"),
    [
        ("Road bike with aerobars", "Road bike with aerobars"),
        ("Road#bike\r\nwith aerobars", "Road bike with aerobars"),
        ("\u0428\u043e\u0441\u0441\u0435", "\u0428\u043e\u0441\u0441\u0435"),
    ],
)
def test_site_additional_info_survives_protocol_save_and_upload(
    win, monkeypatch, tmp_path, load_method, edit_before_save, info, expected
):
    payload = {
        "participants": [
            {
                "first_name": "Test",
                "last_name": "Rider",
                "birth_year": 1990,
                "category_id": 1,
                "category_name": "Elite",
                "additional_info": info,
            }
        ],
        "categories": [{"id": 1, "name": "Elite", "laps": 1}],
    }
    monkeypatch.setattr(win, "_fetch_site_payload", lambda: payload)
    getattr(win, load_method)()
    win._list_open.setCurrentRow(0)
    if edit_before_save:
        win._on_edit_open()
        assert win._edit_comment.text() == expected
        win._edit_number.setText("120")
        win._on_save_to_file()
    else:
        win._on_open_to_protocol()
    path = tmp_path / "start.txt"
    monkeypatch.setattr(mw, "write_start_protocol", write_start_protocol)
    win._start_protocol_file = str(path)
    win._on_save_start()
    saved_line = path.read_text(encoding="utf-8").strip()
    assert len(saved_line.splitlines()) == 1
    assert mw.parse_competitor_line(saved_line)["comment"] == expected
    uploads = []
    monkeypatch.setattr(
        mw, "upload_start_list", lambda *args: uploads.append(args[3]) or len(args[3])
    )
    assert win._upload_to_site()[0] is True
    assert uploads == [[saved_line]]


def test_replace_syncs_groups_when_no_participants(win, monkeypatch):
    win._list_open.addItem("99#Keep Me#G#3#1#1990#T#C#c#0 00:00:00.000#")
    payload = {
        "participants": [],
        "categories": [
            {"id": 1, "name": "Elite", "laps": 5, "bib_from": 1, "bib_to": 50}
        ],
    }
    monkeypatch.setattr(win, "_fetch_site_payload", lambda: payload)
    win._on_replace_from_site()
    # participant list is left untouched when the site returns no participants...
    assert win._list_open.count() == 1
    assert win._list_open.item(0).text().startswith("99#Keep Me")
    # ...but the group is synced.
    assert [t for t, _ in _group_rows(win)] == ["Elite#5"]


def test_replace_clears_groups_on_empty_categories_with_participants(win, monkeypatch):
    # A successful response with no categories must clear groups from a prior start.
    win._add_group_row("Old#3", "1-9")
    payload = {
        "participants": [
            {
                "category_id": None,
                "category_name": "",
                "last_name": "New",
                "first_name": "Rider",
                "birth_year": 1991,
                "team": "",
                "city": "",
            }
        ],
        "categories": [],
    }
    monkeypatch.setattr(win, "_fetch_site_payload", lambda: payload)
    win._on_replace_from_site()
    assert "New Rider" in win._list_open.item(0).text()
    assert _group_rows(win) == []  # stale groups cleared


def test_replace_clears_groups_on_empty_categories_without_participants(
    win, monkeypatch
):
    win._list_open.addItem("99#Keep Me#G#3#1#1990#T#C#c#0 00:00:00.000#")
    win._add_group_row("Old#3", "1-9")
    payload = {"participants": [], "categories": []}
    monkeypatch.setattr(win, "_fetch_site_payload", lambda: payload)
    win._on_replace_from_site()
    # participant list untouched (no participants returned), but stale groups cleared.
    assert win._list_open.count() == 1
    assert _group_rows(win) == []


def test_replace_replaces_participants_when_present(win, monkeypatch):
    win._list_open.addItem("99#Old One#G#3#1#1990#T#C#c#0 00:00:00.000#")
    payload = {
        "participants": [
            {
                "category_id": 1,
                "category_name": "Elite",
                "last_name": "New",
                "first_name": "Rider",
                "birth_year": 1991,
                "team": "",
                "city": "",
            }
        ],
        "categories": [
            {"id": 1, "name": "Elite", "laps": 5, "bib_from": 1, "bib_to": 50}
        ],
    }
    monkeypatch.setattr(win, "_fetch_site_payload", lambda: payload)
    win._on_replace_from_site()
    assert win._list_open.count() == 1
    assert "New Rider" in win._list_open.item(0).text()
    assert [t for t, _ in _group_rows(win)] == ["Elite#5"]


# -- Groups carry the site's bib range into the numbers list (review point 2)


def test_replace_uses_site_bib_range_for_new_groups(win, monkeypatch):
    payload = {
        "participants": [],
        "categories": [
            {"id": 1, "name": "Elite", "laps": 5, "bib_from": 100, "bib_to": 199}
        ],
    }
    monkeypatch.setattr(win, "_fetch_site_payload", lambda: payload)
    win._on_replace_from_site()
    assert _group_rows(win) == [("Elite#5", "100-199")]


def _elite_payload(bib_from=100, bib_to=199) -> dict:
    cat = {"id": 1, "name": "Elite", "laps": 5}
    if bib_from is not None:
        cat["bib_from"] = bib_from
    if bib_to is not None:
        cat["bib_to"] = bib_to
    return {"participants": [], "categories": [cat]}


def test_replace_updates_the_range_of_a_group_already_present(win, monkeypatch):
    # The organizer moved the category's bibs on the site; a re-download has to
    # follow, or "Get number" keeps handing out bibs from the old range.
    win._add_group_row("Elite#5", "1-50")
    monkeypatch.setattr(win, "_fetch_site_payload", lambda: _elite_payload())
    win._on_replace_from_site()
    assert _group_rows(win) == [("Elite#5", "100-199")]


def test_replace_keeps_the_autoshift_override_of_a_kept_group(win, monkeypatch):
    # Only the interval comes from the site; "#first#delay" is the referee's own.
    win._add_group_row("Elite#5", "1-50#10#60")
    monkeypatch.setattr(win, "_fetch_site_payload", lambda: _elite_payload(1, 200))
    win._on_replace_from_site()
    assert _group_rows(win) == [("Elite#5", "1-200#10#60")]


def test_replace_rebases_a_first_bib_left_outside_the_new_range(win, monkeypatch):
    # The category was renumbered; keeping first=10 against 100-199 would start the
    # whole group 90 delay steps late.
    win._add_group_row("Elite#5", "1-50#10#60")
    monkeypatch.setattr(win, "_fetch_site_payload", lambda: _elite_payload())
    win._on_replace_from_site()
    assert _group_rows(win) == [("Elite#5", "100-199#100#60")]


def test_replace_keeps_the_local_range_when_the_site_has_none(win, monkeypatch):
    # A category without bib_from/bib_to says nothing about the range, so a
    # hand-tuned local one must not be replaced by the default.
    win._add_group_row("Elite#5", "7-7")
    monkeypatch.setattr(
        win, "_fetch_site_payload", lambda: _elite_payload(bib_from=None, bib_to=None)
    )
    win._on_replace_from_site()
    assert _group_rows(win) == [("Elite#5", "7-7")]


def test_replace_falls_back_to_the_default_for_a_new_group_without_a_range(
    win, monkeypatch
):
    monkeypatch.setattr(
        win, "_fetch_site_payload", lambda: _elite_payload(bib_from=None, bib_to=None)
    )
    win._on_replace_from_site()
    assert _group_rows(win) == [("Elite#5", mw.DEFAULT_NUMBER_RANGE)]


def test_merge_uses_site_bib_range_for_new_groups(win, monkeypatch):
    win._add_group_row("Old#1", "1-9")
    payload = {
        "participants": [],
        "categories": [
            {"id": 2, "name": "Elite", "laps": 5, "bib_from": 100, "bib_to": 199}
        ],
    }
    monkeypatch.setattr(win, "_fetch_site_payload", lambda: payload)
    win._on_merge_from_site()
    assert _group_rows(win) == [("Old#1", "1-9"), ("Elite#5", "100-199")]


def test_merge_updates_the_range_of_a_group_already_present(win, monkeypatch):
    win._add_group_row("Elite#5", "1-50")
    monkeypatch.setattr(win, "_fetch_site_payload", lambda: _elite_payload())
    win._on_merge_from_site()
    assert _group_rows(win) == [("Elite#5", "100-199")]


def test_merge_keeps_the_autoshift_override_of_an_existing_group(win, monkeypatch):
    win._add_group_row("Elite#5", "1-50#10#60")
    monkeypatch.setattr(win, "_fetch_site_payload", lambda: _elite_payload(1, 200))
    win._on_merge_from_site()
    assert _group_rows(win) == [("Elite#5", "1-200#10#60")]


def test_replace_keeps_a_deliberate_offset_when_the_range_did_not_move(
    win, monkeypatch
):
    win._add_group_row("Elite#5", "101-150#100#60")
    monkeypatch.setattr(win, "_fetch_site_payload", lambda: _elite_payload(101, 150))
    win._on_replace_from_site()
    assert _group_rows(win) == [("Elite#5", "101-150#100#60")]


def test_merge_rebases_a_first_bib_left_outside_the_new_range(win, monkeypatch):
    win._add_group_row("Elite#5", "1-50#10#60")
    monkeypatch.setattr(win, "_fetch_site_payload", lambda: _elite_payload())
    win._on_merge_from_site()
    assert _group_rows(win) == [("Elite#5", "100-199#100#60")]


def test_merge_keeps_the_local_range_when_the_site_has_none(win, monkeypatch):
    win._add_group_row("Elite#5", "7-7")
    monkeypatch.setattr(
        win, "_fetch_site_payload", lambda: _elite_payload(bib_from=None, bib_to=None)
    )
    win._on_merge_from_site()
    assert _group_rows(win) == [("Elite#5", "7-7")]


WOMEN = ("Women#5", "51-99#51#60")


@pytest.mark.parametrize(
    ("rows", "merged"),
    [
        ([("Elite#3", "1-50#1#30"), WOMEN], "1-60#1#30"),  # other laps
        ([("Elite#1", "1-50"), ("Elite#3", "1-50#1#30")], "1-60#1#30"),  # and again
        ([("Masters#5", "1-60#1#30"), WOMEN], "1-60#1#30"),  # another name
        ([("Masters#5", "1-50#1#30"), WOMEN], "1-60"),  # another group
    ],
)
def test_a_group_the_site_changed_keeps_its_own_start_delays(
    win, monkeypatch, rows, merged
):
    # Its riders move to the site's new row with a merge, and a row without the
    # group's first number and delay started them all at zero.
    for row in rows:
        win._add_group_row(*row)
    monkeypatch.setattr(win, "_fetch_site_payload", lambda: _elite_payload(1, 60))
    win._on_merge_from_site()
    assert _group_rows(win) == [*rows, ("Elite#5", merged)]


def test_a_renamed_group_without_bibs_on_the_site_is_known_by_its_riders(
    win, monkeypatch
):
    # Their bibs, typed at the desk, came out of the first group's: 1 and 2.
    for row in (("Masters#5", "1-50"), WOMEN):
        win._add_group_row(*row)
    rider = "#Runner One#Women#5#1#1990####0 00:00:00.000#r7##"
    win._list_open.addItem(rider)
    payload = _elite_payload(None, None)
    payload["participants"] = [
        {"id": 7, "last_name": "Runner", "first_name": "One", "category_id": 1}
    ]
    monkeypatch.setattr(win, "_fetch_site_payload", lambda: payload)
    win._on_merge_from_site()
    assert win._open_items() == [rider.replace("Women", "Elite")]
    assert _group_rows(win)[2:] == [("Elite#5", WOMEN[1])]


def test_a_second_group_of_a_name_starts_by_no_other_groups_delays(win, monkeypatch):
    win._add_group_row("Elite#5", "1-50#1#30")
    payload = _elite_payload(1, 50)
    second = {"id": 2, "name": "Elite", "laps": 3, "bib_from": 51, "bib_to": 99}
    payload["categories"].append(second)
    monkeypatch.setattr(win, "_fetch_site_payload", lambda: payload)
    win._on_merge_from_site()
    assert _group_rows(win) == [("Elite#5", "1-50#1#30"), ("Elite#3", "51-99")]


def test_merge_counts_only_groups_it_added(win, monkeypatch):
    # Refreshing a range is not adding a group; the message must not claim it is.
    win._add_group_row("Elite#5", "1-50")
    messages: list[str] = []
    monkeypatch.setattr(
        mw.QMessageBox, "information", lambda *a, **k: messages.append(a[2])
    )
    monkeypatch.setattr(win, "_fetch_site_payload", lambda: _elite_payload())
    win._on_merge_from_site()
    assert "0 new group(s)" in messages[0]


@pytest.mark.parametrize("load", ["_on_merge_from_site", "_on_replace_from_site"])
def test_a_load_says_what_it_changed_and_which_groups_race_other_laps(
    win, monkeypatch, load
):
    win._list_open.addItem("NOT_PAID#Old Name#Elite#1#1#1990#T#C##0 00:00:00.000#r7##")
    win._list_save_as.addItem("7#Runner One#Elite#1#1#1990#T#C##0 00:00:00.000#")
    messages: list[str] = []
    monkeypatch.setattr(
        mw.QMessageBox, "information", lambda *a, **k: messages.append(a[2])
    )
    rider = {"id": 7, "last_name": "New", "first_name": "Name", "birth_year": 1990}
    payload = {**_elite_payload(), "participants": [{**rider, "category_id": 1}]}
    monkeypatch.setattr(win, "_fetch_site_payload", lambda: payload)
    getattr(win, load)()
    assert [line.split("#")[:4] for line in win._open_items()] == [
        ["", "New Name", "Elite", "5"]
    ]
    updated = "updated 1 participant(s) of the open list." in messages[0]
    assert updated == (load[4:9] == "merge")
    assert (
        "Elite: 1 rider(s) of the start protocol with 1 lap(s), 5 on the site"
        in messages[0]
    )
    assert win._save_as_items()[0].startswith("7#Runner One#Elite#1#")


def test_merge_counts_what_it_changed_and_what_to_check_by_hand(win, monkeypatch):
    same = "#Runner Two#Elite#5#1#1990####0 00:00:00.000#r8##"
    unlinked = "#Runner One#Elite#5#1#1990####0 00:00:00.000###"
    for line in (same.replace("Two", "Old").replace("r8", "r7"), same, *[unlinked] * 2):
        win._list_open.addItem(line)
    messages: list[str] = []
    monkeypatch.setattr(
        mw.QMessageBox, "information", lambda *a, **k: messages.append(a[2])
    )
    names = {7: "Three", 8: "Two", 9: "One"}
    rider = {"last_name": "Runner", "birth_year": 1990, "category_id": 1}
    riders = [{**rider, "id": i, "first_name": name} for i, name in names.items()]
    payload = {**_elite_payload(), "participants": riders}
    monkeypatch.setattr(win, "_fetch_site_payload", lambda: payload)
    win._on_merge_from_site()
    assert messages[0].startswith(
        "Added 1 new participant(s) and 1 new group(s), updated 1 participant(s) of "
        "the open list. 1 of the new ones match more than one unlinked line by name;"
    )


def test_merge_refreshes_every_row_of_a_duplicated_group(win, monkeypatch):
    # Nothing stops a group text being added twice, and "Get number" resolves it with
    # findItems(...)[0] -- so refreshing only one row leaves the used one stale.
    win._add_group_row("Elite#5", "1-50")
    win._add_group_row("Elite#5", "1-50")
    monkeypatch.setattr(win, "_fetch_site_payload", lambda: _elite_payload())
    win._on_merge_from_site()
    assert _group_rows(win) == [("Elite#5", "100-199"), ("Elite#5", "100-199")]


def test_replace_keeps_the_first_duplicate_override(win, monkeypatch):
    # Same resolution order on the replace path: the row lookups would have used.
    win._add_group_row("Elite#5", "1-50#10#60")
    win._add_group_row("Elite#5", "1-50#20#90")
    monkeypatch.setattr(win, "_fetch_site_payload", lambda: _elite_payload(1, 200))
    win._on_replace_from_site()
    assert _group_rows(win) == [("Elite#5", "1-200#10#60")]


def test_merge_leaves_a_group_the_site_no_longer_has(win, monkeypatch):
    win._add_group_row("Old#1", "1-9#2#30")
    monkeypatch.setattr(win, "_fetch_site_payload", lambda: _elite_payload())
    win._on_merge_from_site()
    assert _group_rows(win) == [("Old#1", "1-9#2#30"), ("Elite#5", "100-199")]


# -- AutoShift keeps the form values a group range does not override ---------


def _type(edit, text: str) -> None:
    """Fill a field the way the referee does, so textEdited fires."""
    edit.clear()
    QTest.keyClicks(edit, text)


def _pick_group(win, text: str) -> None:
    """Pick a group the way the referee does, so `activated` fires."""
    index = win._combo_group.findText(text)
    win._combo_group.setCurrentIndex(index)
    win._combo_group.activated.emit(index)


def _prepare_auto_shift(win, numbers_range: str, first: str = "", delay: str = ""):
    """Arm the window with one group and AutoShift on, as a referee would."""
    win._add_group_row("Elite#5", numbers_range)
    win._combo_group.setCurrentIndex(win._combo_group.findText("Elite#5"))
    _type(win._edit_first_number, first)
    _type(win._edit_delay, delay)
    win._chk_auto_shift.setChecked(True)


def test_auto_shift_keeps_form_values_without_group_override(win):
    _prepare_auto_shift(win, "1-50", first="1", delay="30")
    win._edit_number.setText("3")
    win._on_auto_shift()
    assert win._edit_first_number.text() == "1"
    assert win._edit_delay.text() == "30"
    assert win._edit_time_shift.text() == "0 00:01:00.000"


def test_auto_shift_uses_group_override(win):
    _prepare_auto_shift(win, "1-50#10#60", first="1", delay="30")
    win._edit_number.setText("12")
    win._on_auto_shift()
    assert win._edit_first_number.text() == "10"
    assert win._edit_delay.text() == "60"
    assert win._edit_time_shift.text() == "0 00:02:00.000"


def test_auto_shift_partial_override_keeps_delay(win):
    # "range#first" sets the first number only; the delay stays as typed.
    _prepare_auto_shift(win, "1-50#10", first="1", delay="30")
    win._edit_number.setText("12")
    win._on_auto_shift()
    assert win._edit_first_number.text() == "10"
    assert win._edit_delay.text() == "30"


def test_auto_shift_ignores_blank_override_fields(win):
    _prepare_auto_shift(win, "1-50##", first="1", delay="30")
    win._on_auto_shift()
    assert win._edit_first_number.text() == "1"
    assert win._edit_delay.text() == "30"


def test_group_override_does_not_leak_into_the_next_group(win):
    # Elite carries its own first/delay; Masters does not and must fall back to the
    # values the referee typed, not to Elite's.
    _prepare_auto_shift(win, "1-50#10#60", first="1", delay="30")
    win._add_group_row("Masters#3", "51-99")
    win._edit_number.setText("12")
    win._on_auto_shift()
    assert (win._edit_first_number.text(), win._edit_delay.text()) == ("10", "60")
    win._combo_group.setCurrentIndex(win._combo_group.findText("Masters#3"))
    win._edit_number.setText("52")
    win._on_auto_shift()
    assert (win._edit_first_number.text(), win._edit_delay.text()) == ("1", "30")
    assert win._edit_time_shift.text() == "0 00:25:30.000"  # (52 - 1) * 30 s


def test_a_group_override_is_not_saved_as_the_referees_own_values(win, monkeypatch):
    # Otherwise the override comes back as the baseline after a restart and leaks
    # into every group that has none.
    saved: dict = {}
    monkeypatch.setattr(mw, "save_backup", lambda **kwargs: saved.update(kwargs))
    _prepare_auto_shift(win, "1-50#10#60", first="1", delay="30")
    win._add_group_row("Masters#3", "51-99")
    win._on_auto_shift()
    assert (win._edit_first_number.text(), win._edit_delay.text()) == ("10", "60")

    _REAL_WRITE_BACKUP(win, "data", "spm_backup.txt")
    assert (saved["first_number"], saved["delay"]) == ("1", "30")

    # Restart: the saved values come back, and Masters still gets them.
    restored = _empty_backup()
    restored["first_number"] = saved["first_number"]
    restored["delay"] = saved["delay"]
    win._fill_from_backup(restored)
    win._combo_group.setCurrentIndex(win._combo_group.findText("Masters#3"))
    win._edit_number.setText("52")
    win._on_auto_shift()
    assert (win._edit_first_number.text(), win._edit_delay.text()) == ("1", "30")
    assert win._edit_time_shift.text() == "0 00:25:30.000"


def test_typing_after_an_override_wins_over_it(win):
    _prepare_auto_shift(win, "1-50#10#60", first="1", delay="30")
    win._on_auto_shift()
    _type(win._edit_delay, "15")
    win._add_group_row("Masters#3", "51-99")
    win._combo_group.setCurrentIndex(win._combo_group.findText("Masters#3"))
    win._on_auto_shift()
    assert win._edit_delay.text() == "15"


# -- Editing a competitor with AutoShift on ---------------------------------


def test_edit_keeps_the_number_the_line_already_has(win):
    _prepare_auto_shift(win, "1-50", first="1", delay="30")
    win._list_save_as.addItem("7#Runner One#Elite#5#1#1990#T#C##0 00:00:00.000#")
    win._list_save_as.setCurrentRow(0)
    win._on_edit_save_as()
    assert win._edit_number.text() == "7"
    assert win._edit_time_shift.text() == "0 00:03:00.000"  # (7 - 1) * 30 s


def test_edit_assigns_a_number_when_the_line_has_none(win):
    _prepare_auto_shift(win, "1-50", first="1", delay="30")
    win._list_open.addItem("#Runner One#Elite#5#1#1990#T#C##0 00:00:00.000#")
    win._list_open.setCurrentRow(0)
    win._on_edit_open()
    assert win._edit_number.text() == "1"


def test_edit_restores_the_line_shift_when_auto_shift_cannot_compute(win):
    # Nothing to compute from (no delay), so the form must show the edited line's
    # own shift rather than the previously edited competitor's.
    _prepare_auto_shift(win, "1-50")
    win._list_save_as.addItem("7#First#Elite#5#1#1990#T#C##0 00:05:00.000#")
    win._list_save_as.addItem("8#Second#Elite#5#1#1990#T#C##0 00:00:00.000#")
    win._list_save_as.setCurrentRow(0)
    win._on_edit_save_as()
    assert win._edit_time_shift.text() == "0 00:05:00.000"
    win._list_save_as.setCurrentRow(1)
    win._on_edit_save_as()
    assert win._edit_time_shift.text() == "0 00:00:00.000"


# -- Auto upload of the start list to the site ------------------------------


class _Recorder:
    """Stand-in for upload_start_list that records calls (and can fail on demand)."""

    def __init__(self, error: str = "") -> None:
        self.calls: list[tuple] = []
        self.at_once = 0  # the most under way at a time, at `slow_site`
        self.error = error

    def __call__(self, site_url, token, device_id, items, client_revision):
        self.calls.append((site_url, token, device_id, list(items), client_revision))
        if self.error:
            raise ValueError(self.error)
        return len(items)


@pytest.fixture
def uploads(monkeypatch):
    recorder = _Recorder()
    monkeypatch.setattr(mw, "upload_start_list", recorder)
    return recorder


def _arm_auto_send(win):
    """Turn auto mode on with one competitor queued, and clear the initial schedule."""
    win._list_save_as.addItem("1#Runner One#Elite#5#1#1990#T#C##0 00:00:00.000#")
    win._chk_auto_send.setChecked(True)
    win._auto_send_timer.stop()
    win._auto_send_pending = False


def test_auto_send_off_does_not_upload(win, uploads):
    win._list_save_as.addItem("1#Runner One#Elite#5#1#1990#T#C##0 00:00:00.000#")
    win._save_all_data()
    assert win._auto_send_timer.isActive() is False
    win._on_auto_send_timeout()
    assert uploads.calls == []


def test_auto_send_uploads_after_an_edit(win, uploads):
    _arm_auto_send(win)
    win._save_all_data()
    assert win._auto_send_timer.isActive() is True  # debounced, not sent yet
    assert uploads.calls == []
    win._on_auto_send_timeout()
    assert len(uploads.calls) == 1
    site_url, token, device_id, items, revision = uploads.calls[0]
    assert (site_url, token, device_id) == ("https://s", "tok", "dev")
    assert items == win._save_as_items()
    assert revision == 1
    assert "Sent 1 competitor(s)" in win._lbl_auto_send_status.text()


def test_auto_send_debounces_a_burst_of_edits(win, uploads):
    _arm_auto_send(win)
    for _ in range(3):
        win._save_all_data()
    win._on_auto_send_timeout()
    assert len(uploads.calls) == 1


def test_auto_send_does_not_reschedule_itself(win, uploads):
    # The upload persists the bumped revision, which must not queue another upload.
    _arm_auto_send(win)
    win._save_all_data()
    win._on_auto_send_timeout()
    assert win._auto_send_pending is False
    assert win._auto_send_timer.isActive() is False
    win._on_auto_send_timeout()
    assert len(uploads.calls) == 1


def test_auto_send_leaves_the_protocol_selection_alone(win, uploads):
    # The duplicate check jumps to the offending row; an upload two seconds after the
    # last edit must not move the selection under the referee's hands.
    line = "1#Runner One#Elite#5#1#1990#T#C##0 00:00:00.000#"
    win._list_save_as.addItem(line)
    win._list_save_as.addItem(line)
    win._list_save_as.addItem("2#Runner Two#Elite#5#1#1991#T#C##0 00:00:00.000#")
    win._chk_auto_send.setChecked(True)
    win._save_all_data()
    win._list_save_as.setCurrentRow(2)
    win._on_auto_send_timeout()
    assert len(uploads.calls) == 1
    assert win._list_save_as.currentRow() == 2


def test_auto_send_retries_after_a_failure(win, uploads):
    _arm_auto_send(win)
    uploads.error = "Connection error: timed out"
    win._save_all_data()
    win._on_auto_send_timeout()
    assert len(uploads.calls) == 1
    assert win._auto_send_pending is True  # still owed to the site
    assert "will retry" in win._lbl_auto_send_status.text()
    uploads.error = ""
    win._save_all_data()
    win._on_auto_send_timeout()
    assert len(uploads.calls) == 2
    assert win._auto_send_pending is False


def test_auto_send_retries_on_its_own_after_a_failure(win, uploads):
    # Waiting for the next edit would leave the site stale once registration goes
    # quiet, which is exactly when the start list has to be right.
    _arm_auto_send(win)
    uploads.error = "Connection error: timed out"
    win._save_all_data()
    win._on_auto_send_timeout()
    assert win._auto_send_timer.isActive() is True
    uploads.error = ""
    win._on_auto_send_timeout()  # the retry, with no edit in between
    assert len(uploads.calls) == 2
    assert win._auto_send_pending is False
    assert win._auto_send_timer.isActive() is False


def test_a_failed_manual_send_is_retried_by_auto_mode(win, uploads):
    _arm_auto_send(win)
    uploads.error = "Connection error: timed out"
    win._on_send_to_site()
    assert win._auto_send_timer.isActive() is True
    uploads.error = ""
    win._on_auto_send_timeout()
    assert len(uploads.calls) == 2


def test_a_failed_manual_send_is_not_retried_with_auto_off(win, uploads):
    win._list_save_as.addItem("1#Runner One#Elite#5#1#1990#T#C##0 00:00:00.000#")
    uploads.error = "Connection error: timed out"
    win._on_send_to_site()
    assert win._auto_send_timer.isActive() is False


def test_auto_send_reports_failures_without_a_dialog(win, uploads, monkeypatch):
    def _fail(*a, **k):
        raise AssertionError("auto mode must not open a dialog")

    monkeypatch.setattr(mw.QMessageBox, "warning", _fail)
    monkeypatch.setattr(mw.QMessageBox, "information", _fail)
    _arm_auto_send(win)
    uploads.error = "HTTP 409: Conflict"
    win._save_all_data()
    win._on_auto_send_timeout()
    assert "HTTP 409: Conflict" in win._lbl_auto_send_status.text()


@pytest.fixture
def slow_site(uploads, monkeypatch):
    """The site takes a request and answers once told to; the sends in their thread."""
    answer = threading.Event()
    counting, under_way = threading.Lock(), []

    def slow(*args):
        with counting:
            under_way.append(args)
            uploads.at_once = max(uploads.at_once, len(under_way))
        answer.wait(5)
        with counting:
            under_way.remove(args)
        return uploads(*args)

    monkeypatch.setattr(mw, "upload_start_list", slow)
    monkeypatch.setattr(mw._Worker, "start", _REAL_START)
    yield answer
    answer.set()


def _until(done) -> None:
    deadline = time.monotonic() + 5
    while not done() and time.monotonic() < deadline:
        _app.processEvents()
        time.sleep(0.01)
    assert done()


def test_auto_send_leaves_the_window_to_the_desk(win, uploads, slow_site):
    # A link that takes the request and carries nothing stood the window still for ten
    # seconds of every 25. An edit made while a send is under way goes after it.
    _arm_auto_send(win)
    win._save_all_data()
    asked = time.monotonic()
    win._on_auto_send_timeout()
    assert time.monotonic() - asked < 1
    win._list_save_as.addItem("2#Runner Two#Elite#5#1#1991#T#C##0 00:00:00.000#")
    win._save_all_data()
    win._on_auto_send_timeout()  # one is under way: this one waits for it
    assert win._auto_send_timer.isActive() is True
    slow_site.set()
    _until(lambda: win._sending is None)
    assert [call[4] for call in uploads.calls] == [1]
    assert win._auto_send_pending is True
    win._on_auto_send_timeout()
    _until(lambda: win._sending is None)
    assert [(len(call[3]), call[4]) for call in uploads.calls] == [(1, 1), (2, 2)]
    assert win._auto_send_pending is False
    assert win._auto_send_timer.isActive() is False


def _under_way(win, answer) -> None:
    """An automatic send started, answered in a moment, while something else waits."""
    _arm_auto_send(win)
    win._save_all_data()
    win._on_auto_send_timeout()
    assert win._sending is not None
    threading.Timer(0.2, answer.set).start()


def test_the_button_waits_for_the_automatic_send_under_way(win, uploads, slow_site):
    # Two at once could reach the site in the wrong order and be refused.
    _under_way(win, slow_site)
    win._on_send_to_site()
    _app.processEvents()  # the first one's answer, taken already, is not taken again
    assert [call[4] for call in uploads.calls] == [1, 2]
    assert uploads.at_once == 1
    assert win._sending is None
    assert win._auto_send_pending is False
    assert win._auto_send_timer.isActive() is False


def test_closing_waits_for_the_automatic_send_under_way(
    win, uploads, slow_site, monkeypatch
):
    # A thread destroyed while it runs aborts the program; what it carried has arrived.
    monkeypatch.setattr(
        mw.QMessageBox, "question", lambda *a: mw.QMessageBox.StandardButton.Yes
    )
    _under_way(win, slow_site)
    win.close()
    assert win._sending is None
    assert len(uploads.calls) == 1


def test_loading_a_backup_waits_for_the_automatic_send_under_way(
    win, uploads, slow_site
):
    # Its failure is the replaced list's: nothing is owed for the loaded one.
    uploads.error = "Connection error: timed out"
    _under_way(win, slow_site)
    win._load_backup("/other-backup.txt")
    _app.processEvents()
    assert win._sending is None
    assert win._auto_send_pending is False
    assert win._auto_send_timer.isActive() is False
    assert win._lbl_auto_send_status.text() == ""


def test_auto_send_needs_url_and_token(win, uploads):
    _arm_auto_send(win)
    win._edit_http_token.setText("")
    win._save_all_data()
    assert win._auto_send_timer.isActive() is False
    assert win._lbl_auto_send_status.text() == "auto: set Site URL and Token"
    win._on_auto_send_timeout()
    assert uploads.calls == []


def test_auto_send_keeps_edits_made_before_the_site_is_configured(win, uploads):
    _arm_auto_send(win)
    win._edit_http_token.setText("")
    win._save_all_data()
    assert win._auto_send_pending is True  # owed, just not sendable yet
    assert win._auto_send_timer.isActive() is False
    win._edit_http_token.setText("tok")
    win._on_save_config()
    assert win._auto_send_timer.isActive() is True
    win._on_auto_send_timeout()
    assert len(uploads.calls) == 1


def test_turning_auto_send_on_uploads_the_current_list(win, uploads):
    win._list_save_as.addItem("1#Runner One#Elite#5#1#1990#T#C##0 00:00:00.000#")
    win._chk_auto_send.setChecked(True)
    assert win._auto_send_timer.isActive() is True
    win._on_auto_send_timeout()
    assert len(uploads.calls) == 1


def test_turning_auto_send_off_drops_the_queued_upload(win, uploads):
    _arm_auto_send(win)
    win._save_all_data()
    win._chk_auto_send.setChecked(False)
    assert win._auto_send_timer.isActive() is False
    assert win._lbl_auto_send_status.text() == ""
    win._on_auto_send_timeout()
    assert uploads.calls == []


def test_loading_a_backup_does_not_upload(win, uploads, monkeypatch):
    # Restoring a saved list is not an edit: the site already has it.
    data = _empty_backup()
    data["auto_send"] = True
    data["save_items"] = ["1#Runner One#Elite#5#1#1990#T#C##0 00:00:00.000#"]
    monkeypatch.setattr(mw, "load_backup", lambda path: data)
    win._load_backup("/backup.txt")
    assert win._chk_auto_send.isChecked() is True  # the setting is restored...
    assert win._auto_send_timer.isActive() is False  # ...without an upload
    assert win._auto_send_pending is False
    win._on_auto_send_timeout()
    assert uploads.calls == []


def test_loading_a_backup_drops_a_queued_upload(win, uploads, monkeypatch):
    # An upload queued from the previous list must not be sent under the loaded one.
    _arm_auto_send(win)
    win._save_all_data()
    assert win._auto_send_timer.isActive() is True
    data = _empty_backup()
    data["auto_send"] = True
    data["save_items"] = ["9#Other Race#Elite#5#1#1990#T#C##0 00:00:00.000#"]
    monkeypatch.setattr(mw, "load_backup", lambda path: data)
    win._load_backup("/other-backup.txt")
    assert win._auto_send_timer.isActive() is False
    assert win._auto_send_pending is False
    win._on_auto_send_timeout()
    assert uploads.calls == []


def test_loading_a_backup_clears_a_stale_status(win, uploads, monkeypatch):
    _arm_auto_send(win)
    win._save_all_data()
    win._on_auto_send_timeout()
    assert "Sent" in win._lbl_auto_send_status.text()
    data = _empty_backup()
    data["auto_send"] = True  # unchanged, so the checkbox emits no signal
    monkeypatch.setattr(mw, "load_backup", lambda path: data)
    win._load_backup("/other-backup.txt")
    assert win._lbl_auto_send_status.text() == ""


def test_adding_a_competitor_to_the_protocol_triggers_auto_send(win, uploads):
    win._list_open.addItem("1#Runner One#Elite#5#1#1990#T#C##0 00:00:00.000#")
    win._list_open.setCurrentRow(0)
    win._chk_auto_send.setChecked(True)
    win._auto_send_timer.stop()
    win._auto_send_pending = False
    win._on_open_to_protocol()
    assert win._auto_send_timer.isActive() is True
    win._on_auto_send_timeout()
    assert uploads.calls[0][3] == win._save_as_items()


def test_manual_send_still_uploads_and_reports(win, uploads):
    win._list_save_as.addItem("1#Runner One#Elite#5#1#1990#T#C##0 00:00:00.000#")
    win._on_send_to_site()
    assert len(uploads.calls) == 1
    assert uploads.calls[0][4] == 1


def test_manual_send_clears_a_queued_auto_send(win, uploads):
    _arm_auto_send(win)
    win._save_all_data()
    win._on_send_to_site()
    assert win._auto_send_timer.isActive() is False
    assert win._auto_send_pending is False
    win._on_auto_send_timeout()
    assert len(uploads.calls) == 1


def test_closing_flushes_a_queued_auto_send(win, uploads, monkeypatch):
    _arm_auto_send(win)
    win._save_all_data()
    monkeypatch.setattr(
        mw.QMessageBox,
        "question",
        lambda *a, **k: mw.QMessageBox.StandardButton.Yes,
    )

    class _Event:
        def accept(self) -> None:
            self.accepted = True

        def ignore(self) -> None:
            self.accepted = False

    win.closeEvent(_Event())
    assert len(uploads.calls) == 1


def test_an_upload_whose_backup_cannot_be_written_sends_nothing_and_retries(
    win, uploads, monkeypatch
):
    # Never sent unsaved: the backup, not the site, is the record of the list.
    _arm_auto_send(win)
    monkeypatch.setattr(mw.MainWindow, "_write_backup", _REAL_WRITE_BACKUP)
    monkeypatch.setattr(mw, "save_backup", _full_disk)
    win._auto_send_pending = True
    win._on_auto_send_timeout()
    assert uploads.calls == []
    status = win._lbl_auto_send_status.text()
    assert "No space left on device" in status
    assert status.endswith("(will retry)")
    assert win._auto_send_timer.isActive()


def _answer(data: dict) -> io.BytesIO:
    return io.BytesIO(json.dumps(data).encode("utf-8"))


def _no_answer(request, timeout):
    raise TimeoutError("timed out")


class _Site:
    """The site's start lists in memory, with its compare-and-set on the revision
    (cycling-site api/endpoints/start_list.py): a newer revision replaces the device's
    list, an older one or another list at the same revision is a 409 naming the
    stored revision -- or a bare 409 with `names_revision` off. `rival` is another
    desk sending under the same device id, moving the revision on before each send."""

    def __init__(
        self,
        stored: int,
        names_revision: bool = True,
        rival: int = 0,
        log: list[tuple[str, int]] | None = None,
    ) -> None:
        self.lists = {"dev": (stored, ["9#Somebody Else#Elite#5#1#1990#T#C##"])}
        self.names_revision = names_revision
        self.rival = rival
        self.log: list[tuple[str, int]] = [] if log is None else log
        self.reads = 0

    def __call__(self, request, timeout):
        if isinstance(request, str):  # GET /api/v1/start-list/
            assert request == "https://s/api/v1/start-list/?competition_token=tok"
            self.reads += 1
            devices = [
                {"device_id": device, "items": items, "client_revision": revision}
                for device, (revision, items) in self.lists.items()
            ]
            return _answer({"devices": devices})
        sent = json.loads(request.data)
        device, revision, items = (
            sent["device_id"],
            sent["client_revision"],
            sent["items"],
        )
        self.log.append(("posted", revision))
        if self.rival:
            moved, rivals = self.lists[device]
            self.lists[device] = (moved + self.rival, rivals)
        stored, stored_items = self.lists.get(device, (0, []))
        if revision < stored:
            detail = f"A newer start list (revision {stored}) is already stored"
        elif revision == stored and items != stored_items:
            detail = f"A different start list is already stored at revision {stored}"
        else:
            self.lists[device] = (revision, items)
            return _answer(
                {"device_id": device, "count": len(items), "client_revision": revision}
            )
        body = json.dumps({"detail": detail}) if self.names_revision else ""
        raise urllib.error.HTTPError(
            request.full_url, 409, "Conflict", Message(), io.BytesIO(body.encode())
        )


@pytest.mark.parametrize("names_revision", [True, False])
def test_a_desk_behind_the_sites_revision_takes_it_and_sends_at_once(
    win, monkeypatch, names_revision
):
    # Load backup put the counter back at 12 while the site holds this desk's list at
    # 112: one refusal, then the counter is past the site's, saved, and the list sent
    # at once -- not refused every 15 seconds for the next 25 minutes.
    events: list[tuple[str, int]] = []
    site = _Site(stored=111, names_revision=names_revision, log=events)
    monkeypatch.setattr(urllib.request, "urlopen", site)
    _arm_auto_send(win)  # it has sent today, and its lists were taken as its own
    win._client_revision = 111
    win._save_all_data()
    win._on_auto_send_timeout()
    assert events == [("posted", 112)]
    monkeypatch.setattr(mw.MainWindow, "_write_backup", _REAL_WRITE_BACKUP)
    monkeypatch.setattr(
        mw, "save_backup", lambda **kw: events.append(("saved", kw["client_revision"]))
    )
    line = "1#Runner One#Elite#5#1#1990#T#C##0 00:00:00.000#"
    restored = _empty_backup() | {
        "client_revision": 12,
        "auto_send": True,
        "save_items": [line],
    }
    monkeypatch.setattr(mw, "load_backup", lambda path: restored)
    monkeypatch.setattr(
        mw.QFileDialog, "getOpenFileName", lambda *a, **k: ("/restored.txt", "")
    )
    win._on_load_backup()
    win._save_all_data()  # the referee's next edit
    events.clear()
    win._on_auto_send_timeout()
    assert events == [("saved", 13), ("posted", 13), ("saved", 113), ("posted", 113)]
    assert site.lists["dev"] == (113, [line])
    assert site.reads == (0 if names_revision else 1)  # the GET only when not named
    assert win._lbl_auto_send_status.text().startswith("auto: Sent 1 competitor(s) at")
    assert win._auto_send_pending is False
    assert win._auto_send_timer.isActive() is False


def test_a_list_still_refused_says_the_sites_reason_and_is_retried(win, monkeypatch):
    # Another desk under the same device id keeps moving the revision on: one send at
    # once after the refusal, no more, and the referee reads why the site refused it.
    site = _Site(stored=112, rival=1000)
    monkeypatch.setattr(urllib.request, "urlopen", site)
    _arm_auto_send(win)
    win._auto_send_pending = True
    win._on_auto_send_timeout()
    assert site.log == [("posted", 1), ("posted", 1113)]
    assert win._lbl_auto_send_status.text() == (
        "auto: HTTP 409: A newer start list (revision 2112) is already stored"
        " (will retry)"
    )
    assert win._auto_send_timer.isActive()


def test_two_desks_under_one_device_id_do_not_replace_each_others_list(
    win, monkeypatch
):
    # A folder copied for a second desk carries the Device ID along. The site has taken
    # this desk's list, then the other desk's: from here on this one is told, and what
    # it is told ends it.
    site = _Site(stored=0)
    monkeypatch.setattr(urllib.request, "urlopen", site)
    _arm_auto_send(win)
    win._auto_send_pending = True
    win._on_auto_send_timeout()
    assert win._lbl_auto_send_status.text().startswith("auto: Sent 1 competitor(s)")
    theirs = (win._client_revision + 3, ["11#The Other Desk#Elite#5#1#1990#T#C##"])
    site.lists["dev"] = theirs
    win._auto_send_pending = True
    for _ in range(6):  # raised by every retry, the counter would pass the other's
        win._on_auto_send_timeout()
    assert site.lists == {"dev": theirs}
    assert "Another computer" in win._lbl_auto_send_status.text()
    assert win._auto_send_timer.isActive()
    win._edit_device_id.clear()
    win._on_auto_send_timeout()
    own_id = win._edit_device_id.text()
    assert site.lists.keys() == {"dev", own_id}
    assert site.lists["dev"] == theirs
    assert site.lists[own_id][1] == win._save_as_items()


def test_a_desk_without_a_network_does_not_climb_past_the_other_desks_list(
    win, monkeypatch
):
    # Raised by every try that never left, the counter passed the other desk's: back on
    # the network this list replaced theirs, and neither window said a word.
    site = _Site(stored=0)
    monkeypatch.setattr(urllib.request, "urlopen", site)
    _arm_auto_send(win)
    win._on_send_to_site()

    def no_network(*_args, **_kwargs):
        raise urllib.error.URLError("Network is unreachable")

    monkeypatch.setattr(urllib.request, "urlopen", no_network)
    for number in range(2, 12):
        win._list_save_as.addItem(f"{number}#Runner#Elite#5#1#1990#T#C##")
        win._auto_send_pending = True
        win._on_auto_send_timeout()
        win._on_auto_send_timeout()
    assert win._client_revision == 1
    theirs = (3, ["11#The Other Desk#Elite#5#1#1990#T#C##"])
    site.lists["dev"] = theirs
    monkeypatch.setattr(urllib.request, "urlopen", site)
    win._on_auto_send_timeout()
    assert site.lists["dev"] == theirs
    assert "Another computer" in win._lbl_auto_send_status.text()


def test_a_list_whose_answer_is_lost_goes_again_at_the_same_revision(win, monkeypatch):
    # The site may have it: raised by every try, the counter would pass another desk's
    # list; an edit made meanwhile is a newer list, and says so.
    site = _Site(stored=0)

    def answer_lost(request, timeout):
        site(request, timeout)
        raise TimeoutError("timed out")

    monkeypatch.setattr(urllib.request, "urlopen", answer_lost)
    _arm_auto_send(win)
    win._auto_send_pending = True
    for _ in range(5):
        win._on_auto_send_timeout()
    assert site.log == [("posted", 1)] * 5
    win._list_save_as.addItem("2#Runner Two#Elite#5#1#1990#T#C##")
    monkeypatch.setattr(urllib.request, "urlopen", site)
    win._on_auto_send_timeout()
    assert site.lists["dev"] == (2, win._save_as_items())
    # Answered: the list tried in vain, come back to by an undo, is a new one again.
    win._list_save_as.takeItem(1)
    win._on_send_to_site()
    assert site.lists["dev"] == (3, win._save_as_items())


def test_a_list_tried_in_vain_still_passes_the_sites_older_one(win, monkeypatch):
    # The first try's answer is lost; the site holds this desk's former list further on.
    _arm_auto_send(win)
    monkeypatch.setattr(urllib.request, "urlopen", _no_answer)
    win._on_send_to_site()
    site = _Site(stored=5)
    monkeypatch.setattr(urllib.request, "urlopen", site)
    win._on_send_to_site()
    assert site.lists["dev"] == (6, win._save_as_items())


def test_a_backup_of_the_list_tried_last_is_sent(win, monkeypatch):
    # Saved before its first send it holds no revision, and the site takes none below 1.
    _arm_auto_send(win)
    monkeypatch.setattr(urllib.request, "urlopen", _no_answer)
    win._on_send_to_site()
    backup = _empty_backup() | {"save_items": win._save_as_items()}
    monkeypatch.setattr(mw, "load_backup", lambda path: backup)
    win._load_backup("/prepared-at-home.txt")
    site = _Site(stored=0)
    monkeypatch.setattr(urllib.request, "urlopen", site)
    win._on_send_to_site()
    assert site.log == [("posted", 1)]


def test_a_backup_that_cannot_be_written_does_not_raise_the_counter(win, monkeypatch):
    # Nothing went: raised by every try, the counter would pass another desk's list.
    _arm_auto_send(win)
    written = mw.MainWindow._write_backup
    monkeypatch.setattr(mw.MainWindow, "_write_backup", lambda *a: "No space left")
    for _ in range(5):
        win._on_send_to_site()
    monkeypatch.setattr(mw.MainWindow, "_write_backup", written)
    site = _Site(stored=0)
    monkeypatch.setattr(urllib.request, "urlopen", site)
    win._on_send_to_site()
    assert site.log == [("posted", 1)]


def test_a_device_id_typed_in_takes_that_desks_place(win, monkeypatch):
    # The other laptop is dead: its id typed here, this list replaces its last one.
    site = _Site(stored=0)
    site.lists["dead"] = (40, ["9#Somebody Else#Elite#5#1#1990#T#C##"])
    monkeypatch.setattr(urllib.request, "urlopen", site)
    _arm_auto_send(win)
    win._on_send_to_site()
    win._edit_device_id.setText("dead")
    win._on_send_to_site()
    assert site.lists["dead"] == (41, win._save_as_items())


@pytest.mark.parametrize(
    ("stored", "said"),
    [
        (None, "auto: HTTP 409: Conflict (will retry)"),
        (
            ValueError("HTTP 500: Internal Server Error"),
            "auto: HTTP 500: Internal Server Error (will retry)",
        ),
    ],
)
def test_a_bare_refusal_with_no_revision_to_take_is_said_and_retried(
    win, monkeypatch, stored, said
):
    # A 409 naming no revision, and the site's lists hold none for this desk, or
    # reading them fails: nothing to take, so the refusal is said and sent again later.
    site = _Site(stored=112, names_revision=False)
    monkeypatch.setattr(urllib.request, "urlopen", site)

    def fetched(*_args: str) -> int | None:
        if isinstance(stored, Exception):
            raise stored
        return stored

    monkeypatch.setattr(mw, "fetch_start_list_revision", fetched)
    _arm_auto_send(win)
    win._auto_send_pending = True
    win._on_auto_send_timeout()
    assert site.log == [("posted", 1)]  # no second send with nothing taken
    assert win._lbl_auto_send_status.text() == said
    assert win._client_revision == 1
    assert win._auto_send_timer.isActive()


def test_a_long_upload_status_wraps_instead_of_widening_the_window(win):
    _arm_auto_send(win)
    win.show()
    _app.processEvents()
    narrowest = win.minimumSizeHint().width()
    win._report_auto_send(
        False,
        'Cannot write the backup "C:\\Users\\referee\\OneDrive - Cycling Club\\Desktop'
        '\\race 2026\\data\\spm_backup.txt": No space left on device.',
    )
    _app.processEvents()
    assert win.minimumSizeHint().width() == narrowest


@pytest.mark.parametrize(("exit_anyway", "accepted"), [(False, False), (True, True)])
def test_closing_with_a_backup_that_cannot_be_written_asks_first(
    win, uploads, monkeypatch, exit_anyway, accepted
):
    asked: list[str] = []
    yes, no = mw.QMessageBox.StandardButton.Yes, mw.QMessageBox.StandardButton.No

    def answer(parent, title, text):
        asked.append(text)
        return yes if len(asked) == 1 or exit_anyway else no

    _arm_auto_send(win)
    win._auto_send_pending = True  # an upload owed, which the full disk stops
    monkeypatch.setattr(mw.MainWindow, "_write_backup", _REAL_WRITE_BACKUP)
    monkeypatch.setattr(mw, "save_backup", _full_disk)
    monkeypatch.setattr(mw.QMessageBox, "question", answer)

    class _Event:
        accepted = None

        def accept(self) -> None:
            self.accepted = True

        def ignore(self) -> None:
            self.accepted = False

    event = _Event()
    win.closeEvent(event)
    assert event.accepted is accepted
    assert uploads.calls == []
    assert win._auto_send_timer.isActive() is not accepted  # staying, it retries
    assert "Cannot write the backup" in asked[1]
    assert asked[1].endswith("Exit anyway? What is not saved is lost.")


# -- Transliteration-aware search ------------------------------------------

# Cyrillic fixtures as escapes, to keep this file ASCII (see CLAUDE.md).
_DEN = "\u0414\u0435\u043d"  # Den
# Denis Chernykh
_DENIS_CHERNYKH = "\u0414\u0435\u043d\u0438\u0441 \u0427\u0435\u0440\u043d\u044b\u0445"
_PETROV = "\u041f\u0435\u0442\u0440\u043e\u0432 \u0418\u0432\u0430\u043d"  # Petrov Ivan


def _line(number: str, name: str) -> str:
    return f"{number}#{name}#Elite#5#1#1990#Team#City##0 00:00:00.000#"


def _fill_open(win, *names: str) -> None:
    win._list_open.clear()
    for i, name in enumerate(names, start=1):
        win._list_open.addItem(_line(str(i), name))
    win._list_open.setCurrentRow(-1)
    win._update_open_scripts()


def test_search_finds_a_latin_rider_by_a_cyrillic_fragment(win):
    # The example from the field: registered as "Denis Chernykh", looked up as "Den"
    # typed in Cyrillic.
    _fill_open(win, "Petrov Ivan", "Denis Chernykh")
    win._edit_search.setText(_DEN)
    win._on_search_open()
    assert win._list_open.currentRow() == 1


def test_search_finds_a_cyrillic_rider_by_a_latin_fragment(win):
    _fill_open(win, "Petrov Ivan", _DENIS_CHERNYKH)
    win._edit_search.setText("Chernykh")
    win._on_search_open()
    assert win._list_open.currentRow() == 1


def test_search_still_finds_a_plain_substring(win):
    _fill_open(win, "Petrov Ivan", "Denis Chernykh")
    win._edit_search.setText("1990")
    win._on_search_open()
    assert win._list_open.currentRow() == 0


def test_searching_a_bib_does_not_select_a_shorter_one(win):
    # The reduction must not touch digits: bib 11 is not bib 1.
    win._list_open.clear()
    win._list_open.addItem(_line("1", "Ivanov Ivan"))
    win._list_open.addItem(_line("11", "Petrov Ivan"))
    win._list_open.setCurrentRow(-1)
    win._update_open_scripts()
    win._edit_search.setText("11")
    win._on_search_open()
    assert win._list_open.currentRow() == 1


def test_search_wraps_around_from_the_current_row(win):
    # Find-next behaviour is unchanged: the search starts below the selection.
    _fill_open(win, "Denis Chernykh", "Petrov Ivan", _DENIS_CHERNYKH)
    win._edit_search.setText(_DEN)
    win._on_search_open()
    assert win._list_open.currentRow() == 0
    win._on_search_open()
    assert win._list_open.currentRow() == 2
    win._on_search_open()
    assert win._list_open.currentRow() == 0


def test_search_reports_no_match_and_keeps_the_selection(win, monkeypatch):
    shown: list[str] = []
    monkeypatch.setattr(
        mw.QMessageBox, "information", lambda *a, **k: shown.append(a[2])
    )
    _fill_open(win, "Denis Chernykh")
    win._list_open.setCurrentRow(0)
    win._edit_search.setText("Sidorov")
    win._on_search_open()
    assert shown == ["No matches found."]
    assert win._list_open.currentRow() == 0


def test_an_empty_query_does_nothing(win, monkeypatch):
    monkeypatch.setattr(
        mw.QMessageBox, "information", lambda *a, **k: pytest.fail("no dialog expected")
    )
    _fill_open(win, "Denis Chernykh")
    win._edit_search.setText("")
    win._on_search_open()
    assert win._list_open.currentRow() == -1


def test_searching_an_empty_list_reports_no_match(win, monkeypatch):
    shown: list[str] = []
    monkeypatch.setattr(
        mw.QMessageBox, "information", lambda *a, **k: shown.append(a[2])
    )
    win._list_open.clear()
    win._edit_search.setText(_DEN)
    win._on_search_open()
    assert shown == ["No matches found."]


def test_the_protocol_search_transliterates_too(win):
    win._list_save_as.addItem(_line("1", "Petrov Ivan"))
    win._list_save_as.addItem(_line("2", "Denis Chernykh"))
    win._list_save_as.setCurrentRow(-1)
    win._edit_search_save_as.setText(_DEN)
    win._on_search_save_as()
    assert win._list_save_as.currentRow() == 1


def test_a_search_after_a_site_load_sees_the_new_riders(win, monkeypatch):
    _fill_open(win, "Petrov Ivan")
    payload = {
        "participants": [
            {
                "category_id": 1,
                "category_name": "Elite",
                "last_name": "Chernykh",
                "first_name": "Denis",
                "birth_year": 1990,
                "team": "",
                "city": "",
            }
        ],
        "categories": [
            {"id": 1, "name": "Elite", "laps": 5, "bib_from": 1, "bib_to": 50}
        ],
    }
    monkeypatch.setattr(win, "_fetch_site_payload", lambda: payload)
    win._on_replace_from_site()
    win._list_open.setCurrentRow(-1)
    win._edit_search.setText(_DEN)
    win._on_search_open()
    assert win._list_open.currentRow() == 0


# -- The list is reduced once per change, the query on every search ---------


def test_the_list_is_reduced_only_when_it_changes(win, monkeypatch):
    calls: list[str] = []
    real = app_search.search_forms

    def counting(text: str):
        calls.append(text)
        return real(text)

    # Patched on the module the index reaches through, not on the name main_window
    # imported -- so this counts list reductions, not query reductions.
    monkeypatch.setattr(app_search, "search_forms", counting)
    _fill_open(win, "Petrov Ivan", "Denis Chernykh")
    assert len(calls) == 2  # indexed once, on the change

    win._edit_search.setText(_DEN)
    win._on_search_open()
    win._on_search_open()
    assert len(calls) == 2  # two more searches, no re-reduction

    win._list_open.addItem(_line("3", "Sidorov Ivan"))
    win._on_search_open()
    assert len(calls) == 5  # the list changed, so all three lines were reduced


# -- The scripts line under the pre-registration list ----------------------


def test_scripts_line_names_both_scripts(win):
    _fill_open(win, "Denis Chernykh", _DENIS_CHERNYKH)
    assert win._lbl_open_scripts.text() == "Scripts in list: Cyrillic, Latin"


def test_scripts_line_names_one_script(win):
    # No Latin anywhere in the line, not even in the group or the team.
    win._list_open.clear()
    win._list_open.addItem(f"1#{_PETROV}#########")
    win._update_open_scripts()
    assert win._lbl_open_scripts.text() == "Scripts in list: Cyrillic"


def test_scripts_line_on_an_empty_list(win):
    _fill_open(win)
    assert win._lbl_open_scripts.text() == "Scripts in list: -"


def test_scripts_line_catches_up_on_the_next_search(win):
    # The search refreshes the index anyway, so the line reports what it found even
    # for a change that did not come through a load path.
    _fill_open(win, "Petrov Ivan")
    assert win._lbl_open_scripts.text() == "Scripts in list: Latin"
    win._list_open.addItem(f"2#{_PETROV}#########")
    win._edit_search.setText("Petrov")
    win._on_search_open()
    assert win._lbl_open_scripts.text() == "Scripts in list: Cyrillic, Latin"


def test_scripts_line_follows_a_backup_load(win):
    data = _empty_backup()
    data["open_items"] = [f"1#{_DENIS_CHERNYKH}#########"]
    win._fill_from_backup(data)
    assert win._lbl_open_scripts.text() == "Scripts in list: Cyrillic"


# -- require_payment travels from the payload into the start list ------------


def _unpaid_payload(require_payment: bool) -> dict:
    return {
        "require_payment": require_payment,
        "participants": [
            {
                "category_id": 1,
                "category_name": "Elite",
                "last_name": "Owes",
                "first_name": "Money",
                "birth_year": 1991,
                "team": "",
                "city": "",
                "is_paid": False,
            }
        ],
        "categories": [
            {"id": 1, "name": "Elite", "laps": 5, "bib_from": 1, "bib_to": 50}
        ],
    }


def test_replace_marks_an_unpaid_participant(win, monkeypatch):
    monkeypatch.setattr(win, "_fetch_site_payload", lambda: _unpaid_payload(True))
    win._on_replace_from_site()
    line = win._list_open.item(0).text()
    assert line.split("#")[0] == "NOT_PAID"
    assert "Owes Money" in line


def test_replace_leaves_the_number_empty_when_nothing_is_charged(win, monkeypatch):
    monkeypatch.setattr(win, "_fetch_site_payload", lambda: _unpaid_payload(False))
    win._on_replace_from_site()
    assert win._list_open.item(0).text().split("#")[0] == ""


def test_selecting_an_unpaid_rider_keeps_the_marking(win):
    # The marking has to survive until the referee has dealt with the rider, so
    # the AutoShift bib allocator must not quietly overwrite it on selection the
    # way it fills an empty bib. Nothing is computed from a non-numeric bib
    # either, which is what keeps this from raising.
    _prepare_auto_shift(win, "1-50", first="1", delay="30")
    win._list_open.addItem("NOT_PAID#Owes Money#Elite#5#1#1991####0 00:00:00.000#")
    win._list_open.setCurrentRow(0)
    win._parse_and_fill_form(win._list_open.item(0).text())
    assert win._edit_number.text() == "NOT_PAID"
    assert win._edit_time_shift.text() == "0 00:00:00.000"


def test_an_unpaid_rider_goes_into_the_protocol_with_all_his_data(win):
    # By design: at the desk only the money is left to take and a number to give.
    line = "NOT_PAID#Owes Money#Elite#5#1#1991#Team#City#m@x.y#0 00:00:00.000#r7#A1#"
    win._list_open.addItem(line)
    win._list_open.setCurrentRow(0)
    win._on_open_to_protocol()
    win._on_edit_open()
    win._on_save_to_file()
    assert win._save_as_items() == [line, line]


def test_a_number_brings_its_start_delay_while_autoshift_is_on(win):
    # An unpaid rider is opened with no bib, so with no delay: given a number, he was
    # saved as starting first.
    win._add_group_row("TT#1", "1-50")
    win._edit_first_number.setText("1")
    win._edit_delay.setText("30")
    win._remember_shift_inputs()
    win._chk_auto_shift.setChecked(True)
    for number, delay in (("1", "00:00:00"), ("2", "00:00:30")):
        win._list_save_as.addItem(f"{number}#Paid#TT#1#1#1991####0 {delay}.000#")
    win._parse_and_fill_form("NOT_PAID#Owes Money#TT#1#1#1991####0 00:00:00.000#")
    win._on_get_number()
    assert win._edit_number.text() == "3"
    assert win._edit_time_shift.text() == "0 00:01:00.000"


def test_a_number_typed_brings_its_delay_and_a_delay_typed_stays(win):
    _prepare_auto_shift(win, "1-50", first="1", delay="30")
    win._parse_and_fill_form("5#Runner#Elite#5#1#1991####0 00:02:00.000#")
    _type(win._edit_number, "9")
    assert win._edit_time_shift.text() == "0 00:04:00.000"
    # A late rider's own delay: neither the number typed nor Get number takes it away.
    _type(win._edit_time_shift, "0 00:25:00.000")
    _type(win._edit_number, "7")
    win._on_get_number()
    win._on_save_to_file()
    assert parse_competitor_line(win._save_as_items()[-1])["time_shift"] == (
        "0 00:25:00.000"
    )
    # It was that rider's: the next one's goes by the number again.
    win._edit_name.setText("Runner Two")
    _type(win._edit_number, "3")
    assert win._edit_time_shift.text() == "0 00:01:00.000"
    win._btn_clear_shift.click()
    win._on_get_number()
    assert win._edit_time_shift.text() == "0 00:00:00.000"
    win._on_current_time()
    now = win._edit_time_shift.text()
    win._on_get_number()
    assert win._edit_time_shift.text() == now != "0 00:00:00.000"


@pytest.mark.parametrize("ticked", [True, False])
def test_a_saved_riders_delay_does_not_pass_to_the_next(win, ticked):
    _prepare_auto_shift(win, "1-50", first="", delay="")
    win._chk_auto_shift.setChecked(ticked)
    for number, name, typed in (("5", "Late", "0 00:25:00.000"), ("6", "Next", "")):
        _type(win._edit_number, number)
        win._edit_name.setText(name)
        if typed:
            _type(win._edit_time_shift, typed)
        win._on_save_to_file()
    assert [
        parse_competitor_line(line)["time_shift"] for line in win._save_as_items()[-2:]
    ] == ["0 00:25:00.000", "0 00:00:00.000"]


@pytest.mark.parametrize("ticked", [True, False])
def test_a_team_joined_before_its_bib_is_typed_gets_the_bibs_delay(win, ticked):
    _prepare_auto_shift(win, "1-50", first="1", delay="30")
    win._chk_auto_shift.setChecked(ticked)
    win._parse_and_fill_form("#Runner One#Elite#5#1#1991####0 00:00:00.000#")
    win._list_open.addItem("#Runner Two#Elite#5#1#1992####0 00:00:00.000#")
    win._list_open.setCurrentRow(0)
    win._on_add_into_team()
    win._chk_auto_shift.setChecked(True)
    _type(win._edit_number, "12")
    assert win._edit_time_shift.text() == "0 00:05:30.000"


def test_the_first_member_of_a_team_brings_the_teams_delay(win):
    # A prepared list has the delays; with AutoShift off the form's empty one stood for
    # the team's before there was a team.
    win._chk_auto_shift.setChecked(False)
    for name in ("Runner One", "Runner Two"):
        win._list_open.addItem(f"#{name}#Elite#5#1#1991####0 00:05:00.000###")
    for _member in range(2):
        win._list_open.setCurrentRow(0)
        win._on_add_into_team()
    assert win._edit_time_shift.text() == "0 00:05:00.000"


def test_another_group_picked_brings_its_own_delay(win):
    # The form's order: the number, the name, then the group. The delay of the group
    # shown while the number was typed was saved as the rider's.
    _prepare_auto_shift(win, "1-50#1#30")
    win._add_group_row("Women#3", "101-150#101#60")
    win._add_group_row("Mass start#5", "201-250")
    _type(win._edit_number, "103")
    assert win._edit_time_shift.text() == "0 00:51:00.000"
    _pick_group(win, "Women#3")
    assert win._edit_time_shift.text() == "0 00:02:00.000"
    _pick_group(win, "Mass start#5")  # it gives no delay
    assert win._edit_time_shift.text() == "0 00:00:00.000"
    _type(win._edit_time_shift, "0 00:25:00.000")
    _pick_group(win, "Women#3")
    assert win._edit_time_shift.text() == "0 00:25:00.000"


def test_a_line_moved_to_a_group_without_a_delay_gets_its_own_back(win):
    _prepare_auto_shift(win, "1-50#1#30")
    win._add_group_row("Mass start#5", "201-250")
    win._parse_and_fill_form("11#Runner#Elite#5#1#1991####0 00:07:00.000#")
    assert win._edit_time_shift.text() == "0 00:05:00.000"
    _pick_group(win, "Mass start#5")
    assert win._edit_time_shift.text() == "0 00:07:00.000"
    # Saved, the line's delay is not the next one's either.
    win._on_save_to_file()
    _type(win._edit_number, "205")
    assert win._edit_time_shift.text() == "0 00:00:00.000"


def test_get_number_leaves_the_delay_alone_while_autoshift_is_off(win):
    _prepare_auto_shift(win, "1-50", first="1", delay="30")
    win._chk_auto_shift.setChecked(False)
    win._parse_and_fill_form("#Runner#Elite#5#1#1991####0 00:07:00.000#")
    win._on_get_number()
    assert win._edit_time_shift.text() == "0 00:07:00.000"


def test_a_line_saved_anew_leaves_the_old_one_selected_for_delete(win, monkeypatch):
    # The numbered line was selected: Delete took the rider out and left NOT_PAID.
    monkeypatch.setattr(
        mw.QMessageBox, "question", lambda *a: mw.QMessageBox.StandardButton.Yes
    )
    win._add_group_row("Elite#5", "1-50")
    for start, ref in (("1#Paid One", "r1"), ("NOT_PAID#Owes Money", "r2")):
        line = f"{start}#Elite#5#1#1991####0 00:00:00.000#{ref}#"
        win._list_save_as.addItem(line)
    win._list_save_as.setCurrentRow(1)
    win._btn_edit_save_as.click()
    win._on_get_number()
    win._on_save_to_file()
    win._on_delete()
    assert [line.split("#")[:2] for line in win._save_as_items()] == [
        ["1", "Paid One"],
        ["2", "Owes Money"],
    ]


def test_two_unpaid_riders_in_the_protocol_share_no_bib(win, monkeypatch):
    # They were told as a duplicate id, and the selection went to one of them.
    for name in ("Owes Money", "Owes Too"):
        win._list_open.addItem(f"NOT_PAID#{name}#Elite#5#1#1991####0 00:00:00.000#")
    monkeypatch.setattr(
        mw.QMessageBox, "question", lambda *a: mw.QMessageBox.StandardButton.Yes
    )
    win._on_all_to_protocol()
    assert len(win._save_as_items()) == 2
    assert win._lbl_error.isHidden()


def test_upload_reads_relative_protocol_from_app_folder(win, monkeypatch, tmp_path):
    from unittest.mock import MagicMock

    race = tmp_path / "race"
    race.mkdir()
    unrelated = tmp_path / "working"
    unrelated.mkdir()
    monkeypatch.chdir(unrelated)
    monkeypatch.setattr(paths, "base_dir", lambda: race)
    monkeypatch.setattr(mw, "write_start_protocol", write_start_protocol)
    win._start_protocol_file = "start.txt"
    win._list_save_as.clear()
    win._list_save_as.addItem("12#Rider#GroupA#")
    win._edit_ftp_address.setText("ftp://host/path/#login#password")
    ftp = MagicMock()
    ftp.__enter__.return_value = ftp
    sent = []
    ftp.storbinary.side_effect = lambda command, stream: sent.append(
        (command, stream.read())
    )
    monkeypatch.setattr(mw.ftplib, "FTP", lambda *args: ftp)

    win._on_upload()

    assert sent == [("STOR start.txt", b"12#Rider#GroupA#\n")]
    assert (race / "start.txt").exists()
    assert win._start_protocol_file == "start.txt"


@pytest.mark.parametrize(("address", "port"), [("host:2121", 2121), ("host", 21)])
def test_upload_goes_to_the_port_of_the_address_and_waits_ten_seconds(
    win, monkeypatch, address, port
):
    # As FinishProtocolGenerator reads the same address: the port was dropped here, and
    # a server that never answers held the window for as long as the system waits.
    from unittest.mock import MagicMock

    ftp = MagicMock()
    ftp.__enter__.return_value = ftp
    monkeypatch.setattr(mw.ftplib, "FTP", lambda *args: ftp)
    win._start_protocol_file = "start.txt"
    win._edit_ftp_address.setText(f"ftp://{address}/race/#judge#secret")
    win._on_upload()
    ftp.connect.assert_called_once_with("host", port, timeout=10)
    ftp.login.assert_called_once_with("judge", "secret")


# -- timing chips (field 11), ChronometerPython issue #49 -----------------------------


def _chip_line(chips: str = "", number: str = "120", refs: str = "") -> str:
    return build_competitor_line(
        number,
        "Ivanov Ivan",
        "M40#3",
        "1",
        "1984",
        "T",
        "C",
        "",
        "0 00:00:00.000",
        refs,
        chips,
    )


# A line from a later version: something after the chips must survive copies too.
_LATER = _chip_line("A1,B2", refs="r9") + "future#"


def _fill(win, number="120", chips=""):
    win._parse_and_fill_form(_chip_line(number=number))
    win._edit_chips.setText(chips)


def test_saving_writes_the_chips_and_clears_the_field(win):
    _fill(win, chips="e280 1170 0000 020a, E2801170000002AB")
    win._on_save_to_file()
    # The spaces were dropped: the first Save shows the ids, the second saves them.
    assert win._save_as_items() == []
    assert win._edit_chips.text() == "E28011700000020A, E2801170000002AB, "
    win._on_save_to_file()
    saved = win._save_as_items()[0]
    assert saved.endswith("#E28011700000020A,E2801170000002AB#")
    assert win._edit_chips.text() == ""


def test_opening_a_line_fills_the_chip_field(win):
    win._parse_and_fill_form(_chip_line("A1,B2"))
    assert win._edit_chips.text() == "A1,B2, "


def test_changing_the_bib_keeps_the_chips(win):
    win._parse_and_fill_form(_chip_line("A1,B2", number="120"))
    win._edit_number.setText("121")
    win._on_save_to_file()
    line = win._save_as_items()[0]
    assert parse_competitor_line(line)["number"] == "121"
    assert parse_competitor_line(line)["chips"] == "A1,B2"


@pytest.mark.parametrize(
    ("typed", "after"),
    [("A1", "A1, "), ("A1, ", "A1, "), ("A1;", "A1;"), ("", "")],
)
def test_enter_in_the_chip_field_adds_one_separator(win, typed, after):
    win._edit_chips.setText(typed)
    win._edit_chips.returnPressed.emit()
    assert win._edit_chips.text() == after


def test_an_open_list_with_a_foreign_chip_id_is_reported_on_loading(
    win, monkeypatch, tmp_path
):
    shown = []
    monkeypatch.setattr(mw.QMessageBox, "warning", lambda *a: shown.append(a[2]))
    # Written by hand elsewhere: the form would never let this field through.
    bad = _chip_line(number="")[:-1] + f"{chr(0x415)}280A#"
    full_width = _chip_line(number="")[:-1] + f"{chr(0xFF21)}1#"
    good = _chip_line("A1", number="")
    path = tmp_path / "open.txt"
    # 11 separators and text after them: no chip field, as everywhere else.
    old_tail = "9#Old#M40#3#1#1984#T#C##0 00:00:00.000#r1#" + chr(0x415)
    path.write_text(f"{good}\n{bad}\n{full_width}\n{old_tail}\n", encoding="utf-8")
    monkeypatch.setattr(
        mw.QFileDialog, "getOpenFileName", lambda *a, **k: (str(path), "")
    )
    win._on_open_list()
    assert win._list_open.count() == 4
    assert len(shown) == 1
    assert bad in shown[0]
    assert full_width in shown[0]
    assert good not in shown[0]
    assert old_tail not in shown[0]


def test_a_protocol_line_with_a_foreign_chip_id_lights_the_chip_warning(win):
    foreign = _chip_line(number="7")[:-1] + f"{chr(0x415)}280A#"
    win._list_save_as.addItems([_chip_line("A1", number="1"), foreign])
    win._list_save_as.setCurrentRow(0)  # the line the referee is working on
    win._refresh_duplicate_indicator()
    assert win._lbl_error.isHidden()
    assert not win._lbl_chip_error.isHidden()
    assert "line 2" in win._lbl_chip_error.text()
    assert win._list_save_as.currentRow() == 0


def test_a_site_relays_members_count_when_a_member_is_added(win):
    win._parse_and_fill_form(_chip_line(number="21"))
    win._edit_name.setText("Kim A<br>Lee B")  # a relay as the site may send it
    win._list_open.addItem(_chip_line("C1", number=""))
    win._list_open.setCurrentRow(0)
    win._on_add_into_team()
    assert win._edit_chips.text() == "; ; C1, "


def test_chips_scanned_before_the_first_member_are_that_members(win):
    win._edit_chips.setText("A1")  # scanned into the empty form first
    win._list_open.addItems([_chip_line(number=""), _chip_line(number="")])
    win._list_open.setCurrentRow(0)
    win._on_add_into_team()
    assert win._edit_chips.text() == "A1, "
    win._list_open.setCurrentRow(1)
    win._on_add_into_team()
    assert win._edit_chips.text() == "A1; "


def test_a_scan_after_a_member_without_chips_is_that_members(win, monkeypatch):
    shown = []
    monkeypatch.setattr(mw.QMessageBox, "information", lambda *a: shown.append(a[2]))
    win._parse_and_fill_form(_chip_line("A1", number="21"))
    win._list_open.addItem(_chip_line(number=""))  # a member without chips
    win._list_open.setCurrentRow(0)
    win._on_add_into_team()
    assert win._edit_chips.text() == "A1; "
    win._edit_chips.end(False)
    win._edit_chips.insert("B1")  # the reader scans the member's chip
    win._on_save_to_file()
    assert shown == []
    assert parse_competitor_line(win._save_as_items()[0])["chips"] == "A1;B1"


def test_one_chip_typed_for_two_riders_is_shown_before_saving(win, monkeypatch):
    shown = []
    monkeypatch.setattr(mw.QMessageBox, "information", lambda *a: shown.append(a[2]))
    _fill(win, chips="A1; A1")
    win._on_save_to_file()
    assert win._save_as_items() == []
    assert win._edit_chips.text() == "A1; "
    assert "Rider 2: (no chips)" in shown[0]


def test_a_scan_after_chips_the_form_put_there_is_an_id_of_its_own(win):
    win._parse_and_fill_form(_chip_line("A1,B2", number="5"))
    win._edit_chips.insert("E2801170000002AB")  # cursor at the end, as after setText
    win._on_save_to_file()
    assert parse_competitor_line(win._save_as_items()[0])["chips"] == (
        "A1,B2,E2801170000002AB"
    )


def test_a_scan_into_the_middle_of_the_chip_field_is_separated_there(win):
    win._edit_chips.setText("A1, C3")
    win._edit_chips.setCursorPosition(len("A1, "))
    win._edit_chips.insert("B2")  # what a desk reader types
    win._edit_chips.returnPressed.emit()
    assert win._edit_chips.text() == "A1, B2, C3"


def test_a_wrong_layout_stops_the_save_and_keeps_the_form(win, monkeypatch):
    shown = []
    monkeypatch.setattr(mw.QMessageBox, "warning", lambda *a: shown.append(a[2]))
    cyr_e = chr(0x415)
    _fill(win, chips=f"{cyr_e}2801170000002AB, A1")
    win._edit_name.setText("Ivanov Ivan")
    win._on_save_to_file()
    assert win._save_as_items() == []
    assert win._edit_chips.text() == f"{cyr_e}2801170000002AB, A1"
    assert win._edit_number.text() == "120"
    assert f"{cyr_e}2801170000002AB" in shown[0]
    assert "A1" not in shown[0].split("\n\n")[1]


def test_open_to_protocol_and_all_to_protocol_copy_the_chips(win, monkeypatch):
    monkeypatch.setattr(
        mw.QMessageBox, "question", lambda *a: mw.QMessageBox.StandardButton.Yes
    )
    win._list_open.addItem(_LATER)
    win._list_open.setCurrentRow(0)
    win._on_open_to_protocol()
    win._on_all_to_protocol()
    assert win._save_as_items() == [_LATER, _LATER]


def test_the_start_list_upload_sends_the_lines_as_they_are(win, monkeypatch):
    sent = []
    monkeypatch.setattr(
        mw, "upload_start_list", lambda url, tok, dev, items, rev: sent.append(items)
    )
    win._edit_http_site_url.setText("https://s")
    win._edit_http_token.setText("tok")
    win._list_save_as.addItem(_LATER)
    assert win._upload_to_site()[0]
    assert sent == [[_LATER]]


def test_a_team_merge_still_asks_before_saving_a_cleaned_id(win):
    win._parse_and_fill_form(_chip_line(number="120"))
    win._edit_chips.setText("e280 1170, 0000 020a")
    win._list_open.addItem(_chip_line("B1", number=""))
    win._list_open.setCurrentRow(0)
    win._on_add_into_team()
    win._on_save_to_file()
    assert win._save_as_items() == []
    assert win._edit_chips.text() == "E2801170, 0000020A; B1, "


def test_a_member_added_to_a_team_saved_without_chips_takes_the_next_stage(win):
    win._parse_and_fill_form(_chip_line(number="21"))
    win._edit_name.setText("Kim A / Lee B")
    win._list_open.addItem(_chip_line("C1", number=""))
    win._list_open.setCurrentRow(0)
    win._on_add_into_team()
    assert win._edit_chips.text() == "; ; C1, "


def test_starting_a_team_takes_the_stage_of_its_first_line_not_the_last_saved(win):
    win._parse_and_fill_form(_chip_line("A1", number="21"))
    win._edit_stage.setText("3")
    win._on_save_to_file()  # clears the rider, leaves the stage field as it was
    assert win._edit_name.text() == ""
    win._list_open.addItem(_chip_line("X1", number=""))  # a solo line: stage "1"
    win._list_open.setCurrentRow(0)
    win._on_add_into_team()
    assert win._edit_stage.text() == "1"


def test_the_first_member_added_to_an_empty_form_is_the_first_rider(win):
    win._list_open.addItems([_chip_line("C1", number=""), _chip_line("D1", number="")])
    win._list_open.setCurrentRow(0)
    win._on_add_into_team()  # the name becomes " / Ivanov Ivan"
    win._list_open.setCurrentRow(1)
    win._on_add_into_team()
    assert win._edit_chips.text() == "C1; D1, "


def test_adding_a_member_keeps_the_teams_stage_count(win):
    win._parse_and_fill_form(_chip_line("A1", number="21"))
    win._edit_stage.setText("3")
    win._list_open.addItem(_chip_line("B1", number=""))  # a site line: stage "1"
    win._list_open.setCurrentRow(0)
    win._on_add_into_team()
    assert win._edit_stage.text() == "3"
    assert win._edit_chips.text() == "A1; B1, "


def test_a_team_carries_every_members_chips(win):
    win._parse_and_fill_form(_chip_line("A1, B2", number="120"))
    win._list_open.addItem(_chip_line("B2,C3", number=""))
    win._list_open.setCurrentRow(0)
    win._on_add_into_team()
    assert win._edit_chips.text() == "A1, B2; B2, C3, "
    assert win._edit_number.text() == "120"
    # B2 for both riders: the first Save shows it dropped, the second saves.
    win._on_save_to_file()
    assert win._edit_chips.text() == "A1, B2; C3, "
    win._on_save_to_file()
    assert parse_competitor_line(win._save_as_items()[0])["chips"] == "A1,B2;C3"


def test_a_chip_on_two_bibs_is_named_without_moving_the_selection(win):
    win._list_save_as.addItems(
        [
            _chip_line("A1", number="1"),
            _chip_line("B1", number="2"),
            _chip_line("A1", number="3"),
        ]
    )
    win._list_save_as.setCurrentRow(1)
    win._refresh_duplicate_indicator()
    assert win._lbl_error.isHidden()
    assert not win._lbl_chip_error.isHidden()
    assert win._lbl_chip_error.text() == "ONE CHIP ON TWO BIBS! (line 3)"
    assert win._list_save_as.currentRow() == 1


def test_chips_scanned_before_opening_a_registration_are_kept_and_said(
    win, monkeypatch
):
    shown = []
    monkeypatch.setattr(mw.QMessageBox, "information", lambda *a: shown.append(a[2]))
    _type(win._edit_chips, "A1")  # what typing or a desk reader does
    win._list_open.addItem(_chip_line(number=""))
    win._list_open.setCurrentRow(0)
    win._on_edit_open()
    assert win._edit_chips.text() == "A1, "
    assert "A1" in shown[0]


def test_a_protocol_line_opened_for_correction_shows_its_own_chips(win, monkeypatch):
    shown = []
    monkeypatch.setattr(mw.QMessageBox, "information", lambda *a: shown.append(a[2]))
    _type(win._edit_chips, "A1")
    win._list_save_as.addItem(_chip_line("B1", number="5"))
    win._list_save_as.setCurrentRow(0)
    win._on_edit_save_as()
    assert win._edit_chips.text() == "B1, "
    assert "not added" in shown[0] and "A1" in shown[0]


def _type_chips(win, text):
    """What typing or a desk reader does to the chip field."""
    _type(win._edit_chips, text)


def test_only_the_ids_typed_after_a_line_was_opened_go_to_the_next_one(win):
    win._list_open.addItems(
        [_chip_line("X1", number=""), _chip_line(number=""), _chip_line(number="")]
    )
    win._list_open.setCurrentRow(0)
    win._on_edit_open()
    assert win._edit_chips.text() == "X1, "
    _type_chips(win, "X1, Y1")
    win._list_open.setCurrentRow(1)
    win._on_edit_open()
    assert win._edit_chips.text() == "Y1, "
    win._list_open.setCurrentRow(2)
    win._on_edit_open()
    assert win._edit_chips.text() == ""


def test_a_scan_before_opening_a_line_with_chips_joins_them(win):
    _type_chips(win, "A1")
    win._list_open.addItem(_chip_line("X1", number=""))
    win._list_open.setCurrentRow(0)
    win._on_edit_open()
    assert win._edit_chips.text() == "X1, A1, "


def test_a_scan_before_pasting_a_registration_form_is_kept(win, monkeypatch):
    _type_chips(win, "A1")
    form = _chip_line(number="")
    monkeypatch.setattr(win, "_text_area_dialog", lambda *a, **k: (True, form))
    win._on_parse_new_competitor()
    assert win._edit_chips.text() == "A1, "


def test_chips_left_from_an_opened_line_are_not_carried_to_the_next(win):
    win._list_open.addItems([_chip_line("C1", number=""), _chip_line(number="")])
    win._list_open.setCurrentRow(0)
    win._on_edit_open()
    win._list_open.setCurrentRow(1)
    win._on_edit_open()
    assert win._edit_chips.text() == ""


def test_a_line_s_own_chip_left_after_an_edit_does_not_travel(win):
    win._list_save_as.addItem(_chip_line("A1,B1", number="5"))
    win._list_save_as.setCurrentRow(0)
    win._on_edit_save_as()
    _type_chips(win, "B1, ")  # the registrar deletes A1, then changes their mind
    win._list_open.addItem(_chip_line(number=""))
    win._list_open.setCurrentRow(0)
    win._on_edit_open()
    assert win._edit_chips.text() == ""


def test_a_scan_shown_cleaned_still_travels_to_the_rider_opened_next(win, monkeypatch):
    shown = []
    monkeypatch.setattr(mw.QMessageBox, "information", lambda *a: shown.append(a[2]))
    _fill(win)
    _type_chips(win, "e280 1170")
    win._on_save_to_file()  # stops: the cleaned id is shown
    assert win._edit_chips.text() == "E2801170, "
    win._list_open.addItem(_chip_line(number=""))  # the right rider, opened now
    win._list_open.setCurrentRow(0)
    win._on_edit_open()
    assert win._edit_chips.text() == "E2801170, "
    assert "E2801170" in shown[-1]


def test_a_scan_before_opening_a_relay_is_named_not_placed(win, monkeypatch):
    shown = []
    monkeypatch.setattr(mw.QMessageBox, "information", lambda *a: shown.append(a[2]))
    _type_chips(win, "C1")
    relay = build_competitor_line(
        "",
        "Kim A / Lee B / Park C",
        "M40#3",
        "3",
        "1990",
        "T",
        "C",
        "",
        "0 00:00:00.000",
        "",
        "A1",
    )
    win._list_open.addItem(relay)
    win._list_open.setCurrentRow(0)
    win._on_edit_open()
    assert win._edit_chips.text() == "A1, "
    assert "relay of 3 stages" in shown[0] and "C1" in shown[0]


def test_ids_typed_before_adding_after_a_rider_with_chips_are_pointed_out(
    win, monkeypatch
):
    shown = []
    monkeypatch.setattr(mw.QMessageBox, "information", lambda *a: shown.append(a[2]))
    win._parse_and_fill_form(_chip_line("A1", number="21"))  # the leader, with a chip
    _type_chips(win, "A1, B1")  # the leader's second chip, or the member's?
    win._list_open.addItem(_chip_line(number=""))
    win._list_open.setCurrentRow(0)
    win._on_add_into_team()
    assert win._edit_chips.text() == "A1, B1; "
    assert "B1" in shown[0] and "last semicolon" in shown[0]


def test_ids_scanned_for_a_leader_who_had_none_need_no_notice(win, monkeypatch):
    shown = []
    monkeypatch.setattr(mw.QMessageBox, "information", lambda *a: shown.append(a[2]))
    win._parse_and_fill_form(_chip_line(number="21"))  # the leader, no chips yet
    _type_chips(win, "A1")
    win._list_open.addItem(_chip_line(number=""))
    win._list_open.setCurrentRow(0)
    win._on_add_into_team()
    assert win._edit_chips.text() == "A1; "
    assert shown == []


def test_a_rider_s_own_tag_scanned_before_opening_is_not_doubled(win, monkeypatch):
    shown = []
    monkeypatch.setattr(mw.QMessageBox, "information", lambda *a: shown.append(a[2]))
    _type_chips(win, "e2801170")
    win._list_open.addItem(_chip_line("E2801170", number=""))
    win._list_open.setCurrentRow(0)
    win._on_edit_open()
    assert win._edit_chips.text() == "E2801170, "
    assert shown == []


def test_a_scan_into_an_opened_team_without_chips_goes_to_its_last_member(
    win, monkeypatch
):
    shown = []
    monkeypatch.setattr(mw.QMessageBox, "information", lambda *a: shown.append(a[2]))
    team = build_competitor_line(
        "21", "Kim A / Lee B", "M40#3", "3", "1990", "T", "C", "", "0 00:00:00.000"
    )
    win._list_save_as.addItem(team)
    win._list_save_as.setCurrentRow(0)
    win._on_edit_save_as()
    _type_chips(win, "T1")
    win._list_open.addItem(_chip_line(number=""))
    win._list_open.setCurrentRow(0)
    win._on_add_into_team()
    assert win._edit_chips.text() == "; T1; "
    assert "T1" in shown[0]  # an opened team: whose scan it was is unclear


def test_ids_placed_by_hand_after_a_semicolon_are_left_alone(win, monkeypatch):
    shown = []
    monkeypatch.setattr(mw.QMessageBox, "information", lambda *a: shown.append(a[2]))
    win._parse_and_fill_form(_chip_line("A1", number="21"))
    win._list_open.addItems([_chip_line(number=""), _chip_line(number="")])
    win._list_open.setCurrentRow(0)
    win._on_add_into_team()  # the field is "A1; "
    _type_chips(win, "A1; B1; T1")  # B1 for member 2, T1 placed for member 3
    win._list_open.setCurrentRow(1)
    win._on_add_into_team()
    assert win._edit_chips.text() == "A1; B1; T1, "
    assert shown == []


def test_save_as_inside_the_folder_goes_along_with_its_copy(win, tmp_path, monkeypatch):
    """The dialog answers with a whole path: kept so, the copy of the folder made for
    the next event would write this event's file."""
    monkeypatch.chdir(tmp_path)
    kept = []
    for path in (tmp_path / "data/start.txt", tmp_path.parent / "start.txt"):
        monkeypatch.setattr(
            mw.QFileDialog, "getSaveFileName", lambda *a, p=path: (str(p), "")
        )
        win._on_save_as_start()
        kept.append(win._start_protocol_file)
    assert kept == ["data/start.txt", "../start.txt"]


def test_a_whole_path_kept_before_is_saved_from_the_folder(win, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    kept = {**_empty_backup(), "start_protocol_file": str(tmp_path / "lists/start.txt")}
    monkeypatch.setattr(mw, "load_backup", lambda path: kept)
    win._load_backup("backup.txt")
    assert _REAL_WRITE_BACKUP(win, "", "backup.txt") == ""
    assert "lists/start.txt" in (tmp_path / "backup.txt").read_text().splitlines()
