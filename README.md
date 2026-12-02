# gphotos-sync

## Scheduled backup: phone → main account → computer → backup account (`gphotos_backup.py`)

```
Phone ──(Google Photos app sync)──▶ MAIN account
   1. browser: download originals of everything taken since `since` ──▶ COMPUTER (archive)
   2. Photos API: upload each file, confirm it arrived                ──▶ BACKUP account
   3. browser: move to Trash in MAIN, only if in no album and both copies are verified
```

Photos in **any album** (e.g. `_Keep It`) stay in the main account. They're
still backed up to the computer and the backup account. Photos kept because
of an album other than the keep album are listed in the log for review.

### One-time setup

1. **Install:** `pip install -r requirements.txt` (Google Chrome must be
   installed).
2. **OAuth client for the backup account:** in the
   [Google Cloud Console](https://console.cloud.google.com/), enable the
   **Photos Library API**, create an **OAuth client ID** of type **Desktop
   app**, and save its JSON as `client_secret.json` here.
   - On the OAuth consent screen, set **Publishing status: In
     production**. In "Testing" status Google expires the authorization
     after 7 days, which would break the schedule every week.
   - A personal, unverified app works fine; you'll see an "unverified app"
     warning once when authorizing.
3. **Settings:** `python gphotos_backup.py init`, then edit `backup.toml`:
   - `archive_dir`: where the computer copy goes;
   - `since`: back up photos taken on or after this date;
   - `keep_album`: defaults to `_Keep It`.
4. **Sign in to the MAIN account:** `python gphotos_backup.py login-main`.
   Sign in in the Chrome window that opens, then press Enter.
5. **Authorize the BACKUP account:** `python gphotos_backup.py
   auth-backup`. Sign in with the **backup** account in the browser tab.
6. **Try it:**
   - `python gphotos_backup.py run --dry-run` lists what would be
     downloaded and trashed;
   - `python gphotos_backup.py run` does it;
   - `python gphotos_backup.py status` shows the totals.
7. **Schedule it:** `python gphotos_backup.py install-schedule` sets up a
   daily run at 02:00 (`--time HH:MM` to change). A run missed while the
   computer was off happens at the next login. `uninstall-schedule`
   removes it.

### How it stays safe unattended

- **No prompts.** If the main account's sign-in expires, the backup
  account's authorization fails, Chrome can't start, or an upload or
  download fails, the run records a **problem** in
  `<archive>/.gphotos_backup.log` and sends a **desktop notification**.
  It never guesses.
- **When a photo is trashed from the main account.** Only when all of
  these hold:
  - its files on the computer re-hash to the recorded SHA-256;
  - every file was uploaded and confirmed in the backup account;
  - it isn't on the keep album's page;
  - its info panel loads and lists no album.

  If the panel doesn't load, the photo is kept. Before the first deletion
  of each run, the album check is tested on photos known to be in the keep
  album. If that test fails, the run deletes nothing (backups still
  happen).
- **Resumable.** Every step is recorded in
  `<archive>/.gphotos_backup_state.jsonl`, so a failed or interrupted run
  is completed by the next one. Two runs can't overlap.
- **Coverage:** each run looks at everything taken since `since`, so
  photos that reach the main account late are still caught.
- **Requirements while it runs:** the computer must be on and you must be
  logged in (the screen can be locked). A Chrome window opens during the
  run.

### Logs in Grafana (Loki)

With `loki_url` set in `backup.toml` (the default template uses
`http://127.0.0.1:3100`), every log line is also pushed to Loki, alongside
the log file. Labels: `service="gphotos-backup"`, `level="info"` or
`"error"` (problems), and `dry_run="true"` on dry runs. Each line is JSON
(`{"msg": …}`); the end-of-run summary also carries `event="summary"` and
the counts (`downloaded`, `uploaded`, `trashed`, `kept_in_keep_album`, …).

In Grafana → Explore → Loki:

```logql
{service="gphotos-backup"}                                  # everything
{service="gphotos-backup", level="error"}                   # problems only
{service="gphotos-backup"} | json | event="summary"         # one line per run
sum by (level) (count_over_time({service="gphotos-backup"}[1d]))
```

If Loki is down, the run carries on: after one failed push it stops
sending for the rest of that run (the log file still has everything).
`LOKI_URL` in the environment overrides the setting.

## Backup v2: move photos by sharing (`gphotos_backup_v2.py`)

```
Phone ──▶ MAIN account
   1. download originals of everything taken since `since`  ──▶ COMPUTER (archive)
   2. add each one to the shared album "_To Backup"
                     BACKUP account (joined "_To Backup")
   3. save each shared photo to its library + add it to its own album "From main"
   4. MAIN: move to Trash, only if the computer copy re-hashes, the copy is on
      "From main", and the photo is in no album except "_To Backup"
```

v2 drives **both** accounts through photos.google.com, each in its own
signed-in Chrome profile. It needs no Google Cloud project, OAuth client or
API token. It still keeps a computer copy, so the backup account isn't the
only other copy.

### One-time setup (v2)

1. `python gphotos_backup_v2.py init`, then edit `backup_v2.toml`
   (`archive_dir`, `since`, album names).
2. `python gphotos_backup_v2.py login-main`: sign in with the **main**
   account in the Chrome window that opens.
3. `python gphotos_backup_v2.py login-backup`: sign in with the **backup**
   account.
4. **In the main account** (photos.google.com or the app): create an album
   called `_To Backup`, share it with the backup account (Share → enter its
   address). Add one photo to it so the album exists.
5. **In the backup account:** open the invitation and **join** the album.
   Create an album of its own called `From main`.
6. `python gphotos_backup_v2.py check`: confirms both sign-ins and all four
   albums.
7. `python gphotos_backup_v2.py probe`: prints the buttons and menus the
   tool uses, from both accounts. If `save button found` is False or the
   menu has no "Add to album", the real site differs from what v2 expects;
   send the output so the tool can be adjusted.
8. `python gphotos_backup_v2.py run --dry-run`, then `run`.
9. `python gphotos_backup_v2.py install-schedule` (daily at 02:00). It
   refuses while the v1 schedule is installed: run
   `python gphotos_backup.py uninstall-schedule` first.

### How v2 stays safe

- A photo is matched across the accounts by its kind and its date-time to
  the second (the accounts give it different IDs). Bursts with the same
  second are counted: the backup album must hold as many copies as main has
  photos with that time.
- Every step is confirmed from the album's own page, never from clicks:
  "added to `_To Backup`" means it's on that album's page; "backed up"
  means it's on `From main`'s page.
- The info panel must list `_To Backup` and nothing else (unknown lines
  count as another album). The album check is self-tested on keep-album
  photos before the first deletion of each run.
- **After deletion:** every run checks that photos trashed in the last 30
  days are still on `From main`. If one is missing, deletions stop and
  you're notified. It can be restored from the main account's Trash (kept
  60 days), and the computer copy is still there.
- Logs: `<archive>/.gphotos_backup_v2.log` and Loki
  (`service="gphotos-backup"`), plus desktop notifications. State:
  `<archive>/.gphotos_backup_v2_state.jsonl`. v1 and v2 share a lock, so
  they never run at the same time.

## Other tools

These were built along the way; the backup tool above supersedes them for
the scheduled workflow.

- `gphotos_browser.py` works on Google Photos **directly** through
  photos.google.com in a browser (no export needed). It lists, downloads
  and optionally trashes photos/videos that are in no album and newer than
  a date.
- `takeout_sync.py` does the same from a Google Takeout export.
- `gphotos_sync.py` syncs a local folder with an album this app created
  (see its limitations below).

## Directly from Google Photos, via the browser (`gphotos_browser.py`)

```bash
pip install playwright        # plus `playwright install chromium` if you have no Google Chrome

python gphotos_browser.py login       # sign in once in the Chrome window; kept in .gphotos_browser_profile/
python gphotos_browser.py probe       # read-only check that it understands the site

# List items in no album, taken on/after 1 Nov 2026 (read-only)
python gphotos_browser.py list --since 2026-11-01
python gphotos_browser.py list --since 2026-11-01 --csv > unalbumed.csv

# Download the originals into ~/Pictures/unalbumed/YYYY/MM/
python gphotos_browser.py download --since 2026-11-01 --dest ~/Pictures/unalbumed

# ...and move each one to Google Photos Trash after its download is verified
python gphotos_browser.py download --since 2026-11-01 --dest ~/Pictures/unalbumed --delete --dry-run
python gphotos_browser.py download --since 2026-11-01 --dest ~/Pictures/unalbumed --delete
```

How it works:

1. It opens every album (yours and shared ones; `--no-shared` ignores
   shared albums) and records the ID of each item in it.
2. It scrolls your library from newest to oldest, reading each item's ID,
   type and date, and stops once it passes `--since`.
3. The result is the items from step 2 that aren't in any album.

Deletion uses the exact item it downloaded, by ID, so there's no filename
guessing. Each `--delete` run first tests its album check on a few photos
known to be in albums, and refuses to delete anything if that test fails. Before trashing, it also checks that the downloaded file is intact
(SHA-256) and that the photo's info panel doesn't list an album, and it asks
for each one unless you pass `--yes`. Progress is kept in
`<dest>/.gphotos_browser_state.jsonl`, so re-runs skip what's already done.

It needs Google Chrome (or Chromium) installed; set `GPHOTOS_CHROME` to
its path if it isn't found. Close any Chrome window still using
`.gphotos_browser_profile/` before running.

**Caveats:**

- This depends on how photos.google.com is laid out. It has been tested
  only against a mock of the site, so run `probe` first. If it reports
  `NO` anywhere, the page assumptions at the top of `gphotos_web.py` need
  adjusting. `probe --dump page.html` saves a page to help with that.
- Scanning opens every album, so a library with many large albums takes a
  while.
- It needs an English Google Photos UI, because it reads dates from tile
  labels.
- Live Photos are downloaded however Google's own Download serves them.

## From a Takeout export (`takeout_sync.py`)

Google's API can't list your whole library any more (see
`docs/design.md`), so this works from a Takeout export:

1. Go to <https://takeout.google.com>, click **Deselect all**, tick only
   **Google Photos**, choose `.zip` format, and create the export. Download
   all of the `takeout-*.zip` parts.
2. Run the script (it needs only the Python standard library):

```bash
# Preview
python takeout_sync.py --since 2024-06-01 --dest ~/Pictures/unalbumed \
    ~/Downloads/takeout-*.zip --dry-run

# Copy (into ~/Pictures/unalbumed/YYYY/MM/)
python takeout_sync.py --since 2024-06-01 --dest ~/Pictures/unalbumed \
    ~/Downloads/takeout-*.zip
```

To only **list** the matching photos and videos without copying anything
(no `--dest` needed):

```bash
python takeout_sync.py --since 2024-06-01 --list ~/Downloads/takeout-*.zip
# 2024-07-03 05:46  video    12.3 MB  VID_20240703_101010.mp4   (Photos from 2024/VID_20240703_101010.mp4)
# ...
# 812 item(s): 790 photo(s), 22 video(s), 4.1 GB total

# As CSV, for a spreadsheet
python takeout_sync.py --since 2024-06-01 --list --list-format csv \
    ~/Downloads/takeout-*.zip > unalbumed.csv
```

The list is sorted oldest first and shows the filename as Google Photos
displays it. Rows of type `motion` are the video half of a Live Photo or
motion photo (see below). `--until` and `--include-undated` apply here too; undated
items are listed last.

Options: `--until YYYY-MM-DD`, `--layout year-month|year|flat`,
`--include-undated`, `--ignore-folder NAME`, `-v` (lists the album folders
found and the undated files). An extracted Takeout folder works in place
of the zips. Re-running with a newer export only copies what's new.

### Deleting the copied photos from Google Photos (`--delete`)

Add `--delete` to move the copied photos to Google Photos **Trash**, where
they stay restorable for 60 days. Google has no API for deleting photos, so
this drives photos.google.com in a Chrome window using Playwright:

```bash
pip install playwright        # plus `playwright install chromium` if you have no Google Chrome

# Recommended first: find and verify each photo online, but delete nothing
python takeout_sync.py --since 2024-06-01 --dest ~/Pictures/unalbumed \
    ~/Downloads/takeout-*.zip --delete --dry-run

# Delete, confirming each photo (y / N / a = yes to all / q = quit)
python takeout_sync.py --since 2024-06-01 --dest ~/Pictures/unalbumed \
    ~/Downloads/takeout-*.zip --delete
```

On the first run a browser window opens. Sign in to Google there (the
sign-in is kept in `.gphotos_browser_profile/`), then press Enter in the
terminal. For each photo the script:

1. checks that the local copy still exists and matches what was copied
   (SHA-256);
2. searches Google Photos for its original filename and opens each hit;
3. accepts a hit only if its info panel shows that exact filename and the
   capture date (± 1 day for time zones);
4. skips the photo if no hit matches, or if more than one does;
5. skips photos with no known date.

The progress is recorded in `<dest>/.takeout_sync_ledger.jsonl`, so you can
stop at any time and re-run later. `--yes` skips the per-photo prompt.

**Caveats:**

- The selectors match the photos.google.com page layout that was current
  when this was written, and it was only tested against a mock site.
  Always try `--dry-run` first. If Google changes the site, it fails safe:
  photos are reported as not found, nothing is deleted.
- Album membership comes from the Takeout snapshot. If you've added a photo
  to an album since the export, it would still be deleted. Use a fresh
  export.
- The date check assumes the Google Photos UI is in English.

### Videos, Live Photos and motion photos

Videos are handled exactly like photos. iPhone **Live Photos** and Pixel
**motion photos** are one item in Google Photos but two files in Takeout
(`IMG_1.HEIC` + `IMG_1.MOV`, or `PXL_1.MP.jpg` + `PXL_1.MP`), and only the
still has a metadata file. The script pairs the video with its still, so
both get the still's date, the same album decision and the same folder.
With `--delete`, a Live Photo is only trashed once both halves are safely
copied. If it can't tell which still a video belongs to (e.g. `IMG_7.HEIC`
and `IMG_7.JPG` both next to `IMG_7.MOV`), it skips that video and blocks
deletion of both stills.

For a non-English Takeout, the timeline folders aren't named
`Photos from YYYY`. Pass e.g. `--year-folder-regex '^Fotos von \d{4}$'`.

## Album sync (`gphotos_sync.py`)

Sync a local folder with a Google Photos album:

- `download` — pulls album items that aren't in the local folder yet.
- `upload` — pushes local files that aren't in the album yet.
- `sync` — does both, in that order.

Sync is **additive only**: nothing is ever deleted, and existing remote
items are never overwritten. That's a deliberate limitation, not an
oversight — the Google Photos API doesn't support replacing a media
item's bytes or deleting from an album on behalf of the user in a way
that's safe to automate. If you edit a file locally after it's been
uploaded once, it won't be re-uploaded unless you pass `--force`.

## 1. Create OAuth credentials

1. Go to the [Google Cloud Console](https://console.cloud.google.com/),
   create a project (or reuse one).
2. Enable the **Google Photos Library API** for that project.
3. Configure the OAuth consent screen as **External** and **Testing**
   status, and add your own Google account under "Test users". (Testing
   mode gives your own account full scope access without needing Google
   to verify the app.)
4. Create an **OAuth client ID** of type **Desktop app**.
5. Download the JSON and save it as `client_secret.json` in this
   directory (or pass `--client-secret /path/to/file.json`).

## 2. Install dependencies

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## 3. Authenticate

```bash
python gphotos_sync.py auth
```

This opens a browser for the OAuth consent flow and stores a refreshable
token in `token.json`.

## 4. Sync

```bash
# Pull an existing album down to a local folder
python gphotos_sync.py download --album "Vacation 2024" --dir ./vacation

# Push local photos/videos up into an album (creating it if needed)
python gphotos_sync.py upload --album "Vacation 2024" --dir ./vacation --create

# Both directions
python gphotos_sync.py sync --album "Vacation 2024" --dir ./vacation --create

# Preview without making changes
python gphotos_sync.py sync --album "Vacation 2024" --dir ./vacation --dry-run
```

Each synced folder gets a `.gphotos_manifest.json` tracking which local
files correspond to which Google Photos media item IDs, so re-running
the command is cheap and idempotent.

## Known limitations

- **You can only upload into albums your app created.** The Photos
  Library API can't add items to an album it didn't create, even if you
  own it. If `upload`/`sync` fails on a pre-existing album, create a new
  one via `--create` instead (or let the script create it on first run).
- **No delete/overwrite sync.** See above — this tool only ever adds
  files, in both directions.
- **Duplicate filenames.** Google Photos allows multiple items with the
  same filename in one album; on download, a colliding name is
  disambiguated by appending part of the media item ID.
- **Scope/verification.** Google removed the full `photoslibrary` scope on
  2025-03-31, so this uses the `appendonly`, `readonly.appcreateddata` and
  `edit.appcreateddata` scopes. The script can only see albums and items it
  created itself; an album made in the Photos app won't be found, and
  `download` only returns items this script uploaded. For personal use, keep the OAuth consent screen in "Testing" mode with
  yourself as a test user — no Google app review is required. If you
  later want other people to use this, the app would need Google's
  verification process.

## v2 as a single binary (Linux)

```bash
./build.sh            # -> dist/gphotos-backup-v2 (PyInstaller, one file)
```

The binary needs no Python, only Google Chrome. Put it in its own folder:
`backup_v2.toml` and the Chrome sign-in folders are created next to it, and
`install-schedule` makes the timer run the binary. `release/README.txt` is
the guide shipped in the zip.
