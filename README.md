# start-protocol-maker

Tool for generating start protocols for offline referee events.

## Download a ready-made app

Every release ships portable builds, so there is nothing to install and no
Python, uv or git needed. Pick the file for your platform from the
[latest release](https://github.com/dchernykh1984/StartProtocolMakerPython/releases/latest):

| Platform | File |
| --- | --- |
| Windows (Intel/AMD) | `StartProtocolMaker-windows-x64.exe` |
| Windows (ARM) | `StartProtocolMaker-windows-arm64.exe` |
| macOS (Apple Silicon) | `StartProtocolMaker-macos-arm64.zip` |
| Linux (Intel/AMD) | `StartProtocolMaker-linux-x86_64` |
| Linux (ARM64) | `StartProtocolMaker-linux-aarch64` |

The builds are not code-signed, so every system needs a one-off nudge before the
first launch. Each step below is done once per download, not on every start.

### macOS

Only Apple Silicon (M1 and newer) is supported - there is no Intel build.

Unpack the archive, then clear the quarantine flag that macOS puts on downloaded
files:

```bash
xattr -dr com.apple.quarantine "/path/to/StartProtocolMaker.app"
```

After that the app opens with a normal double-click. Without it macOS refuses to
start the app, because it is unsigned.

The flag stays cleared. Copying or moving the app on the same Mac keeps it clear,
so there is no need to repeat this for every copy. It only comes back when the app
arrives from outside again: a fresh download, AirDrop, or unpacking a
newly downloaded archive.

Rather not use a terminal? Ctrl-click the app, choose **Open**, then **Open**
again in the dialog. macOS 15 Sequoia dropped that shortcut - there, go to System
Settings -> Privacy & Security, scroll down to the notice about the blocked app
and press **Open Anyway**.

### Windows

Run the `.exe` directly. SmartScreen warns that the publisher is unknown: choose
**More info**, then **Run anyway**.

### Linux

Make the file executable and run it:

```bash
chmod +x StartProtocolMaker-linux-x86_64
./StartProtocolMaker-linux-x86_64
```

This is a GUI application, so it needs a graphical session. If it fails to start
with an error about missing Qt libraries, install them:

```bash
sudo apt-get install -y libegl1 libgl1 libxkbcommon0 libxcb-cursor0
```

### Where to keep it

The program reads and writes its files (`data/spm_backup.txt`) **next to itself**, so give
it a folder of its own rather than a shared downloads directory. On macOS the
files land next to the `.app` bundle, in the folder that contains it.

This is also how you run several events side by side: copy the folder per event,
and each copy keeps its own data. A symlink or a Finder alias will not work for
that - it resolves back to the original, so every "copy" would end up sharing one
set of files. Use real copies.


## Setup

### 1. Download the project

Install Git if you don't have it:

- **macOS:** `brew install git`
- **Linux (Ubuntu / Debian):** `sudo apt install git`
- **Windows:** download from [git-scm.com](https://git-scm.com/downloads) and run the installer

Then clone the repository:

```bash
git clone https://github.com/dchernykh1984/StartProtocolMakerPython.git
cd StartProtocolMakerPython
```

All subsequent commands should be run from the `StartProtocolMakerPython` folder.

### 2. Install Python 3.14

This project requires **Python 3.14**; `uv` installs a matching interpreter automatically, but you can also install it yourself as shown below.

**macOS**

```bash
brew install python@3.14
```

If you don't have Homebrew yet, install it first from [brew.sh](https://brew.sh).

**Linux (Ubuntu / Debian)**

The system `python3` package is usually not 3.14. Install it via the deadsnakes PPA:

```bash
sudo add-apt-repository ppa:deadsnakes/ppa
sudo apt update
sudo apt install python3.14 python3.14-venv
```

**Windows**

Download the **Python 3.14** installer from [python.org/downloads](https://www.python.org/downloads/) and run it. On the first screen, check **"Add Python to PATH"** before clicking Install.

Verify the installation in a terminal:

- **macOS / Linux:** `python3.14 --version`
- **Windows:** `py -3.14 --version`

The output should start with `Python 3.14`.

### 3. Install uv

**macOS / Linux**

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

**Windows**

Open **PowerShell** and run:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Restart your terminal afterwards so `uv` is on your `PATH`.

### 4. Create virtual environment and install dependencies

```bash
uv sync
```

### 5. Set up pre-commit hooks

```bash
uv run pre-commit install
uv run pre-commit install --hook-type commit-msg
```

After that pre-commit hooks will run automatically on every commit.

To run all checks manually across all files:

```bash
uv run pre-commit run --all-files
```

## Running the application

```bash
uv run python -m app.main
```

> **Note:** use `-m app.main`, not `python app/main.py`. The `-m` flag adds the
> project root to `sys.path` so that the `app` package is importable.

## Cycling-site integration

The application can fetch participant lists directly from the cycling-site API.

1. Enter the site's address in **Site URL** (e.g. `https://universalbicycle.team`).
2. Enter the competition token in **Token** - find it on the competition detail page
   when logged in as an organizer or admin.
3. Press **Load from site (Replace)**, or **Load from site (Merge)** to keep the
   competitors already loaded, brought up to date with the site.

The application calls `GET /api/v1/participants/?competition_token=<token>` and
populates the start list automatically. Each line keeps the site registration it came
from in the "Site entry" field (`r<id>`, after the start delay), so the site knows
which registration got which bib -- for its photo albums. Clear the field when a line
is reused for somebody else.

The "Chips" field under it holds the rider's timing chip ids, comma-separated; the
chronometers read them to turn a chip read into this bib's crossing. A team carries
each member's chips after a semicolon, in stage order, so a relay rider's chips count
for their own stage bib. An id typed with a Cyrillic letter (the wrong keyboard
layout) stops the save until it is fixed.

### Uploading the start list

**Send start list to site** posts the current protocol to the site, keyed by the
device id, so re-sending overwrites this device's previous upload.

A second start desk needs a device id of its own, or the two desks' lists would take
each other's place on the site: copy the folder before the first rider is added and
clear the **Device ID** field in the copy; the next send gives it a new one. If both
have sent already, clear it on the desk that is told of another computer.

Tick **Auto** next to that button to have every change uploaded on its own. Edits
are collected for a couple of seconds and sent as a single upload; the outcome
(or the error, retried every 15 seconds until it goes through) is shown under the
button instead of in a dialog. The setting is stored in the backup file, so it
survives a restart.

## Contributing

Before requesting a review, make sure the CI pipeline passes on your pull request. Once the pipeline is green, request a review from [@dchernykh1984](https://github.com/dchernykh1984).
