# Start protocol, backup and site exchange

Written from the code (`app/models.py`, `app/main_window.py`, `app/http_io.py`) on 2026-10-25.
Where the code does not say why, this file does not guess.

## Two lists

- **Open list** (left): the pre-registration database, loaded from the site or typed by hand. Its
  lines usually carry no bib -- bibs are handed out at the start.
- **Protocol list** (right): the start protocol itself. It is what the start protocol file, the
  backup's second section and the site upload contain.

A line reaches the protocol list in two ways:

1. **Copied verbatim** from the open list ("open to protocol", "all to protocol").
2. **Built from the form**: a line opened from either list fills the form; "Save to file" appends a
   new line made by `build_competitor_line()` from the form fields only.

## The line

`#`-separated and `#`-terminated, read by index (`get_field`):

| Index | Field | Notes |
| --- | --- | --- |
| 0 | number | The bib. `NOT_PAID` in the open list marks an unpaid entry on a paid event |
| 1 | name | `Last First`; a relay from the site has its members joined by `<BR>`; "Add into team" joins with ` / ` |
| 2 | group | Category name |
| 3 | laps | Empty when the category has no lap count |
| 4 | stage | Number of stages, `1` by default; with N > 1 FinishProtocolGenerator expects bibs `number` .. `number + N - 1`, one per stage |
| 5 | year_of_birth | For a relay from the site, members' years joined by `<BR>` |
| 6 | team | |
| 7 | city | |
| 8 | comment | Free text; from the site it is `additional_info` with `#` and line breaks replaced by spaces. "Check mail" compares its first word |
| 9 | time_shift | Start delay, `D HH:MM:SS.mmm`, `0 00:00:00.000` by default |
| 10 | refs | Site registrations of the line, `r<id>` comma-separated (cycling-site #349); written always, even empty |
| 11 | chips | Timing chip ids, upper case, ASCII letters and digits: commas between the ids of a rider, semicolons between the riders of a team in stage order (ChronometerPython #49); written always, even empty, so a line has 12 separators |

A line written before field 10 existed has 10 separators: its field is *absent*, which the site
tells apart from an empty one (a referee's unlink). A line written before field 11 existed has 11
separators and no chips. A group without a lap count still writes the empty laps field, so every
later field stays in place. Readers that exist:

- FinishProtocolGeneratorPython (`StartProtocolElement.from_line`) reads fields 0-9 by index and
  ignores anything after them, fields 10 and 11 included.
- WindowsChronometerPython and ChronometerAndroid read field 0 and, for chip timing, field 11
  (their `specs/001-event-sources/`).
- The site stores uploaded lines as opaque strings (up to 2000 characters each) and returns them
  to FinishProtocolGenerator.

## Numbers, delays, duplicates

- **Get number** picks the lowest free bib in the group's range (`bib_from-bib_to` from the site,
  or typed). Bibs used in the protocol list are taken; so are those in the open list unless
  "Use all numbers" is ticked. A line of N > 1 stages with a numeric bib takes `number` ..
  `number + N - 1` wherever its bib is taken; a stage field that is no count above 1 takes the
  bib alone.
- **AutoShift** sets the delay to `(number - first number) * delay per number`, never below zero:
  as a line is opened, by "Get number", as a number is typed and as another group is picked; a
  group that gives no delay leaves the line's own. A delay typed by hand, or set by "Current time"
  or "Clear shift", stays until the line is added; then the field is at zero for the next rider,
  with AutoShift off too (the maintainer, 2026-12-24). A group range may carry its own
  `range#first#delay` override.
- **Duplicates**: every save checks the protocol list for a repeated bib (field 0) and a repeated
  site registration (field 10); "Check names" and "Check mail" check fields 1 and 8 on demand. A
  repeat is reported; the first repeat whose stage fields are equal is selected in the list, and of
  two lines with one registration the one still without a bib, else the older. An empty field is no
  repeat; "Check mail" compares the comment's first word, after any leading spaces or tabs. Chip
  problems, a chip bound to two different bibs among them, are named in a second indicator without
  moving the selection (see Timing chips).
- **Unpaid** (the maintainer's design): a rider who has not paid is saved and copied into the protocol list
  with `NOT_PAID` for a bib and all his data, so at the desk only the money is left to take and a number to
  give. Two lines with it repeat no bib.
- **Merge from site** matches a line by its site reference; two registrations of one person stay
  two lines. A line of the open list it matches takes the registration as the site has it now -- the name, the
  category and its laps, the payment (`NOT_PAID` goes and comes), the year, team, city and comment --; its number,
  stage, delay and chips stay, and so does what the site leaves blank; the message counts the lines it changed (the
  maintainer, 2026-12-24). The `(last name, first name, year)` key only links an old unreferenced line when it is
  the single match, otherwise the line is added and reported as ambiguous. A reference on two
  protocol lines lights the duplicate warning like a repeated bib. **Replace from site** clears the open list first. Both sync groups and their bib
  ranges, keeping a local AutoShift override (Merge also where the site changed the group's laps, or its name but not its bibs; a group
  the site gives no bibs is known by its waiting riders), and leave the protocol list as it is: riders in it with another lap
  count than their group has on the site now -- a race shortened on its day -- are named by group in the message.

## Files

- **Backup** `data/spm_backup.txt`, rewritten on every save, plus a timestamped copy in
  `temp/spm<unix time>.txt`. Sections in order: open list, protocol list, groups, number ranges,
  RegExp From, RegExp To, FTP, HTTP (site URL and token), then optional tags `StartProtocolFile`,
  `UseAllNumbers`, `AutoShift`, `FirstNumber`, `DelayPerNumber`, `DeviceId`, `ClientRevision`,
  `AutoSend`. Tags are read back in this order, so a new one goes last. Loading reads a file
  that begins with FF FE or FE FF as UTF-16 (Notepad's "Unicode", "UTF-16 LE" and "UTF-16 BE",
  `>` in Windows PowerShell 5.1); any other it tries as UTF-8, a byte order mark in front of it
  skipped (Notepad before Windows 10 1903 writes one, a later Notepad on "UTF-8 with BOM"), then
  cp1251, then Latin-1. A backup that cannot be written (a full disk) is said in a warning and
  the save goes on; closing then asks whether to exit anyway. The protocol file's path is written from the
  program's folder, out of it too (`../lists/start.txt`), so a folder copied for the next race uses its own
  file; a file on another drive or volume keeps its whole path (`app.paths.portable_path`; the maintainer,
  2026-12-24).
- **Start protocol file**: the protocol list, one line per competitor, UTF-8; it can be pushed to
  an FTP server as well. A file that cannot be written (read-only, held open by Excel, its folder
  gone, a full disk) is said in a warning: the save goes on and the Auto upload is still queued,
  and Upload (FTP) then sends nothing.

## Site exchange

- `GET /api/v1/participants/?competition_token=...&include_unpaid=true` returns registrations and
  categories; `participant_to_open_line()` keeps each registration's `id` as `r<id>` in field 10.
- The form's "Site entry" field shows and edits it; saving a rider clears it for the next one, and
  "Join Team" adds the joined rider's reference and keeps the team's already issued bib,
  including with AutoShift enabled, and its start delay unless AutoShift gives one by the bib.
  Text field separators (`#` and line breaks) become spaces before serialization,
  including category names, so supplied text cannot shift the registration reference.
- `POST /api/v1/start-list/` sends the protocol list as `items` with `device_id` and an increasing
  `client_revision`; the site keeps one snapshot per device and answers 409 to a stale one. A try
  that never left, for want of a network, does not raise the counter; the same list tried again
  after an answer was lost goes at the revision it had, which the site takes.
- A 409 means the site holds this device's list at a revision the counter has not passed (Load
  backup puts the counter back). The counter then takes the site's revision -- the one the 409
  names, else this device's in `GET /api/v1/start-list/` -- plus one, is saved, and the list is
  sent again at once, once, so the desk's current list goes through. A refusal is shown in the
  site's own words (`HTTP 409: A newer start list (revision 113) is already stored`).
- That is done once for a list loaded (at the start, by Load backup). Once the site has taken the
  list, a 409 under the same site, token and device id is another computer's newer list: a folder
  copied for a second desk carries the id along. The counter then stays where it is, so no retry
  climbs past the other's revision and replaces its list, and the referee is told to clear the
  Device ID field, which gives this computer an id of its own.
- With **Auto** ticked, edits are sent 2 seconds after the last one; a failure is shown under the
  button and retried every 15 seconds. The backup is written before every send, and nothing
  is sent while it cannot be: the backup, not the site, is the record of the list. A send runs in
  a thread of its own, one at a time, so a slow link never stops the window; the button, Load
  backup and closing wait for the one under way.

## Timing chips

- The form's "Chips" field shows and edits field 11. Commas and semicolons separate ids; spaces and
  punctuation inside an id are dropped, and ids are kept upper case without repeats. When cleaning
  dropped something inside an id, the first Save shows the ids as they will be saved and the second
  saves them. Enter in the field adds a separator at the cursor, for desk readers that end each id
  with Enter.
- An id with a letter or digit outside ASCII -- a Cyrillic look-alike typed with the Russian
  layout, a Roman numeral -- stops the save: a message names it and every form field keeps what was
  typed. Other characters are made plain (any space, a full-width letter or comma) or dropped like
  punctuation, and a drop is shown before saving.
- Opening a registration (open list, pasted registration form) adds the ids typed since the form
  last filled the field to the line's own, and says so; opening a protocol line for a correction
  shows its own chips and says the typed ones were not added. Chips the form fills in end with a
  separator, ready for the next scan.
- Saving a rider clears the field for the next one; "Add into team" adds the member's chips as the
  next rider, after a semicolon, and a member without chips as an empty place. On a line with
  N > 1 stages and a numeric bib, the k-th rider's chips belong to bib + k, as
  FinishProtocolGenerator and the site number stage riders.
- "Open competitors list" loads lines as they are and names those whose chip field has any
  character outside ASCII, to be fixed through the form. In the protocol list such a line, or a
  relay rider with chips past the last stage, lights "CHIP IDS NEED A FIX! (line N)"; a chip bound
  to two bibs lights "ONE CHIP ON TWO BIBS! (line N)". The selection is left alone.
- Find searches a line without its chip field, so a fragment of a hex EPC never matches a bib or a
  name; a whole chip id of eight characters or more, scanned or typed into Find, finds the rider
  who carries it (a shorter query is a bib or a name).
- Copies keep the field as they keep every field: open to protocol, the backup, the start protocol
  file, FTP and the start list upload. A line from the site arrives with an empty field, and a merge
  never changes the chips of a line it already has.

## Features

- [001-registration-references](../001-registration-references/spec.md): field 10.
- [002-chip-ids](../002-chip-ids/spec.md): field 11.
