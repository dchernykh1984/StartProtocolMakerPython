"""HTTP I/O for exchanging data with the cycling site API."""

from __future__ import annotations

import http.client
import json
import re
import urllib.error
import urllib.parse
import urllib.request


class RevisionConflictError(ValueError):
    """The site refused a start list with 409: it holds this device's list at a
    revision the upload did not pass. ``stored`` is that revision, as the site's
    answer names it ("A newer start list (revision 112) is already stored"), or
    None when the answer does not."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        named = re.search(r"\brevision (\d+)", message)
        self.stored = int(named.group(1)) if named else None


class NotSentError(ValueError):
    """The list never reached the site: no network, no such host, nothing listening."""


def _site_reason(exc: urllib.error.HTTPError) -> str:
    """The site's own words for a refusal (its JSON ``detail``), else the status."""
    try:
        body = json.loads(exc.read().decode("utf-8"))
    except OSError, http.client.HTTPException, ValueError:
        body = None
    detail = body.get("detail") if isinstance(body, dict) else None
    return detail if isinstance(detail, str) and detail else exc.reason


def upload_start_list(
    site_url: str,
    token: str,
    device_id: str,
    items: list[str],
    client_revision: int,
) -> int:
    """Upload this device's start list (the "save" list) to the cycling site.

    The site stores it keyed by ``device_id``; re-uploading the same ``device_id``
    overwrites the previously stored list, unless this snapshot is older than the one
    already stored (the server rejects a stale revision with HTTP 409).

    Args:
        site_url: Base URL of the site, e.g. "https://example.com".
        token: Upload token (UUID) from the competition detail page.
        device_id: Stable per-machine identifier (see config).
        items: The start-protocol lines (one per competitor).
        client_revision: Strictly-increasing per-device counter (persisted in the
            backup); the server uses it to reject a reordered/stale overwrite.

    Returns:
        The number of items the site stored.

    Raises:
        RevisionConflictError: On HTTP 409, the site's revision named if it says it.
        ValueError: On any other HTTP error (in the site's own words when it gives
            them), an address that redirects, network error, or invalid JSON response.
    """
    url = site_url.rstrip("/") + "/api/v1/start-list/"
    payload = json.dumps(
        {
            "competition_token": token,
            "device_id": device_id,
            "items": items,
            "client_revision": client_revision,
        }
    ).encode("utf-8")
    req = urllib.request.Request(  # noqa: S310
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:  # noqa: S310
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.url != req.full_url:
            # urllib follows a redirect with a GET: the list is lost on the way, and the
            # site's answer blames the request.
            to = urllib.parse.urlsplit(exc.url)
            raise ValueError(
                f"the Site URL redirects to {to.scheme}://{to.netloc}: put that there"
            ) from exc
        message = f"HTTP {exc.code}: {_site_reason(exc)}"
        if exc.code == http.HTTPStatus.CONFLICT:
            raise RevisionConflictError(message) from exc
        raise ValueError(message) from exc
    except urllib.error.URLError as exc:
        raise NotSentError(f"Connection error: {exc.reason}") from exc
    except OSError as exc:
        # urllib only wraps failures raised while sending; a socket timeout or a
        # dropped connection while reading the response surfaces as a bare OSError,
        # which would otherwise escape into the caller's Qt slot.
        raise ValueError(f"Connection error: {exc}") from exc
    # Cut short or malformed: IncompleteRead, BadStatusLine and their kin.
    except http.client.HTTPException as exc:
        raise ValueError(f"Connection error: {exc!r}") from exc
    except (json.JSONDecodeError, ValueError) as exc:
        raise ValueError(f"Invalid response: {exc}") from exc
    # A body that is not the expected object, or a count that is not a number, must
    # not reach the caller as a TypeError: this runs unattended in auto mode.
    if not isinstance(data, dict):
        raise ValueError("Invalid response: expected a JSON object")
    count = data.get("count", len(items))
    try:
        return int(count)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid response: bad count {count!r}") from exc


def fetch_participants(site_url: str, token: str) -> dict:
    """
    Fetch participants from the cycling site participants API.

    Args:
        site_url: Base URL of the site, e.g. "https://example.com".
        token: Upload token (UUID) from the competition detail page.

    Returns:
        Parsed JSON dict with keys: participants, categories, competition_title, etc.

    Raises:
        ValueError: On HTTP error, network error, or invalid JSON response.
    """
    # include_unpaid asks for the people who signed up but have not paid. The
    # site withholds them unless asked, because a client that cannot mark them
    # would list them as if they had paid; this one marks them, so it asks.
    url = (
        site_url.rstrip("/")
        + "/api/v1/participants/?"
        + urllib.parse.urlencode({"competition_token": token, "include_unpaid": "true"})
    )
    return _get_json(url)


def fetch_start_list_revision(site_url: str, token: str, device_id: str) -> int | None:
    """The revision of this device's start list on the site, None if it has none.

    Raises:
        ValueError: On HTTP error, network error, or invalid JSON response.
    """
    url = (
        site_url.rstrip("/")
        + "/api/v1/start-list/?"
        + urllib.parse.urlencode({"competition_token": token})
    )
    devices = _get_json(url).get("devices")
    if not isinstance(devices, list):
        raise ValueError("Invalid response: expected a list of devices")
    for device in devices:
        if isinstance(device, dict) and device.get("device_id") == device_id:
            revision = device.get("client_revision")
            if isinstance(revision, int):
                return revision
            raise ValueError(f"Invalid response: bad revision {revision!r}")
    return None


def _get_json(url: str) -> dict:
    """The JSON object the site answers a GET with; every failure is a ValueError."""
    try:
        with urllib.request.urlopen(url, timeout=10) as resp:  # noqa: S310
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise ValueError(f"HTTP {exc.code}: {exc.reason}") from exc
    except urllib.error.URLError as exc:
        raise ValueError(f"Connection error: {exc.reason}") from exc
    except OSError as exc:
        raise ValueError(f"Connection error: {exc}") from exc
    # Cut short or malformed: IncompleteRead, BadStatusLine and their kin.
    except http.client.HTTPException as exc:
        raise ValueError(f"Connection error: {exc!r}") from exc
    except (json.JSONDecodeError, ValueError) as exc:
        raise ValueError(f"Invalid response: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("Invalid response: expected a JSON object")
    return data
