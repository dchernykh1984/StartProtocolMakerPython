"""PySide6 main window for Start Protocol Maker."""

from __future__ import annotations

import ftplib
import re
import time
import uuid
from pathlib import Path
from urllib.parse import urlparse

from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.http_io import (
    NotSentError,
    RevisionConflictError,
    fetch_participants,
    fetch_start_list_revision,
    upload_start_list,
)
from app.models import (
    CHIPS_FIELD,
    DEFAULT_NUMBER_RANGE,
    auto_shift_time,
    build_competitor_line,
    categories_to_group_rows,
    check_duplicate_fields,
    chip_rows,
    chips_added,
    cleaned_chip_text,
    current_local_seconds,
    describe_foreign_chip,
    duplicate_ref_row,
    foreign_chip_tokens,
    get_field,
    get_next_number,
    get_time_from_seconds,
    has_chips_field,
    join_refs,
    load_backup,
    merge_chip_text,
    merge_number_range,
    merge_open_lines,
    other_laps,
    parse_competitor_line,
    participant_to_open_line,
    place_typed_chips,
    rider_had_chips,
    save_backup,
    split_refs,
    write_start_protocol,
)
from app.paths import app_path, portable_path
from app.search import SearchIndex, chip_query, search_forms

_NO_SHIFT = "0 00:00:00.000"
_BACKUP_FOLDER = "data"
_BACKUP_FILENAME = "spm_backup.txt"
# Edits arrive in bursts (a name, then a bib, then a shift); waiting out a short
# idle window collapses them into a single upload instead of one call per click.
_AUTO_SEND_DELAY_MS = 2000
# A failed upload cannot wait for the next edit: registration goes quiet exactly
# when the list matters most, so auto mode keeps retrying on its own.
_AUTO_SEND_RETRY_MS = 15000
_SAME_DEVICE_ID = (
    "Another computer sends its list under this Device ID, so this one is not sent "
    "over it. Clear the Device ID field here: this computer gets an id of its own"
)


def _post_list(
    site_url: str, token: str, device_id: str, items: list[str], revision: int
) -> int:
    """Upload the list; a refusal as stale names the site's revision, None if it holds
    no list of this device."""
    try:
        return upload_start_list(site_url, token, device_id, items, revision)
    except RevisionConflictError as refused:
        if refused.stored is None:
            refused.stored = fetch_start_list_revision(site_url, token, device_id)
        raise


class _Worker(QThread):
    """Sends one list off the window's thread: a link that takes a request and carries
    nothing holds it for ten seconds, and the desk goes on typing meanwhile.

    ``done`` (delivered on the window's thread) carries the worker itself, ``answer``
    how many riders the site stored, or the error.
    """

    done = Signal(object)

    def __init__(
        self, request: tuple[str, str, str, list[str], int], again: bool, before: int
    ) -> None:
        super().__init__()
        self.request = request
        self.sent_as = request[:3]  # the site, the token and the device id
        self.again = again  # sent at once after a refusal, the site's revision taken
        self.before = before  # the counter before this send
        self.answer: object = None

    def run(self) -> None:
        try:
            self.answer = _post_list(*self.request)
        except Exception as exc:  # said under the button, never raised in the thread
            self.answer = exc
        self.done.emit(self)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Start Protocol Maker")
        self.setWindowIcon(QIcon(str(Path(__file__).parent / "app.ico")))
        self._start_protocol_file: str = ""
        self._regexp_from: str = ""
        self._regexp_to: str = ""
        self._client_revision: int = 0
        self._auto_send_pending: bool = False
        self._sending: _Worker | None = None  # the send under way, one at a time
        self._sent: tuple[bool, str] = (True, "")  # how the last one ended
        # What the last send carried, if its answer was lost: the site may have it.
        self._unanswered: tuple[str, str, str, list[str]] | None = None
        # What the site has taken this list under since it was loaded.
        self._taken_as: tuple[str, str, str] | None = None
        self._typed_first_number: str = ""
        self._open_search = SearchIndex()
        self._save_as_search = SearchIndex()
        self._typed_delay: str = ""
        self._line_shift = (
            _NO_SHIFT  # the delay of the line in the form, not AutoShift's
        )
        self._auto_send_suspended: bool = False
        self._auto_send_timer = QTimer(self)
        self._auto_send_timer.setSingleShot(True)
        self._auto_send_timer.timeout.connect(self._on_auto_send_timeout)
        self._setup_ui()
        self._load_backup(str(app_path(_BACKUP_FOLDER, _BACKUP_FILENAME)))

    # ------------------------------------------------------------------
    # UI setup
    # ------------------------------------------------------------------

    def _setup_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(4, 4, 4, 4)
        root.setSpacing(4)

        # ---- LEFT PANEL: open (database) list ----
        left = QVBoxLayout()
        row = QHBoxLayout()
        self._btn_open_list = QPushButton("Open List")
        self._btn_open_list.clicked.connect(self._on_open_list)
        row.addWidget(self._btn_open_list)
        self._btn_search = QPushButton("Find")
        self._btn_search.clicked.connect(self._on_search_open)
        row.addWidget(self._btn_search)
        self._edit_search = QLineEdit()
        self._edit_search.setPlaceholderText("Search...")
        self._edit_search.returnPressed.connect(self._on_search_open)
        row.addWidget(self._edit_search)
        left.addLayout(row)

        self._list_open = QListWidget()
        self._list_open.setMinimumWidth(350)
        self._list_open.itemDoubleClicked.connect(self._on_edit_open)
        left.addWidget(self._list_open)

        # Which scripts the list actually holds -- the search transliterates between
        # them, and this is how a referee sees what it had to work with.
        self._lbl_open_scripts = QLabel()
        left.addWidget(self._lbl_open_scripts)

        row2 = QHBoxLayout()
        self._btn_edit_open = QPushButton("Edit ->")
        self._btn_edit_open.clicked.connect(self._on_edit_open)
        row2.addWidget(self._btn_edit_open)
        self._btn_to_protocol = QPushButton("Add ->")
        self._btn_to_protocol.clicked.connect(self._on_open_to_protocol)
        row2.addWidget(self._btn_to_protocol)
        self._btn_all_to_protocol = QPushButton("All ->")
        self._btn_all_to_protocol.clicked.connect(self._on_all_to_protocol)
        row2.addWidget(self._btn_all_to_protocol)
        self._btn_add_into_team = QPushButton("Join Team")
        self._btn_add_into_team.clicked.connect(self._on_add_into_team)
        row2.addWidget(self._btn_add_into_team)
        left.addLayout(row2)

        root.addLayout(left)

        # ---- CENTRE PANEL: entry form ----
        centre = QVBoxLayout()

        def _lbl_edit(label: str, default: str = "") -> tuple[QLabel, QLineEdit]:
            lbl = QLabel(label)
            edit = QLineEdit(default)
            return lbl, edit

        lbl, self._edit_number = _lbl_edit("Number:")
        self._edit_number.textEdited.connect(self._shift_by_number)
        centre.addWidget(lbl)
        centre.addWidget(self._edit_number)

        lbl, self._edit_name = _lbl_edit("Name:")
        centre.addWidget(lbl)
        centre.addWidget(self._edit_name)

        centre.addWidget(QLabel("Group:"))
        self._combo_group = QComboBox()
        self._combo_group.setEditable(False)
        self._combo_group.activated.connect(self._shift_by_number)
        centre.addWidget(self._combo_group)

        lbl, self._edit_yob = _lbl_edit("Year of birth:")
        centre.addWidget(lbl)
        centre.addWidget(self._edit_yob)

        lbl, self._edit_team = _lbl_edit("Team:")
        centre.addWidget(lbl)
        centre.addWidget(self._edit_team)

        lbl, self._edit_city = _lbl_edit("City:")
        centre.addWidget(lbl)
        centre.addWidget(self._edit_city)

        lbl, self._edit_comment = _lbl_edit("Comment:")
        centre.addWidget(lbl)
        centre.addWidget(self._edit_comment)

        # The site registrations this line belongs to (r<id>, comma-separated): filled
        # when a line comes from the site, kept through registration on the spot, and
        # cleared to unlink a line reused for somebody else.
        lbl, self._edit_refs = _lbl_edit("Site entry:")
        self._edit_refs.setToolTip(
            "Site registration of this rider, e.g. r1234; a team lists one per member."
        )
        centre.addWidget(lbl)
        centre.addWidget(self._edit_refs)

        # The rider's timing chips (field 11), read by the chronometers to turn a chip
        # read into this bib's crossing.
        lbl, self._edit_chips = _lbl_edit("Chips:")
        self._edit_chips.setToolTip(
            "Chip ids of this rider, separated by commas; a team lists each member's "
            "after a semicolon, in stage order."
        )
        # A desk reader types each id followed by Enter: make that a separator, or two
        # scans would merge into one id.
        self._edit_chips.returnPressed.connect(self._on_chips_return)
        # What the program last put in the field. QLineEdit's own "modified" flag tells
        # whether anything was typed (or scanned) since: setText() clears it.
        self._chips_filled = ""
        # Whether the field was last filled by "Add into team" (a team being built
        # here) rather than by opening a line.
        self._filled_by_add = False
        centre.addWidget(lbl)
        centre.addWidget(self._edit_chips)

        lbl, self._edit_time_shift = _lbl_edit("Time shift:", _NO_SHIFT)
        centre.addWidget(lbl)
        centre.addWidget(self._edit_time_shift)

        self._chk_stage = QCheckBox("Stage number:")
        self._edit_stage = QLineEdit("1")
        self._edit_stage.setReadOnly(True)
        self._chk_stage.toggled.connect(lambda v: self._edit_stage.setReadOnly(not v))
        centre.addWidget(self._chk_stage)
        centre.addWidget(self._edit_stage)

        self._btn_save = QPushButton("Add to protocol")
        self._btn_save.setFixedHeight(36)
        self._btn_save.clicked.connect(self._on_save_to_file)
        centre.addWidget(self._btn_save)

        self._btn_get_number = QPushButton("Get number")
        self._btn_get_number.clicked.connect(self._on_get_number)
        centre.addWidget(self._btn_get_number)

        lbl, self._edit_first_number = _lbl_edit("First number:")
        self._edit_first_number.textEdited.connect(self._remember_shift_inputs)
        centre.addWidget(lbl)
        centre.addWidget(self._edit_first_number)

        lbl, self._edit_delay = _lbl_edit("Delay per number (sec):")
        self._edit_delay.textEdited.connect(self._remember_shift_inputs)
        centre.addWidget(lbl)
        centre.addWidget(self._edit_delay)

        self._chk_auto_shift = QCheckBox("AutoShift")
        centre.addWidget(self._chk_auto_shift)

        self._btn_auto_shift = QPushButton("Calc time shift")
        self._btn_auto_shift.clicked.connect(self._on_auto_shift)
        centre.addWidget(self._btn_auto_shift)

        self._btn_clear_shift = QPushButton("Clear shift (0)")
        self._btn_clear_shift.clicked.connect(lambda: self._set_own_shift(_NO_SHIFT))
        centre.addWidget(self._btn_clear_shift)

        self._btn_current_time = QPushButton("Current time")
        self._btn_current_time.clicked.connect(self._on_current_time)
        centre.addWidget(self._btn_current_time)

        self._btn_parse_new = QPushButton("Parse new competitor")
        self._btn_parse_new.clicked.connect(self._on_parse_new_competitor)
        centre.addWidget(self._btn_parse_new)

        row_regexp = QHBoxLayout()
        self._btn_regexp_from = QPushButton("RegExp From")
        self._btn_regexp_from.clicked.connect(self._on_set_regexp_from)
        row_regexp.addWidget(self._btn_regexp_from)
        self._btn_regexp_to = QPushButton("RegExp To")
        self._btn_regexp_to.clicked.connect(self._on_set_regexp_to)
        row_regexp.addWidget(self._btn_regexp_to)
        centre.addLayout(row_regexp)

        centre.addStretch()
        root.addLayout(centre)

        # ---- RIGHT PANEL: groups + save-as list ----
        right = QVBoxLayout()

        # groups
        right.addWidget(QLabel("Groups (name#laps):"))
        self._list_groups = QListWidget()
        self._list_groups.setMaximumHeight(120)
        right.addWidget(self._list_groups)

        row3 = QHBoxLayout()
        self._edit_add_group = QLineEdit()
        self._edit_add_group.setPlaceholderText("Group name")
        row3.addWidget(self._edit_add_group)
        lbl_laps = QLabel("Laps:")
        row3.addWidget(lbl_laps)
        self._edit_add_laps = QLineEdit()
        self._edit_add_laps.setPlaceholderText("N")
        self._edit_add_laps.setFixedWidth(40)
        row3.addWidget(self._edit_add_laps)
        self._edit_numbers_range = QLineEdit()
        self._edit_numbers_range.setPlaceholderText("1-100")
        row3.addWidget(self._edit_numbers_range)
        self._btn_add_group = QPushButton("Add group")
        self._btn_add_group.clicked.connect(self._on_add_group)
        row3.addWidget(self._btn_add_group)
        self._btn_remove_group = QPushButton("Remove")
        self._btn_remove_group.clicked.connect(self._on_remove_group)
        row3.addWidget(self._btn_remove_group)
        right.addLayout(row3)
        self._chk_use_all = QCheckBox("Use all numbers")
        right.addWidget(self._chk_use_all)

        # save-as list
        row4 = QHBoxLayout()
        self._btn_search_save_as = QPushButton("Find")
        self._btn_search_save_as.clicked.connect(self._on_search_save_as)
        row4.addWidget(self._btn_search_save_as)
        self._edit_search_save_as = QLineEdit()
        self._edit_search_save_as.setPlaceholderText("Search in protocol...")
        self._edit_search_save_as.returnPressed.connect(self._on_search_save_as)
        row4.addWidget(self._edit_search_save_as)
        right.addLayout(row4)

        self._list_save_as = QListWidget()
        self._list_save_as.setMinimumWidth(350)
        self._list_save_as.itemDoubleClicked.connect(self._on_edit_save_as)
        right.addWidget(self._list_save_as)

        self._lbl_error = QLabel("DUPLICATE ID DETECTED!")
        self._lbl_error.setStyleSheet("color: red; font-weight: bold;")
        self._lbl_error.setVisible(False)
        right.addWidget(self._lbl_error)
        self._lbl_chip_error = QLabel("CHIP IDS NEED A FIX!")
        self._lbl_chip_error.setToolTip(
            "A protocol line has a chip field with a character outside plain ASCII, "
            "a relay rider with chips past the last stage, or a chip bound to two bibs."
        )
        self._lbl_chip_error.setStyleSheet("color: red; font-weight: bold;")
        self._lbl_chip_error.setVisible(False)
        right.addWidget(self._lbl_chip_error)

        row5 = QHBoxLayout()
        self._btn_edit_save_as = QPushButton("Edit")
        self._btn_edit_save_as.clicked.connect(self._on_edit_save_as)
        row5.addWidget(self._btn_edit_save_as)
        self._btn_delete = QPushButton("Delete")
        self._btn_delete.clicked.connect(self._on_delete)
        row5.addWidget(self._btn_delete)
        self._btn_check_doubles = QPushButton("Check IDs")
        self._btn_check_doubles.clicked.connect(self._on_check_doubles)
        row5.addWidget(self._btn_check_doubles)
        self._btn_check_names = QPushButton("Check names")
        self._btn_check_names.clicked.connect(self._on_check_names)
        row5.addWidget(self._btn_check_names)
        self._btn_check_mail = QPushButton("Check mail")
        self._btn_check_mail.clicked.connect(self._on_check_mail)
        row5.addWidget(self._btn_check_mail)
        right.addLayout(row5)

        row6 = QHBoxLayout()
        self._btn_save_start = QPushButton("Save start protocol")
        self._btn_save_start.clicked.connect(self._on_save_start)
        row6.addWidget(self._btn_save_start)
        self._btn_save_as_start = QPushButton("Save as...")
        self._btn_save_as_start.clicked.connect(self._on_save_as_start)
        row6.addWidget(self._btn_save_as_start)
        right.addLayout(row6)

        row_ftp = QHBoxLayout()
        row_ftp.addWidget(QLabel("FTP:"))
        self._edit_ftp_address = QLineEdit()
        self._edit_ftp_address.setPlaceholderText("ftp://host/path/#login#password")
        row_ftp.addWidget(self._edit_ftp_address)
        self._btn_upload = QPushButton("Upload")
        self._btn_upload.clicked.connect(self._on_upload)
        row_ftp.addWidget(self._btn_upload)
        right.addLayout(row_ftp)

        row_http_url = QHBoxLayout()
        row_http_url.addWidget(QLabel("Site URL:"))
        self._edit_http_site_url = QLineEdit()
        self._edit_http_site_url.setPlaceholderText("https://your-site.com")
        row_http_url.addWidget(self._edit_http_site_url)
        right.addLayout(row_http_url)

        row_http_token = QHBoxLayout()
        row_http_token.addWidget(QLabel("Token:"))
        self._edit_http_token = QLineEdit()
        self._edit_http_token.setPlaceholderText("upload token UUID")
        row_http_token.addWidget(self._edit_http_token)
        right.addLayout(row_http_token)

        row_device = QHBoxLayout()
        row_device.addWidget(QLabel("Device ID:"))
        self._edit_device_id = QLineEdit()
        self._edit_device_id.setPlaceholderText("auto-generated on first run")
        row_device.addWidget(self._edit_device_id)
        right.addLayout(row_device)

        row_http_btns = QHBoxLayout()
        self._btn_merge_from_site = QPushButton("Load from site (Merge)")
        self._btn_merge_from_site.clicked.connect(self._on_merge_from_site)
        row_http_btns.addWidget(self._btn_merge_from_site)
        self._btn_replace_from_site = QPushButton("Load from site (Replace)")
        self._btn_replace_from_site.clicked.connect(self._on_replace_from_site)
        row_http_btns.addWidget(self._btn_replace_from_site)
        right.addLayout(row_http_btns)

        row_send = QHBoxLayout()
        self._chk_auto_send = QCheckBox("Auto")
        self._chk_auto_send.setToolTip(
            "Upload the start list to the site after every change"
        )
        self._chk_auto_send.toggled.connect(self._on_auto_send_toggled)
        row_send.addWidget(self._chk_auto_send)
        self._btn_send_to_site = QPushButton("Send start list to site")
        self._btn_send_to_site.clicked.connect(self._on_send_to_site)
        # The button takes the rest of the row; the checkbox keeps only what it needs.
        row_send.addWidget(self._btn_send_to_site, 1)
        right.addLayout(row_send)
        # The status goes on its own line so a long message never squeezes the button.
        self._lbl_auto_send_status = QLabel("")
        # Wrapped: a backup's path in it must not widen the window past a laptop screen.
        self._lbl_auto_send_status.setWordWrap(True)
        right.addWidget(self._lbl_auto_send_status)

        row7 = QHBoxLayout()
        self._btn_backup = QPushButton("Backup")
        self._btn_backup.clicked.connect(self._on_backup)
        row7.addWidget(self._btn_backup)
        self._btn_load_backup = QPushButton("Load backup")
        self._btn_load_backup.clicked.connect(self._on_load_backup)
        row7.addWidget(self._btn_load_backup)
        self._btn_save_cfg = QPushButton("Save config")
        self._btn_save_cfg.clicked.connect(self._on_save_config)
        row7.addWidget(self._btn_save_cfg)
        right.addLayout(row7)

        root.addLayout(right)

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------

    def _open_items(self) -> list[str]:
        return [self._list_open.item(i).text() for i in range(self._list_open.count())]

    def _save_as_items(self) -> list[str]:
        return [
            self._list_save_as.item(i).text() for i in range(self._list_save_as.count())
        ]

    def _groups(self) -> list[str]:
        return [
            self._list_groups.item(i).text() for i in range(self._list_groups.count())
        ]

    def _numbers(self) -> list[str]:
        # numbers list is parallel to groups; stored as data role
        result = []
        for i in range(self._list_groups.count()):
            item = self._list_groups.item(i)
            result.append(item.data(Qt.ItemDataRole.UserRole) or "")
        return result

    def _refresh_duplicate_indicator(self) -> None:
        items = self._save_as_items()
        found, idx = check_duplicate_fields(items, 0, False)
        # One site registration on two protocol lines is as wrong as a repeated bib.
        ref_row = duplicate_ref_row(items)
        if ref_row >= 0:
            found, idx = True, (idx if idx >= 0 else ref_row)
        self._lbl_error.setVisible(found)
        if found and idx >= 0:
            self._list_save_as.setCurrentRow(idx)
        # Chip problems are named, not selected: they last until fixed, and moving the
        # selection on every save would make the next Delete remove another rider. A
        # chip under two bibs is one of them: the chronometers would leave both riders
        # untimed rather than guess.
        problem_row, twice_row = chip_rows(items)
        if problem_row >= 0:
            self._lbl_chip_error.setText(
                f"CHIP IDS NEED A FIX! (line {problem_row + 1})"
            )
        elif twice_row >= 0:
            self._lbl_chip_error.setText(
                f"ONE CHIP ON TWO BIBS! (line {twice_row + 1})"
            )
        self._lbl_chip_error.setVisible(problem_row >= 0 or twice_row >= 0)

    def _save_all_data(self) -> None:
        self._refresh_duplicate_indicator()
        unwritten = [
            problem
            for problem in (
                self._write_backup("temp", f"spm{int(time.time())}.txt"),
                self._write_backup("data", "spm_backup.txt"),
            )
            if problem
        ]
        if unwritten:
            QMessageBox.warning(self, "Save", "\n".join(unwritten))
        if self._start_protocol_file:
            self._on_save_start()  # what it could not write it says; the save goes on
        self._schedule_auto_send()

    def _write_backup(self, folder: str, filename: str) -> str:
        """Write the backup: "" once it is, else why not -- a full disk, or a folder
        the program may not write to, must not stop what comes after it."""
        path = app_path(folder, filename)
        try:
            save_backup(
                path=str(path),
                open_items=self._open_items(),
                save_items=self._save_as_items(),
                groups=self._groups(),
                numbers=self._numbers(),
                regexp_from=self._regexp_from,
                regexp_to=self._regexp_to,
                ftp_address=self._edit_ftp_address.text(),
                start_protocol_file=self._start_protocol_file,
                use_all_numbers=self._chk_use_all.isChecked(),
                auto_shift=self._chk_auto_shift.isChecked(),
                auto_send=self._chk_auto_send.isChecked(),
                # The widgets may be showing a group's override; what belongs to the
                # referee (and survives a restart) is what they typed themselves.
                first_number=self._typed_first_number,
                delay=self._typed_delay,
                http_site_url=self._edit_http_site_url.text(),
                http_token=self._edit_http_token.text(),
                device_id=self._edit_device_id.text().strip(),
                client_revision=self._client_revision,
            )
        except OSError as exc:
            return f'Cannot write the backup "{path}": {exc.strerror or exc}.'
        return ""

    def _parse_and_fill_form(
        self,
        line: str,
        number_override: str | None = None,
        keep_typed_chips: bool | None = None,
    ) -> str:
        """Fill the form from a line; returns the chip ids typed before it, if any.

        Typed means typed or scanned since the program last filled the field. With
        ``keep_typed_chips`` they are added to the line's own (a registration opened
        after its tag was scanned); with False they are replaced, and the caller says
        so; with None (a member being added to a team) nothing is reported.
        """
        d = parse_competitor_line(line)
        typed = self._typed_chips() if keep_typed_chips is not None else ""
        self._edit_number.setText(
            d["number"] if number_override is None else number_override
        )
        self._edit_name.setText(d["name"])
        group_with_laps = d["group"] + "#" + d["laps"] if d["laps"] else d["group"]
        idx = self._combo_group.findText(group_with_laps)
        if idx == -1:
            self._list_groups.addItem(group_with_laps)
            item = self._list_groups.item(self._list_groups.count() - 1)
            item.setData(Qt.ItemDataRole.UserRole, "1-10000")
            self._combo_group.addItem(group_with_laps)
            idx = self._combo_group.count() - 1
        self._combo_group.setCurrentIndex(idx)
        self._edit_yob.setText(d["year_of_birth"])
        self._edit_team.setText(d["team"])
        self._edit_city.setText(d["city"])
        self._edit_comment.setText(d["comment"])
        self._edit_refs.setText(d["refs"])
        own = d["chips"]
        # A tag of the rider's own, scanned before opening, is already on the line.
        typed = chips_added(own, typed)
        self._set_chips(
            ", ".join(c for c in (own, typed) if c) if keep_typed_chips else own
        )
        # Always restore the line's own shift first: AutoShift only overwrites it when
        # it can actually compute one, and without this the field would keep the
        # previously edited competitor's shift.
        self._line_shift = d["time_shift"] or _NO_SHIFT
        self._edit_time_shift.setText(self._line_shift)
        if self._chk_auto_shift.isChecked():
            # A line that already carries a number keeps it; re-running "Get number"
            # would hand an edited competitor a different bib.
            if not self._edit_number.text().strip():
                self._on_get_number()
            self._on_auto_shift()
        self._edit_stage.setText(d["stage"] or "1")
        return typed

    def _load_backup(self, path: str) -> None:
        # Whatever was queued belongs to the list being replaced (possibly another
        # competition, with its own token and revision), so drop it.
        self._settle_sending()
        self._auto_send_timer.stop()
        self._auto_send_pending = False
        self._lbl_auto_send_status.setText("")  # it described the previous list
        self._auto_send_suspended = True
        try:
            self._fill_from_backup(load_backup(path))
        finally:
            self._auto_send_suspended = False

    def _fill_from_backup(self, data: dict) -> None:
        self._list_open.clear()
        self._list_open.addItems(data["open_items"])
        self._update_open_scripts()
        self._list_save_as.clear()
        self._list_save_as.addItems(data["save_items"])
        self._list_groups.clear()
        self._combo_group.clear()
        for grp, num in zip(data["groups"], data["numbers"], strict=False):
            self._list_groups.addItem(grp)
            item = self._list_groups.item(self._list_groups.count() - 1)
            item.setData(Qt.ItemDataRole.UserRole, num)
            self._combo_group.addItem(grp)
        self._regexp_from = data["regexp_from"]
        self._regexp_to = data["regexp_to"]
        self._edit_ftp_address.setText(data["ftp_address"])
        self._edit_http_site_url.setText(data["http_site_url"])
        self._edit_http_token.setText(data["http_token"])
        # A stable per-machine id, generated once and persisted so the site can tell
        # referees' uploads apart (re-posting the same id overwrites that device).
        self._edit_device_id.setText(data.get("device_id") or uuid.uuid4().hex)
        self._client_revision = data.get("client_revision", 0)
        self._taken_as = None  # a list just loaded may stand behind the site's
        self._unanswered = None  # nor is it the list tried last, whatever it holds
        self._start_protocol_file = portable_path(data["start_protocol_file"])
        self._chk_use_all.setChecked(data["use_all_numbers"])
        self._chk_auto_shift.setChecked(data["auto_shift"])
        self._chk_auto_send.setChecked(data.get("auto_send", False))
        self._edit_first_number.setText(data.get("first_number", ""))
        self._edit_delay.setText(data.get("delay", ""))
        self._remember_shift_inputs()
        self._refresh_duplicate_indicator()

    # ------------------------------------------------------------------
    # slots
    # ------------------------------------------------------------------

    def _on_open_list(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Open competitors list")
        if not path:
            return
        p = Path(path)
        for enc in ("utf-8", "cp1251", "latin-1"):
            try:
                lines = [
                    ln for ln in p.read_text(encoding=enc).splitlines() if ln.strip()
                ]
                break
            except UnicodeDecodeError:
                continue
        else:
            lines = []
        self._list_open.clear()
        self._list_open.addItems(lines)
        self._update_open_scripts()
        self._btn_search.setText(f"Find ({len(lines)})")
        # A file prepared elsewhere bypasses the form's check; "to protocol" copies
        # lines as they are, so say now which chips would never match a reader. The
        # form writes ASCII only, and readers drop anything else (a lost full-width
        # comma joins two ids).
        foreign = [
            ln
            for ln in lines
            if has_chips_field(ln) and not get_field(ln, CHIPS_FIELD).isascii()
        ]
        if foreign:
            QMessageBox.warning(
                self,
                "Chip ids",
                f"{len(foreign)} line(s) have chip ids with a character outside plain "
                "ASCII -- a Cyrillic or full-width letter, a full-width comma, a "
                "non-breaking space -- which readers drop. Open each one and fix its "
                "chips before the start:\n\n"
                + "\n".join(foreign[:10])
                + ("\n..." if len(foreign) > 10 else ""),
            )

    def _on_search_open(self) -> None:
        # The search itself refreshes the index; showing the scripts afterwards reads
        # what it found rather than walking the list a second time.
        self._find_next(self._list_open, self._edit_search.text(), self._open_search)
        self._show_open_scripts()

    def _on_search_save_as(self) -> None:
        self._find_next(
            self._list_save_as,
            self._edit_search_save_as.text(),
            self._save_as_search,
        )

    def _find_next(self, widget: QListWidget, query: str, index: SearchIndex) -> None:
        """Select the next line matching query, wrapping around, as before.

        Only the test for a match changed: a line counts when the query appears in it
        as typed, or in either transliteration (see app.search), so a rider entered as
        "Denis Chernykh" is found by a Cyrillic fragment and the other way round.
        """
        if not query:
            return
        count = widget.count()
        if count == 0:
            QMessageBox.information(self, "Search", "No matches found.")
            return
        # Indexing the list is what costs; refresh() re-reduces it only when the list
        # itself changed, so repeated searches walk the forms built once.
        index.refresh([widget.item(row).text() for row in range(count)])
        forms = search_forms(query)
        chip = chip_query(query)
        start = widget.currentRow() + 1
        for offset in range(count):
            idx = (start + offset) % count
            if index.matches(idx, forms, chip):
                widget.setCurrentRow(idx)
                return
        QMessageBox.information(self, "Search", "No matches found.")

    def _update_open_scripts(self) -> None:
        """Index the pre-registration list, when it changed, and show its scripts."""
        self._open_search.refresh(self._open_items())
        self._show_open_scripts()

    def _show_open_scripts(self) -> None:
        """Put what the index already knows on the debug line."""
        names = ", ".join(self._open_search.scripts)
        self._lbl_open_scripts.setText(f"Scripts in list: {names or '-'}")

    def _typed_chips(self) -> str:
        """What was typed or scanned into the chip field since the program filled it."""
        if not self._edit_chips.isModified():
            return ""
        return chips_added(self._chips_filled, self._edit_chips.text())

    def _set_chips(
        self, text: str, still_typed: bool = False, by_add: bool = False
    ) -> None:
        """Put chips in the field from the program, ready for the next scan.

        Non-empty text ends with a separator, so a tag scanned next becomes an id of
        its own instead of sticking to the last one. What is there now is what the
        program put, so nothing in it counts as typed -- unless ``still_typed``: the
        cleaned ids shown before a Save are still the registrar's.
        """
        if text.strip() and text.rstrip()[-1] not in ",;":
            text = text.rstrip() + ", "
        self._edit_chips.setText(text)
        if still_typed:
            self._edit_chips.setModified(True)
        else:
            self._chips_filled = text
            self._filled_by_add = by_add

    def _on_edit_open(self) -> None:
        if not self._list_open.currentItem():
            return
        self._open_registration(self._list_open.currentItem().text())

    def _open_registration(self, line: str) -> None:
        """Open a rider being registered. A tag scanned before the rider was picked is
        kept with the line's chips, and said aloud, so chips meant for someone else
        do not travel unnoticed. A relay's line cannot tell which member a scan is,
        so there the ids are only named, for the registrar to place."""
        stage = parse_competitor_line(line)["stage"].strip()
        relay = stage.isdecimal() and int(stage) > 1
        typed = self._parse_and_fill_form(line, keep_typed_chips=not relay)
        if not typed:
            return
        QMessageBox.information(
            self,
            "Chip ids",
            (
                f"This line is a relay of {stage} stages, so the chip ids typed before "
                "opening it were not added. Put them at the right rider (riders are "
                "separated by semicolons, in stage order):\n\n" + typed
            )
            if relay
            else "The chip ids typed before opening this rider were kept:\n\n"
            + typed
            + "\n\nClear them if they belong to someone else.",
        )

    def _on_open_to_protocol(self) -> None:
        if self._list_open.currentItem():
            self._list_save_as.addItem(self._list_open.currentItem().text())
            self._save_all_data()

    def _on_all_to_protocol(self) -> None:
        reply = QMessageBox.question(self, "Warning", "Are you sure?")
        if reply != QMessageBox.StandardButton.Yes:
            return
        for i in range(self._list_open.count()):
            self._list_save_as.addItem(self._list_open.item(i).text())
        self._save_all_data()

    def _on_add_group(self) -> None:
        name = self._edit_add_group.text().strip()
        laps = self._edit_add_laps.text().strip()
        numbers_range = self._edit_numbers_range.text().strip() or "1-200"
        if not name or not laps:
            return
        group_text = f"{name}#{laps}"
        self._list_groups.addItem(group_text)
        item = self._list_groups.item(self._list_groups.count() - 1)
        item.setData(Qt.ItemDataRole.UserRole, numbers_range)
        self._combo_group.addItem(group_text)
        self._edit_add_group.clear()
        self._edit_add_laps.clear()

    def _on_remove_group(self) -> None:
        row = self._list_groups.currentRow()
        if row < 0:
            return
        grp = self._list_groups.item(row).text()
        self._list_groups.takeItem(row)
        idx = self._combo_group.findText(grp)
        if idx >= 0:
            self._combo_group.removeItem(idx)

    def _on_save_to_file(self) -> None:
        number = self._edit_number.text().strip()
        name = self._edit_name.text().strip()
        group_text = self._combo_group.currentText().strip()
        if not number or not name or not group_text:
            return
        # Dropping a Cyrillic look-alike would save an id that matches no chip: stop
        # here, with everything still typed, so the desk fixes the keyboard layout.
        foreign = foreign_chip_tokens(self._edit_chips.text())
        if foreign:
            QMessageBox.warning(
                self,
                "Chip ids",
                "These chip ids hold a character that is not Latin (another keyboard "
                "layout?):\n\n"
                + "\n".join(map(describe_foreign_chip, foreign))
                + "\n\nNothing was saved.",
            )
            return
        cleaned = cleaned_chip_text(self._edit_chips.text())
        if cleaned is not None:
            self._set_chips(cleaned, still_typed=True)
            riders = cleaned.split("; ")
            shown = (
                cleaned
                if len(riders) == 1
                else "\n".join(
                    f"Rider {i}: {r or '(no chips)'}" for i, r in enumerate(riders, 1)
                )
            )
            QMessageBox.information(
                self,
                "Chip ids",
                "Spaces, punctuation or repeats were removed from the chip ids. Check "
                "that each id below is one chip, and each rider has their own -- "
                "separate chips with commas -- and press Save again:\n\n" + shown,
            )
            return
        line = build_competitor_line(
            number=number,
            name=name,
            group_with_laps=group_text,
            stage=self._edit_stage.text().strip() or "1",
            year_of_birth=self._edit_yob.text().strip(),
            team=self._edit_team.text().strip(),
            city=self._edit_city.text().strip(),
            comment=self._edit_comment.text().strip(),
            time_shift=self._edit_time_shift.text().strip() or _NO_SHIFT,
            refs=self._edit_refs.text(),
            chips=self._edit_chips.text(),
        )
        self._list_save_as.addItem(line)
        self._edit_name.clear()
        self._edit_number.clear()
        self._edit_time_shift.setText(_NO_SHIFT)  # the line's, not the next one's
        self._line_shift = _NO_SHIFT
        self._edit_refs.clear()
        self._set_chips("")
        self._save_all_data()

    def _on_chips_return(self) -> None:
        # At the cursor: a reader that scans into the middle ends its id there.
        edit = self._edit_chips
        before = edit.text()[: edit.cursorPosition()].rstrip()
        if before and before[-1] not in ",;":
            edit.insert(", ")

    def _on_get_number(self) -> None:
        idx = self._list_groups.findItems(
            self._combo_group.currentText(), Qt.MatchFlag.MatchExactly
        )
        group_index = self._list_groups.row(idx[0]) if idx else -1
        result = get_next_number(
            group_index=group_index,
            open_items=self._open_items(),
            save_as_items=self._save_as_items(),
            numbers_items=self._numbers(),
            use_all_numbers=self._chk_use_all.isChecked(),
        )
        if result is None:
            QMessageBox.information(self, "Get number", "No free numbers.")
        else:
            self._edit_number.setText(result)
            self._shift_by_number()

    def _shift_by_number(self) -> None:
        """With AutoShift on the delay goes by the number, but for one typed by hand: a
        late rider's own."""
        if (
            self._chk_auto_shift.isChecked()
            and self._combo_group.currentText()
            and not self._edit_time_shift.isModified()
        ):
            # A group that gives no delay must not leave the former group's.
            self._edit_time_shift.setText(self._line_shift)
            self._on_auto_shift()

    def _on_auto_shift(self) -> None:
        if self._chk_auto_shift.isChecked():
            idx = self._list_groups.findItems(
                self._combo_group.currentText(), Qt.MatchFlag.MatchExactly
            )
            if not idx:
                QMessageBox.information(self, "AutoShift", "Please select a group.")
                return
            row = self._list_groups.row(idx[0])
            numbers_str = self._numbers()[row] if row < len(self._numbers()) else ""
            # A group range may carry its own "range#first#delay" override. Without
            # one the referee's own values come back -- including after a group that
            # did have an override, whose numbers would otherwise silently stay in
            # the form and shift the next group by the wrong amount.
            parts = numbers_str.split("#")
            first_override = parts[1].strip() if len(parts) > 1 else ""
            delay_override = parts[2].strip() if len(parts) > 2 else ""
            self._edit_first_number.setText(first_override or self._typed_first_number)
            self._edit_delay.setText(delay_override or self._typed_delay)
        result = auto_shift_time(
            self._edit_number.text(),
            self._edit_first_number.text(),
            self._edit_delay.text(),
        )
        if result is not None:
            self._edit_time_shift.setText(result)

    def _remember_shift_inputs(self, _text: str = "") -> None:
        """Track what the referee typed, so a group override can be undone later."""
        self._typed_first_number = self._edit_first_number.text()
        self._typed_delay = self._edit_delay.text()

    def _on_current_time(self) -> None:
        self._set_own_shift(get_time_from_seconds(current_local_seconds()))

    def _set_own_shift(self, shift: str) -> None:
        self._edit_time_shift.setText(shift)
        self._edit_time_shift.setModified(True)  # as typed by hand

    def _text_area_dialog(self, title: str, initial_text: str = "") -> tuple[bool, str]:
        """Modal dialog with a multi-line text area. Returns (accepted, text)."""
        dlg = QDialog(self)
        dlg.setWindowTitle(title)
        dlg.resize(560, 360)
        layout = QVBoxLayout(dlg)
        text_edit = QTextEdit()
        text_edit.setPlainText(initial_text)
        layout.addWidget(text_edit)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        layout.addWidget(buttons)
        accepted = dlg.exec() == QDialog.DialogCode.Accepted
        return accepted, text_edit.toPlainText()

    def _on_parse_new_competitor(self) -> None:
        accepted, text = self._text_area_dialog("Registration Form")
        if not accepted or not text.strip():
            return
        line = text.strip()
        if self._regexp_from:
            try:
                # Convert .NET-style backreferences ($1, $2) to Python (\1, \2)
                py_to = re.sub(r"\$(\d+)", r"\\\1", self._regexp_to)
                line = re.sub(self._regexp_from, py_to, line)
            except re.error:
                pass
        self._open_registration(line)
        self._on_get_number()

    def _on_set_regexp_from(self) -> None:
        accepted, text = self._text_area_dialog('"RegExp From" Form', self._regexp_from)
        if accepted:
            self._regexp_from = text

    def _on_set_regexp_to(self) -> None:
        accepted, text = self._text_area_dialog('"RegExp To" Form', self._regexp_to)
        if accepted:
            self._regexp_to = text

    def _on_edit_save_as(self) -> None:
        if self._list_save_as.currentItem():
            # A correction shows the saved line as it is; typed ids are dropped, aloud.
            typed = self._parse_and_fill_form(
                self._list_save_as.currentItem().text(), keep_typed_chips=False
            )
            if typed:
                QMessageBox.information(
                    self,
                    "Chip ids",
                    "This line was opened for a correction, so the chip ids typed "
                    "before were not added to it:\n\n" + typed,
                )
        self._save_all_data()

    def _on_delete(self) -> None:
        row = self._list_save_as.currentRow()
        if row >= 0:
            self._list_save_as.takeItem(row)
        self._save_all_data()

    def _on_check_doubles(self) -> None:
        self._refresh_duplicate_indicator()

    def _on_check_names(self) -> None:
        found, idx = check_duplicate_fields(self._save_as_items(), 1, False)
        self._lbl_error.setVisible(found)
        if found and idx >= 0:
            self._list_save_as.setCurrentRow(idx)

    def _on_check_mail(self) -> None:
        found, idx = check_duplicate_fields(self._save_as_items(), 8, True)
        self._lbl_error.setVisible(found)
        if found and idx >= 0:
            self._list_save_as.setCurrentRow(idx)

    def _on_upload(self) -> None:
        # A file that could not be written now is an old one: never send it.
        if not self._on_save_start():
            return
        ftp_address = self._edit_ftp_address.text().strip()
        if not ftp_address:
            QMessageBox.warning(self, "Upload", "FTP address is not set.")
            return
        parts = ftp_address.split("#")
        if len(parts) < 3:
            QMessageBox.warning(
                self,
                "Upload",
                "FTP address format: ftp://host/path/#login#password",
            )
            return
        ftp_url, login, password = parts[0], parts[1], parts[2]
        filename = Path(self._start_protocol_file).name
        try:
            parsed = urlparse(ftp_url)
            host = parsed.hostname or ftp_url
            remote_dir = parsed.path or "/"
            with ftplib.FTP() as ftp:  # noqa: S321
                ftp.connect(host, parsed.port or ftplib.FTP_PORT, timeout=10)
                ftp.login(login, password)
                ftp.cwd(remote_dir)
                with app_path(self._start_protocol_file).open("rb") as f:
                    ftp.storbinary(f"STOR {filename}", f)
        except Exception as exc:
            QMessageBox.warning(self, "Upload", f"Exception during file upload: {exc}")

    def _on_save_start(self) -> bool:
        """Write the start protocol file; False -- the referee told why -- if not."""
        if not self._start_protocol_file:
            QMessageBox.warning(
                self, "Save", 'File with start protocol not selected. Click "Save as"'
            )
            return False
        try:
            write_start_protocol(self._start_protocol_file, self._save_as_items())
        except FileNotFoundError:
            QMessageBox.warning(
                self,
                "Save",
                f'Cannot save: directory for "{self._start_protocol_file}"'
                ' does not exist.\nUse "Save as" to choose a new location.',
            )
            return False
        except OSError as exc:
            # Read-only, or held open by another program (Excel on Windows).
            QMessageBox.warning(
                self,
                "Save",
                f'Cannot save "{self._start_protocol_file}": {exc.strerror or exc}.\n'
                'Close the program holding it or choose another file with "Save as".',
            )
            return False
        return True

    def _on_save_as_start(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Save start protocol")
        if path:
            self._start_protocol_file = portable_path(path)
            self._on_save_start()

    def _on_backup(self) -> None:
        ts = int(time.time())
        if unwritten := self._write_backup("temp", f"spm{ts}.txt"):
            QMessageBox.warning(self, "Backup", unwritten)

    def _on_load_backup(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Load backup")
        if path:
            self._regexp_from = ""
            self._regexp_to = ""
            self._load_backup(path)

    def _on_save_config(self) -> None:
        if unwritten := self._write_backup(_BACKUP_FOLDER, _BACKUP_FILENAME):
            QMessageBox.warning(self, "Save config", unwritten)
        # Saved settings may be the site credentials an earlier edit was waiting for.
        self._schedule_auto_send()

    def _fill_member(self, line: str, team_number: str, team_size: int) -> None:
        """Fill the form from a team's next member: the team's bib stays, and its delay
        unless AutoShift gives it by the bib; the first member brings the delay."""
        shift, typed = self._edit_time_shift.text(), self._edit_time_shift.isModified()
        self._parse_and_fill_form(line, team_number or None)
        if typed or (team_size and not self._chk_auto_shift.isChecked()):
            self._line_shift = shift
            self._edit_time_shift.setText(shift)
            self._edit_time_shift.setModified(typed)

    def _on_add_into_team(self) -> None:
        if not self._list_open.currentItem():
            return
        saved_name = self._edit_name.text()
        saved_yob = self._edit_yob.text()
        saved_city = self._edit_city.text()
        saved_team = self._edit_team.text()
        saved_refs = split_refs(self._edit_refs.text())
        member_line = self._list_open.currentItem().text()
        # Members are joined below as "A / B", a relay from the site as "A<BR>B" (any
        # case, as the site reads it); a name left empty does not count.
        team_size = sum(
            1
            for n in re.split(r" / |<br>", saved_name, flags=re.IGNORECASE)
            if n.strip()
        )
        # The stage count belongs to the team, and a relay's chips bind by it; the
        # member's own line (from the site: "1") must not reset it. With no team in
        # the form yet, the stage left there is the last saved line's, not this one's.
        saved_stage = self._edit_stage.text() if team_size else None
        saved_chips = self._edit_chips.text()
        # Ids typed since the form filled the field go to the member added last: the
        # desk scans each member after adding them. A semicolon the registrar typed
        # places them by hand, and that stays as it is. The owner is unclear when the
        # last member already had chips (an extra chip, or the incoming member's
        # scanned early) or the team was opened rather than built here; then the
        # registrar is told where they went.
        typed = self._typed_chips()
        by_hand = saved_chips.count(";") > self._chips_filled.count(";")
        unclear = False
        if typed and not by_hand:
            saved_chips = place_typed_chips(saved_chips, typed, team_size)
            unclear = rider_had_chips(self._chips_filled, max(team_size - 1, 0)) or (
                not self._filled_by_add and team_size >= 2
            )
        # Adding a member must not issue a different bib to a team already numbered.
        self._fill_member(member_line, self._edit_number.text().strip(), team_size)
        self._edit_refs.setText(
            join_refs(
                list(dict.fromkeys(saved_refs + split_refs(self._edit_refs.text())))
            )
        )
        self._set_chips(
            merge_chip_text(saved_chips, self._edit_chips.text(), team_size),
            by_add=True,
        )
        if saved_stage is not None:
            self._edit_stage.setText(saved_stage)
        self._edit_name.setText(saved_name + " / " + self._edit_name.text())
        self._edit_yob.setText(saved_yob + " / " + self._edit_yob.text())
        if self._edit_team.text() != saved_team:
            if not self._edit_team.text():
                self._edit_team.setText(saved_team)
            elif saved_team:
                self._edit_team.setText(saved_team + " / " + self._edit_team.text())
        if self._edit_city.text() != saved_city:
            self._edit_city.setText(saved_city + " / " + self._edit_city.text())
        if unclear:
            QMessageBox.information(
                self,
                "Chip ids",
                "These chip ids, typed before adding "
                + (parse_competitor_line(member_line)["name"] or "the member")
                + ", went to the member added before them:\n\n"
                + typed
                + "\n\nIf they are the new member's, move them after the last "
                "semicolon.",
            )

    def _fetch_site_payload(self) -> dict | None:
        """Fetch the participants payload from the site (participants + categories).

        Returns the parsed dict, or ``None`` after showing a popup when the URL/token
        are missing or the request fails (no data is changed in that case).
        """
        site_url = self._edit_http_site_url.text().strip()
        token = self._edit_http_token.text().strip()
        if not site_url or not token:
            QMessageBox.warning(
                self, "Load from site", "Site URL and Token must be set."
            )
            return None
        try:
            return fetch_participants(site_url, token)
        except ValueError as exc:
            QMessageBox.warning(self, "Load from site", str(exc))
            return None

    @staticmethod
    def _payload_to_open_lines(data: dict) -> list[str]:
        categories = data.get("categories", [])
        require_payment = bool(data.get("require_payment", False))
        return [
            participant_to_open_line(p, categories, require_payment)
            for p in data.get("participants", [])
        ]

    def _add_group_row(
        self, group_text: str, numbers_range: str = DEFAULT_NUMBER_RANGE
    ) -> None:
        """Append a group (with its number range) to the list and the combo box."""
        self._list_groups.addItem(group_text)
        item = self._list_groups.item(self._list_groups.count() - 1)
        item.setData(Qt.ItemDataRole.UserRole, numbers_range)
        if self._combo_group.findText(group_text) == -1:
            self._combo_group.addItem(group_text)

    def _merge_groups_from_payload(self, data: dict, moved: dict[str, str]) -> int:
        """Add site groups not already present; returns how many were added.

        A group already in the list keeps its place but takes the site's bib range,
        because the organizer may have moved or widened it since the last download;
        its local AutoShift override survives (see ``merge_number_range``), also where
        the site gave the group other laps, or another name with the same numbers, which
        makes it another row. A group without numbers on the site is told by its waiting
        riders: ``moved`` is the name their group had before, by the name it has now.
        """
        rows = categories_to_group_rows(data.get("categories", []), default_range="")
        site_ranges = dict(rows)
        # Nothing stops the same group text appearing twice, and lookups elsewhere
        # resolve it with findItems(...)[0], so refresh every matching row rather than
        # one of them -- otherwise the row actually used can keep the stale range.
        present = set()
        gone: dict[tuple[str, str], str] = {}  # rows the site no longer names: the last
        for i in range(self._list_groups.count()):
            item = self._list_groups.item(i)
            local_range = item.data(Qt.ItemDataRole.UserRole) or ""
            present.add(item.text())
            site_range = site_ranges.get(item.text())
            if site_range is None:
                gone["name", get_field(item.text(), 0)] = local_range
                gone["numbers", get_field(local_range, 0)] = local_range
                continue
            item.setData(
                Qt.ItemDataRole.UserRole,
                merge_number_range(site_range, local_range) or DEFAULT_NUMBER_RANGE,
            )
        added = 0
        for group_text, site_range in rows:
            if group_text not in present:
                present.add(group_text)
                name = get_field(group_text, 0)
                same = (
                    ("numbers", site_range)
                    if site_range
                    else ("name", moved.get(name, ""))
                )
                local_range = gone.get(("name", name)) or gone.get(same, "")
                merged = merge_number_range(site_range, local_range)
                self._add_group_row(group_text, merged or DEFAULT_NUMBER_RANGE)
                added += 1
        return added

    def _replace_groups_from_payload(self, data: dict) -> int:
        """Replace the groups list with the site's groups.

        Every group takes the site's bib range, keeping only its local AutoShift
        override (see ``merge_number_range``). Called only with a successfully fetched
        payload, so an empty ``categories`` legitimately clears the groups (a network
        or JSON error never reaches here -- ``_fetch_site_payload`` returns ``None``).
        """
        incoming = categories_to_group_rows(
            data.get("categories", []), default_range=""
        )
        preserved: dict[str, str] = {}
        for i in range(self._list_groups.count()):
            item = self._list_groups.item(i)
            # First row wins, matching how findItems(...)[0] resolves a duplicate.
            preserved.setdefault(item.text(), item.data(Qt.ItemDataRole.UserRole) or "")
        self._list_groups.clear()
        self._combo_group.clear()
        for group_text, site_range in incoming:
            local_range = preserved.get(group_text, "")
            self._add_group_row(
                group_text,
                merge_number_range(site_range, local_range) or DEFAULT_NUMBER_RANGE,
            )
        return len(incoming)

    def _on_merge_from_site(self) -> None:
        data = self._fetch_site_payload()
        if data is None:
            return
        lines = self._payload_to_open_lines(data)
        before = self._open_items()
        merged, added, ambiguous = merge_open_lines(before, lines)
        updated = sum(a != b for a, b in zip(before, merged, strict=False))
        self._list_open.clear()
        self._list_open.addItems(merged)
        # Field 2 of a line is its group's name.
        moved = {
            get_field(new, 2): get_field(old, 2)
            for old, new in zip(before, merged, strict=False)
        }
        added_groups = self._merge_groups_from_payload(data, moved)
        self._update_open_scripts()
        self._save_all_data()
        note = (
            f" {ambiguous} of the new ones match more than one unlinked line by name;"
            " check them by hand."
            if ambiguous
            else ""
        )
        QMessageBox.information(
            self,
            "Load from site",
            f"Added {added} new participant(s) and {added_groups} new group(s), "
            f"updated {updated} participant(s) of the open list."
            f"{note}{self._laps_note(data)}",
        )

    def _laps_note(self, data: dict) -> str:
        """What a load leaves as it was and the referee has to see: groups whose riders
        in the start protocol have other laps than the site."""
        rows = categories_to_group_rows(data.get("categories", []))
        other = other_laps([text for text, _range in rows], self._save_as_items())
        return "\n\nOther laps than on the site:\n" + "\n".join(other) if other else ""

    def _on_replace_from_site(self) -> None:
        data = self._fetch_site_payload()
        if data is None:
            return
        lines = self._payload_to_open_lines(data)
        # Groups are returned by the site independently of registrations, so sync them
        # even with no participants yet (e.g. preparing an empty start before sign-ups).
        group_count = self._replace_groups_from_payload(data)
        if not lines:
            self._save_all_data()
            QMessageBox.information(
                self,
                "Load from site",
                "No participants returned; participant list unchanged. "
                f"Loaded {group_count} group(s).{self._laps_note(data)}",
            )
            return
        self._list_open.clear()
        self._list_open.addItems(lines)
        self._update_open_scripts()
        self._save_all_data()
        QMessageBox.information(
            self,
            "Load from site",
            f"Loaded {len(lines)} participant(s) and {group_count} group(s)."
            f"{self._laps_note(data)}",
        )

    def _upload_to_site(self) -> tuple[bool, str]:
        """Upload the save list (right list) to the site for this device and wait for
        the answer: the button's press, and what is owed when the window closes.

        Returns (succeeded, message).
        """
        self._settle_sending()
        self._send_list()
        self._settle_sending()
        return self._sent

    def _send_list(self, again: bool = False) -> None:
        """Start sending the save list; ``_on_sent`` takes the answer."""
        self._auto_send_timer.stop()
        self._auto_send_pending = False  # an edit made from here on is owed anew
        site_url = self._edit_http_site_url.text().strip()
        token = self._edit_http_token.text().strip()
        device_id = self._edit_device_id.text().strip()
        if not site_url or not token:
            self._report_sent(False, "Site URL and Token must be set")
            return
        if not device_id:
            device_id = uuid.uuid4().hex
            self._edit_device_id.setText(device_id)
        # Bump the per-device counter on every send so the server can order uploads and
        # reject a delayed/reordered one; persist it (with the list) before sending. The
        # same list tried again keeps its revision, as the site takes it: raised try by
        # try the counter would pass the list of another computer with this device id.
        items, before = self._save_as_items(), self._client_revision
        if (site_url, token, device_id, items) != self._unanswered:
            self._client_revision += 1
        # Persist the device id, the counter and the current list -- but only that:
        # a full save would also re-run the duplicate check, which moves the selection
        # in the protocol list, and this can fire two seconds after the last edit.
        # Never sent unsaved: the backup, not the site, is the record of the list.
        if unwritten := self._write_backup(_BACKUP_FOLDER, _BACKUP_FILENAME):
            self._client_revision = before
            self._report_sent(False, unwritten)
            return
        self._sending = _Worker(
            (site_url, token, device_id, items, self._client_revision), again, before
        )
        self._sending.done.connect(self._on_sent)
        self._sending.start()

    def _on_sent(self, worker: _Worker) -> None:
        if worker is not self._sending:
            return  # its answer was waited for, and taken then
        worker.wait()  # it has answered; destroyed before its thread ends it aborts
        self._sending = None
        answer = worker.answer
        if isinstance(answer, RevisionConflictError) and not worker.again:
            if worker.sent_as == self._taken_as:
                # The newer list is another computer's: the counter stays put.
                self._client_revision = worker.before
                self._report_sent(False, _SAME_DEVICE_ID)
                return
            if answer.stored is not None:
                # The site holds this device's list at a revision the counter has not
                # passed (a backup loaded): take the site's and send this list at once,
                # rather than be refused on every retry until the counter catches up.
                self._client_revision = max(self._client_revision, answer.stored)
                self._unanswered = None
                self._taken_as = worker.sent_as
                self._send_list(again=True)
                return
        if isinstance(answer, NotSentError):
            self._client_revision = worker.before
        elif not isinstance(answer, RevisionConflictError):
            lost = isinstance(answer, Exception)
            self._unanswered = worker.request[:4] if lost else None
        if isinstance(answer, Exception):
            self._report_sent(False, str(answer))
        else:
            self._taken_as = worker.sent_as
            self._report_sent(True, f"Sent {answer} competitor(s)")

    def _settle_sending(self) -> None:
        """Wait for the send under way and take its answer: two at once could reach the
        site in the wrong order."""
        while self._sending is not None:
            self._sending.wait()
            self._on_sent(self._sending)

    def _report_sent(self, ok: bool, message: str) -> None:
        self._sent = ok, message
        if not ok:
            self._auto_send_pending = True
            self._retry_auto_send_later()
        self._report_auto_send(ok, message)

    def _on_send_to_site(self) -> None:
        """Upload the current save list on demand (the button)."""
        ok, message = self._upload_to_site()
        if ok:
            QMessageBox.information(self, "Send to site", message)
        else:
            QMessageBox.warning(self, "Send to site", message)

    # ------------------------------------------------------------------
    # auto send
    # ------------------------------------------------------------------

    def _schedule_auto_send(self) -> None:
        """Queue a debounced upload of the current list when auto mode is on."""
        if self._auto_send_suspended or not self._chk_auto_send.isChecked():
            return
        # Record the debt before checking the settings: an edit made while the site is
        # not configured yet is still owed to it once the URL and token are filled in.
        self._auto_send_pending = True
        site_url = self._edit_http_site_url.text().strip()
        token = self._edit_http_token.text().strip()
        if not site_url or not token:
            self._lbl_auto_send_status.setText("auto: set Site URL and Token")
            return
        # Restarting the timer coalesces a burst of edits into a single upload.
        self._auto_send_timer.start(_AUTO_SEND_DELAY_MS)

    def _on_auto_send_toggled(self, checked: bool) -> None:
        if checked:
            # Turning auto on means "make the site match what I have".
            self._schedule_auto_send()
        else:
            self._auto_send_timer.stop()
            self._auto_send_pending = False
            self._lbl_auto_send_status.setText("")

    def _on_auto_send_timeout(self) -> None:
        self._auto_send_timer.stop()
        if not self._auto_send_pending or not self._chk_auto_send.isChecked():
            return
        if self._sending is not None:  # one at a time: this one waits for it
            self._auto_send_timer.start(_AUTO_SEND_DELAY_MS)
            return
        self._send_list()

    def _retry_auto_send_later(self) -> None:
        """Re-arm after a failed upload; an edit may never come to trigger one."""
        if self._chk_auto_send.isChecked():
            self._auto_send_timer.start(_AUTO_SEND_RETRY_MS)

    def _report_auto_send(self, ok: bool, message: str) -> None:
        """Show the outcome under the button: never a dialog, this runs unattended."""
        if not self._chk_auto_send.isChecked():
            self._lbl_auto_send_status.setText("")
        elif ok:
            self._lbl_auto_send_status.setText(
                f"auto: {message} at {time.strftime('%H:%M:%S')}"
            )
        else:
            self._lbl_auto_send_status.setText(f"auto: {message} (will retry)")

    # ------------------------------------------------------------------
    # close event
    # ------------------------------------------------------------------

    def closeEvent(self, event) -> None:  # noqa: N802
        reply = QMessageBox.question(self, "Warning", "Are you sure to exit?")
        if reply == QMessageBox.StandardButton.Yes:
            self._settle_sending()
            if self._auto_send_pending and self._chk_auto_send.isChecked():
                # Flush what the debounce window still holds; a failure is retried only
                # if the window then stays open.
                self._upload_to_site()
            self._auto_send_timer.stop()
            if unwritten := self._write_backup("data", "spm_backup.txt"):
                answer = QMessageBox.question(
                    self,
                    "Warning",
                    f"{unwritten}\nExit anyway? What is not saved is lost.",
                )
                if answer != QMessageBox.StandardButton.Yes:
                    if self._auto_send_pending:  # the window stays: so does the retry
                        self._retry_auto_send_later()
                    event.ignore()
                    return
            event.accept()
        else:
            event.ignore()
