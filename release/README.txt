gphotos-backup-v2: move photos from one Google Photos account to another
==========================================================================

What it does
------------
It frees up space in your MAIN Google Photos account (the one your phone
syncs to) by moving new photos and videos to a second, BACKUP account. A copy
is also kept on this computer.

Each run:
  1. Downloads every photo/video taken since a date you choose to this
     computer (originals, in YEAR/MONTH folders).
  2. Shares them to the backup account through a shared album, and saves them
     into the backup account's own album.
  3. Moves a photo to the MAIN account's Trash only once it's safely on the
     computer AND in the backup account's album.

Photos you want to keep in MAIN: put them in an album called "_Keep It" (or
in any album of your own). Those are never deleted from MAIN; they're still
copied.

It works through the normal photos.google.com website in Google Chrome, as if
you clicked through it yourself. No passwords are stored by the tool and no
Google Cloud setup is needed: you sign in to each account once in a Chrome
window it opens.

Requirements
------------
- Windows 10/11 (64-bit), or Linux 64-bit (x86_64).
- Google Chrome installed (or Chromium). If it's somewhere unusual, set the
  environment variable GPHOTOS_CHROME to the path of chrome / chrome.exe.
- Two Google accounts: MAIN and BACKUP. The backup account needs enough
  storage for the photos you move.
- Google Photos shown in English is assumed (the tool asks for English pages).

Install
-------
Windows:
  1. Unzip gphotos-backup-v2-windows-x64.zip into its own folder, e.g.
     C:\gphotos-backup
  2. Open that folder, click the address bar, type  cmd  and press Enter.
     Use the commands below with  gphotos-backup-v2.exe  in that window.
  3. Windows may warn that the program is from an unknown publisher (it isn't
     signed). Choose "More info" -> "Run anyway" if you trust the sender.

Linux:
    unzip gphotos-backup-v2-linux-x86_64.zip -d ~/gphotos-backup
    cd ~/gphotos-backup
    chmod +x gphotos-backup-v2

Keep the program in its own folder: its settings file and the two Chrome
sign-in folders are created next to it.

Below, commands are written for Linux (./gphotos-backup-v2). On Windows use
gphotos-backup-v2.exe instead, e.g.  gphotos-backup-v2.exe run --dry-run

One-time setup
--------------
1. Write the settings file, then edit it (Notepad is fine):
       ./gphotos-backup-v2 init
   This creates backup_v2.toml. Check at least:
     since        = only photos taken on/after this date are moved
     archive_dir  = where the computer copy goes
                    (on Windows e.g. archive_dir = "C:/Users/you/Pictures/gphotos-archive",
                     with forward slashes)
     keep_album, transfer_album, backup_album = album names (defaults below)

2. Sign in (a Chrome window opens each time; sign in, then close it):
       ./gphotos-backup-v2 login-main      # the MAIN account
       ./gphotos-backup-v2 login-backup    # the BACKUP account

3. In Google Photos, by hand:
   - MAIN account: create an album named "_To Backup" and share it with the
     BACKUP account's email (Share -> enter the email).
   - BACKUP account: open the invite and JOIN the shared album. Then create
     an album of its own named "From main".
   - MAIN account (optional): create "_Keep It" for photos that must stay.

4. Check the setup:
       ./gphotos-backup-v2 check

Use
---
    ./gphotos-backup-v2 run --dry-run    # shows what it would do; changes nothing
    ./gphotos-backup-v2 run              # does it
    ./gphotos-backup-v2 status           # what has been done so far

Run it every day automatically (default 02:00):
    ./gphotos-backup-v2 install-schedule --time 02:00
    ./gphotos-backup-v2 uninstall-schedule
  Linux: a systemd user timer. Windows: a Task Scheduler task named
  "gphotos-backup-v2" that runs while you're signed in to Windows (the
  computer must be on at that time; it doesn't wake it up).

The first run can take a while; later runs only handle new photos. The log is
in the archive folder: .gphotos_backup_v2.log

Safety
------
- Nothing is deleted from MAIN unless its copy is confirmed on the backup
  album and the computer copy checks out. Deleted items go to MAIN's Trash,
  where Google keeps them for 60 days.
- Photos in "_Keep It" or in any other album are never deleted from MAIN.
- If anything looks wrong (signed out, page changed, a copy missing), it
  makes no deletions and tells you (a desktop notification, and the log).
- Try "run --dry-run" first.

Privacy
-------
The two folders .gphotos_browser_profile and .gphotos_browser_profile_backup
hold your Google sign-ins. Don't share or upload them: anyone with a copy can
open those accounts.

Source code: https://github.com/patfinder/gphotos-sync
