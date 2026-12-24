"""Tests for HTTP I/O and participant_to_open_line."""

from __future__ import annotations

import http.client
import http.server
import io
import json
import tempfile
import threading
import urllib.error
import urllib.request
from email.message import Message
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from app.http_io import (
    NotSentError,
    RevisionConflictError,
    fetch_participants,
    fetch_start_list_revision,
    upload_start_list,
)
from app.models import (
    NOT_PAID,
    load_backup,
    parse_competitor_line,
    participant_to_open_line,
    save_backup,
)

# ---------------------------------------------------------------------------
# fetch_participants
# ---------------------------------------------------------------------------


def _make_response_body(body: str, status: int = 200) -> MagicMock:
    """A response returning a raw body, for shapes json.dumps would not produce."""
    mock = MagicMock()
    mock.__enter__ = lambda s: s
    mock.__exit__ = MagicMock(return_value=False)
    mock.read.return_value = body.encode("utf-8")
    mock.status = status
    return mock


def _make_response(data: dict, status: int = 200) -> MagicMock:
    mock = MagicMock()
    mock.__enter__ = lambda s: s
    mock.__exit__ = MagicMock(return_value=False)
    mock.read.return_value = json.dumps(data).encode("utf-8")
    mock.status = status
    return mock


class TestFetchParticipants:
    def test_success_returns_dict(self) -> None:
        payload = {"participants": [], "categories": [], "competition_title": "Test"}
        with patch("urllib.request.urlopen", return_value=_make_response(payload)):
            result = fetch_participants("https://example.com", "abc-token")
        assert result["competition_title"] == "Test"

    def test_http_error_raises_value_error(self) -> None:
        exc = urllib.error.HTTPError(
            url="",
            code=401,
            msg="Unauthorized",
            hdrs=None,  # type: ignore[arg-type]
            fp=None,
        )
        with patch("urllib.request.urlopen", side_effect=exc):
            with pytest.raises(ValueError, match="HTTP 401"):
                fetch_participants("https://example.com", "bad-token")

    def test_url_error_raises_value_error(self) -> None:
        exc = urllib.error.URLError(reason="Name or service not known")
        with patch("urllib.request.urlopen", side_effect=exc):
            with pytest.raises(ValueError, match="Connection error"):
                fetch_participants("https://no-such-host.invalid", "tok")

    def test_socket_timeout_raises_value_error(self) -> None:
        with patch("urllib.request.urlopen", side_effect=TimeoutError("timed out")):
            with pytest.raises(ValueError, match="Connection error"):
                fetch_participants("https://example.com", "tok")

    def test_non_object_body_raises_value_error(self) -> None:
        # Callers index the result; a JSON array would blow up at the call site.
        with patch("urllib.request.urlopen", return_value=_make_response_body("[]")):
            with pytest.raises(ValueError, match="Invalid response"):
                fetch_participants("https://example.com", "tok")

    def test_invalid_json_raises_value_error(self) -> None:
        mock = MagicMock()
        mock.__enter__ = lambda s: s
        mock.__exit__ = MagicMock(return_value=False)
        mock.read.return_value = b"not json"
        with patch("urllib.request.urlopen", return_value=mock):
            with pytest.raises(ValueError):
                fetch_participants("https://example.com", "tok")

    def test_empty_body_raises_value_error(self) -> None:
        mock = MagicMock()
        mock.__enter__ = lambda s: s
        mock.__exit__ = MagicMock(return_value=False)
        mock.read.return_value = b""
        with patch("urllib.request.urlopen", return_value=mock):
            with pytest.raises(ValueError):
                fetch_participants("https://example.com", "tok")

    def test_url_includes_token(self) -> None:
        payload: dict[str, list] = {"participants": [], "categories": []}
        calls: list[str] = []

        def fake_urlopen(url, timeout):
            calls.append(url)
            return _make_response(payload)

        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            fetch_participants("https://site.com", "my-token")
        assert "my-token" in calls[0]
        assert calls[0].startswith("https://site.com/api/v1/participants/")

    def test_competition_token_param_name(self) -> None:
        payload: dict[str, list] = {"participants": [], "categories": []}
        calls: list[str] = []

        def fake_urlopen(url, timeout):
            calls.append(url)
            return _make_response(payload)

        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            fetch_participants("https://site.com", "abc-uuid")
        assert "competition_token=abc-uuid" in calls[0]

    def test_asks_for_unpaid_participants(self) -> None:
        # Without this the site withholds everybody who has not paid, and the
        # referee at the start line never learns they signed up.
        payload: dict[str, list] = {"participants": [], "categories": []}
        calls: list[str] = []

        def fake_urlopen(url, timeout):
            calls.append(url)
            return _make_response(payload)

        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            fetch_participants("https://site.com", "tok")
        assert "include_unpaid=true" in calls[0]


# ---------------------------------------------------------------------------
# upload_start_list
# ---------------------------------------------------------------------------


class TestUploadStartList:
    def test_success_returns_count(self) -> None:
        with patch(
            "urllib.request.urlopen",
            return_value=_make_response({"device_id": "d", "count": 3}),
        ):
            count = upload_start_list(
                "https://example.com",
                "tok",
                "dev-1",
                ["a", "b", "c"],
                client_revision=1,
            )
        assert count == 3

    def test_posts_json_payload_to_start_list_endpoint(self) -> None:
        captured: list = []

        def fake(req, timeout):
            captured.append(req)
            return _make_response({"device_id": "dev-1", "count": 2})

        with patch("urllib.request.urlopen", side_effect=fake):
            upload_start_list(
                "https://site.com", "my-token", "dev-1", ["x", "y"], client_revision=42
            )
        req = captured[0]
        assert req.full_url == "https://site.com/api/v1/start-list/"
        assert req.get_method() == "POST"
        body = json.loads(req.data.decode("utf-8"))
        assert body == {
            "competition_token": "my-token",
            "device_id": "dev-1",
            "items": ["x", "y"],
            "client_revision": 42,
        }

    def test_http_error_raises_value_error(self) -> None:
        exc = urllib.error.HTTPError(
            url="https://example.com/api/v1/start-list/",
            code=401,
            msg="Unauthorized",
            hdrs=None,  # type: ignore[arg-type]
            fp=None,
        )
        with patch("urllib.request.urlopen", side_effect=exc):
            with pytest.raises(ValueError, match="HTTP 401"):
                upload_start_list(
                    "https://example.com", "bad", "dev", [], client_revision=1
                )

    def test_url_error_raises_value_error(self) -> None:
        exc = urllib.error.URLError(reason="down")
        with patch("urllib.request.urlopen", side_effect=exc):
            with pytest.raises(ValueError, match="Connection error"):
                upload_start_list(
                    "https://example.com", "tok", "dev", [], client_revision=1
                )

    def test_only_a_list_that_never_left_is_said_not_sent(self) -> None:
        # Of one whose answer broke off the site may hold a copy: it goes again at the
        # same revision, where the counter would otherwise go back.
        lost = TimeoutError("timed out"), http.client.IncompleteRead(b"")
        for exc in (urllib.error.URLError("down"), *lost):
            with (
                patch("urllib.request.urlopen", side_effect=exc),
                pytest.raises(ValueError) as said,
            ):
                upload_start_list("https://example.com", "tok", "dev", [], 1)
            assert isinstance(said.value, NotSentError) == (exc not in lost)

    def test_null_count_raises_value_error(self) -> None:
        with patch(
            "urllib.request.urlopen", return_value=_make_response({"count": None})
        ):
            with pytest.raises(ValueError, match="Invalid response"):
                upload_start_list(
                    "https://example.com", "tok", "dev", ["a"], client_revision=1
                )

    def test_non_object_body_raises_value_error(self) -> None:
        with patch(
            "urllib.request.urlopen", return_value=_make_response_body("[1, 2]")
        ):
            with pytest.raises(ValueError, match="Invalid response"):
                upload_start_list(
                    "https://example.com", "tok", "dev", ["a"], client_revision=1
                )

    def test_socket_timeout_raises_value_error(self) -> None:
        # urllib does not wrap a timeout hit while reading the response.
        with patch("urllib.request.urlopen", side_effect=TimeoutError("timed out")):
            with pytest.raises(ValueError, match="Connection error"):
                upload_start_list(
                    "https://example.com", "tok", "dev", [], client_revision=1
                )

    def test_dropped_connection_while_reading_raises_value_error(self) -> None:
        response = _make_response({"count": 1})
        response.read.side_effect = ConnectionResetError("peer went away")
        with patch("urllib.request.urlopen", return_value=response):
            with pytest.raises(ValueError, match="Connection error"):
                upload_start_list(
                    "https://example.com", "tok", "dev", [], client_revision=1
                )

    @pytest.mark.parametrize(
        ("detail", "stored"),
        [
            ("A newer start list (revision 112) is already stored", 112),
            ("A different start list is already stored at revision 12", 12),
        ],
    )
    def test_a_conflict_says_the_sites_words_and_its_revision(
        self, detail: str, stored: int
    ) -> None:
        refusal = _refusal(409, "Conflict", json.dumps({"detail": detail}))
        with patch("urllib.request.urlopen", side_effect=refusal):
            with pytest.raises(RevisionConflictError) as refused:
                upload_start_list("https://example.com", "tok", "dev", ["a"], 12)
        assert str(refused.value) == f"HTTP 409: {detail}"
        assert refused.value.stored == stored

    @pytest.mark.parametrize(
        "body",
        [
            "",
            "<html>Conflict</html>",
            '["x"]',
            '{"detail": ""}',
            '{"detail": [{"msg": "revision 5"}]}',  # a validation error's list
        ],
    )
    def test_a_conflict_without_the_sites_words_names_no_revision(
        self, body: str
    ) -> None:
        with patch(
            "urllib.request.urlopen", side_effect=_refusal(409, "Conflict", body)
        ):
            with pytest.raises(RevisionConflictError) as refused:
                upload_start_list("https://example.com", "tok", "dev", ["a"], 12)
        assert str(refused.value) == "HTTP 409: Conflict"
        assert refused.value.stored is None

    def test_another_refusal_says_the_sites_words(self) -> None:
        detail = "An item is too long (max 2000 characters)"
        refusal = _refusal(400, "Bad Request", json.dumps({"detail": detail}))
        with patch("urllib.request.urlopen", side_effect=refusal):
            with pytest.raises(ValueError) as refused:
                upload_start_list("https://example.com", "tok", "dev", ["a"], 12)
        assert str(refused.value) == f"HTTP 400: {detail}"
        assert not isinstance(refused.value, RevisionConflictError)

    def test_a_list_lost_on_a_redirect_names_the_address_to_use(self) -> None:
        with http.server.HTTPServer(("127.0.0.1", 0), _Moved) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            port = server.server_port
            with pytest.raises(ValueError) as lost:
                upload_start_list(f"http://127.0.0.1:{port}", "tok", "dev", ["a"], 12)
            server.shutdown()
        assert str(lost.value) == (
            f"the Site URL redirects to http://localhost:{port}: put that there"
        )


class _Moved(http.server.BaseHTTPRequestHandler):
    """A site at http://localhost that sends everybody there from http://127.0.0.1, as
    one behind https does from http://."""

    def do_POST(self) -> None:
        # A body left unread resets the connection, and the answer may be lost with it.
        self.rfile.read(int(self.headers["Content-Length"]))
        port = self.headers["Host"].rpartition(":")[2]
        self.send_response(301)
        self.send_header("Location", f"http://localhost:{port}{self.path}")
        self.end_headers()

    def do_GET(self) -> None:
        self.send_error(422)

    def log_message(self, *_args) -> None:
        pass


def _refusal(code: int, reason: str, body: str) -> urllib.error.HTTPError:
    return urllib.error.HTTPError(
        "https://example.com/api/v1/start-list/",
        code,
        reason,
        Message(),
        io.BytesIO(body.encode()),
    )


# ---------------------------------------------------------------------------
# fetch_start_list_revision
# ---------------------------------------------------------------------------


_LISTS = {
    "devices": [
        {"device_id": "other", "items": ["b"], "client_revision": 5},
        {"device_id": "dev", "items": ["a"], "client_revision": 112},
    ],
    "items": ["b", "a"],
}


class TestFetchStartListRevision:
    def test_reads_this_devices_revision(self) -> None:
        calls: list[str] = []

        def fake_urlopen(url, timeout):
            calls.append(url)
            return _make_response(_LISTS)

        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            revision = fetch_start_list_revision("https://site.com/", "my-tok", "dev")
        assert revision == 112
        assert calls == ["https://site.com/api/v1/start-list/?competition_token=my-tok"]

    @pytest.mark.parametrize(
        ("body", "device"),
        [(_LISTS, "new-desk"), ({"devices": ["dev"]}, "dev")],  # no list of its own
    )
    def test_a_device_without_a_list_on_the_site_has_no_revision(
        self, body: dict, device: str
    ) -> None:
        with patch("urllib.request.urlopen", return_value=_make_response(body)):
            assert fetch_start_list_revision("https://s", "tok", device) is None

    @pytest.mark.parametrize(
        "body",
        [
            {},
            {"devices": {"dev": 112}},
            {"devices": [{"device_id": "dev"}]},
            {"devices": [{"device_id": "dev", "client_revision": "twelve"}]},
        ],
    )
    def test_a_malformed_answer_is_an_invalid_response(self, body: dict) -> None:
        with patch("urllib.request.urlopen", return_value=_make_response(body)):
            with pytest.raises(ValueError, match="Invalid response"):
                fetch_start_list_revision("https://s", "tok", "dev")


# ---------------------------------------------------------------------------
# participant_to_open_line
# ---------------------------------------------------------------------------


class TestParticipantToOpenLine:
    def _make_participant(self, **kwargs) -> dict:
        defaults = {
            "id": 1,
            "first_name": "Ivan",
            "last_name": "Petrov",
            "birth_date": "1990-06-15",
            "birth_year": 1990,
            "gender": "M",
            "category_id": None,
            "category_name": "",
            "team": "Team A",
            "city": "Moscow",
            "additional_info": "",
            "is_approved": True,
            "is_paid": True,
        }
        defaults.update(kwargs)
        return defaults

    def test_name_is_last_first(self) -> None:
        line = participant_to_open_line(self._make_participant(), [])
        parts = line.split("#")
        assert parts[1] == "Petrov Ivan"

    def test_year_of_birth_parsed(self) -> None:
        line = participant_to_open_line(self._make_participant(), [])
        parsed = parse_competitor_line(line)
        assert parsed["year_of_birth"] == "1990"

    def test_team_and_city_parsed(self) -> None:
        line = participant_to_open_line(self._make_participant(), [])
        parsed = parse_competitor_line(line)
        assert parsed["team"] == "Team A"
        assert parsed["city"] == "Moscow"

    @pytest.mark.parametrize(
        "info",
        [
            "Road bike with aerobars",
            "https://www.strava.com/athletes/7",
            "",
            "Other information",
        ],
    )
    def test_additional_info_becomes_protocol_comment(self, info: str) -> None:
        participant = self._make_participant(additional_info=info)
        line = participant_to_open_line(participant, [])
        parsed = parse_competitor_line(line)
        assert parsed["comment"] == info
        assert parsed["time_shift"] == "0 00:00:00.000"

    def test_missing_additional_info_leaves_comment_empty(self) -> None:
        participant = self._make_participant()
        del participant["additional_info"]
        line = participant_to_open_line(participant, [])
        assert parse_competitor_line(line)["comment"] == ""

    @pytest.mark.parametrize(
        "separator",
        [
            "#",
            "\r\n",
            "\r",
            "\n",
            "\v",
            "\f",
            "\x1c",
            "\x1d",
            "\x1e",
            "\x85",
            "\u2028",
            "\u2029",
        ],
    )
    def test_additional_info_cannot_split_protocol_fields_or_lines(
        self, separator: str
    ) -> None:
        participant = self._make_participant(additional_info=f"Road{separator}bike")
        line = participant_to_open_line(participant, [])
        assert len(line.splitlines()) == 1
        # Ten fields, the site-registration and chip fields, the closing separator.
        assert len(line.split("#")) == 13
        parsed = parse_competitor_line(line)
        assert parsed["comment"] == "Road bike"
        assert parsed["time_shift"] == "0 00:00:00.000"

    def test_category_with_laps(self) -> None:
        p = self._make_participant(category_id=10, category_name="Elite")
        cats = [{"id": 10, "name": "Elite", "laps": 3}]
        line = participant_to_open_line(p, cats)
        parsed = parse_competitor_line(line)
        assert parsed["group"] == "Elite"
        assert parsed["laps"] == "3"

    def test_category_without_laps(self) -> None:
        p = self._make_participant(category_id=10, category_name="Junior")
        cats = [{"id": 10, "name": "Junior", "laps": None}]
        line = participant_to_open_line(p, cats)
        parsed = parse_competitor_line(line)
        assert parsed["group"] == "Junior"
        assert parsed["laps"] == ""

    def test_no_category(self) -> None:
        p = self._make_participant(category_id=None, category_name="")
        line = participant_to_open_line(p, [])
        parsed = parse_competitor_line(line)
        assert parsed["group"] == ""

    def test_relay_uses_participant_names(self) -> None:
        p = self._make_participant(
            first_name="",
            last_name="",
            participant_names="Ivanov Ivan<BR>Petrov Vasya",
            participant_birth_years="1990<BR>1995",
            participant_cities="Moscow<BR>Almaty",
        )
        line = participant_to_open_line(p, [])
        parts = line.split("#")
        assert parts[1] == "Ivanov Ivan<BR>Petrov Vasya"

    def test_relay_uses_participant_birth_years(self) -> None:
        p = self._make_participant(
            first_name="",
            last_name="",
            participant_names="Ivanov Ivan<BR>Petrov Vasya",
            participant_birth_years="1990<BR>1995",
            participant_cities="Moscow<BR>Almaty",
        )
        line = participant_to_open_line(p, [])
        parsed = parse_competitor_line(line)
        assert parsed["year_of_birth"] == "1990<BR>1995"

    def test_relay_uses_participant_cities(self) -> None:
        p = self._make_participant(
            first_name="",
            last_name="",
            participant_names="Ivanov Ivan<BR>Petrov Vasya",
            participant_birth_years="1990<BR>1995",
            participant_cities="Moscow<BR>Almaty",
        )
        line = participant_to_open_line(p, [])
        parsed = parse_competitor_line(line)
        assert parsed["city"] == "Moscow<BR>Almaty"

    def test_individual_ignores_participant_names_field(self) -> None:
        p = self._make_participant(
            participant_names="", participant_birth_years="", participant_cities=""
        )
        line = participant_to_open_line(p, [])
        parts = line.split("#")
        assert parts[1] == "Petrov Ivan"

    def test_number_is_empty_for_a_paid_participant(self) -> None:
        p = self._make_participant(is_paid=True)
        line = participant_to_open_line(p, [], require_payment=True)
        assert parse_competitor_line(line)["number"] == ""

    def test_number_says_not_paid_for_an_unpaid_participant(self) -> None:
        p = self._make_participant(is_paid=False)
        line = participant_to_open_line(p, [], require_payment=True)
        parsed = parse_competitor_line(line)
        assert parsed["number"] == NOT_PAID
        # Everything else about the rider is unchanged by the marking.
        assert parsed["name"] == "Petrov Ivan"
        assert parsed["city"] == "Moscow"

    def test_free_event_never_marks_a_rider_unpaid(self) -> None:
        # is_paid is written at sign-up on events that charge nothing and is not
        # always true there; by itself it is not the question being asked.
        p = self._make_participant(is_paid=False)
        line = participant_to_open_line(p, [], require_payment=False)
        assert parse_competitor_line(line)["number"] == ""

    def test_require_payment_defaults_to_not_marking(self) -> None:
        p = self._make_participant(is_paid=False)
        assert parse_competitor_line(participant_to_open_line(p, []))["number"] == ""

    def test_missing_is_paid_is_treated_as_paid(self) -> None:
        p = self._make_participant()
        del p["is_paid"]
        line = participant_to_open_line(p, [], require_payment=True)
        assert parse_competitor_line(line)["number"] == ""


# ---------------------------------------------------------------------------
# backup round-trip with HTTP fields
# ---------------------------------------------------------------------------


class TestBackupHTTPRoundTrip:
    def test_http_fields_saved_and_loaded(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "backup.txt")
            save_backup(
                path=path,
                open_items=["Alice#1"],
                save_items=[],
                groups=["Group#2"],
                numbers=["1-100"],
                regexp_from="",
                regexp_to="",
                ftp_address="",
                start_protocol_file="",
                use_all_numbers=False,
                auto_shift=False,
                http_site_url="https://my-site.com",
                http_token="test-token-uuid",
            )
            result = load_backup(path)
        assert result["http_site_url"] == "https://my-site.com"
        assert result["http_token"] == "test-token-uuid"

    def test_http_fields_default_to_empty(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "backup.txt")
            save_backup(
                path=path,
                open_items=[],
                save_items=[],
                groups=[],
                numbers=[],
                regexp_from="",
                regexp_to="",
                ftp_address="",
                start_protocol_file="",
                use_all_numbers=False,
                auto_shift=False,
            )
            result = load_backup(path)
        assert result["http_site_url"] == ""
        assert result["http_token"] == ""
        assert result["device_id"] == ""

    def test_device_id_saved_and_loaded(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "backup.txt")
            save_backup(
                path=path,
                open_items=[],
                save_items=[],
                groups=[],
                numbers=[],
                regexp_from="",
                regexp_to="",
                ftp_address="",
                start_protocol_file="",
                use_all_numbers=False,
                auto_shift=False,
                device_id="dev-xyz",
            )
            result = load_backup(path)
        assert result["device_id"] == "dev-xyz"

    def test_device_id_roundtrip_with_all_trailing_tags(self) -> None:
        # device_id is written after the UseAllNumbers/AutoShift flags; the sequential
        # parser must still read it when those flags are present too.
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "backup.txt")
            save_backup(
                path=path,
                open_items=[],
                save_items=[],
                groups=[],
                numbers=[],
                regexp_from="",
                regexp_to="",
                ftp_address="",
                start_protocol_file="start.txt",
                use_all_numbers=True,
                auto_shift=True,
                device_id="dev-7",
            )
            result = load_backup(path)
        assert result["use_all_numbers"] is True
        assert result["auto_shift"] is True
        assert result["device_id"] == "dev-7"
        assert result["start_protocol_file"] == "start.txt"

    def test_client_revision_saved_and_loaded(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "backup.txt")
            save_backup(
                path=path,
                open_items=[],
                save_items=[],
                groups=[],
                numbers=[],
                regexp_from="",
                regexp_to="",
                ftp_address="",
                start_protocol_file="",
                use_all_numbers=False,
                auto_shift=False,
                device_id="dev-1",
                client_revision=7,
            )
            result = load_backup(path)
        assert result["client_revision"] == 7

    def test_client_revision_defaults_to_zero(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "backup.txt")
            save_backup(
                path=path,
                open_items=[],
                save_items=[],
                groups=[],
                numbers=[],
                regexp_from="",
                regexp_to="",
                ftp_address="",
                start_protocol_file="",
                use_all_numbers=False,
                auto_shift=False,
            )
            result = load_backup(path)
        assert result["client_revision"] == 0


@pytest.mark.parametrize(
    "send",
    [
        lambda: fetch_participants("https://example.com", "tok"),
        lambda: upload_start_list("https://example.com", "tok", "dev", [], 1),
        lambda: fetch_start_list_revision("https://example.com", "tok", "dev"),
    ],
)
def test_an_answer_cut_short_is_a_connection_error(send) -> None:
    # IncompleteRead is no OSError: it escaped, and the automatic upload never retried.
    with patch(
        "urllib.request.urlopen", side_effect=http.client.IncompleteRead(b"[", 9)
    ):
        with pytest.raises(ValueError, match="Connection error"):
            send()
