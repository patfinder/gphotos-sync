"""End-to-end test of v2 against the fake site (tests/fake_photos_site.py).

    python tests/e2e.py                       # test the Python source
    python tests/e2e.py --exe dist/gphotos-backup-v2[.exe]   # test a built binary

Needs Playwright (pip install playwright) and Google Chrome. Runs v2 twice:
the first run must copy 16 items to the backup album and trash 9 from main
(one video shows up late on the backup album); the second must do nothing.
"""
import argparse, os, re, socket, subprocess, sys, tempfile, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", help="built binary to test (default: the source)")
    args = ap.parse_args()
    tmp = Path(tempfile.mkdtemp(prefix="gps-e2e-"))
    port = free_port()
    env = dict(os.environ, GPHOTOS_BASE_URL=f"http://127.0.0.1:{port}/", MOCK_SLOW_VIDEO="30",
               PYTHONUTF8="1")
    site_log = open(tmp / "site.log", "w", encoding="utf-8")
    site = subprocess.Popen([sys.executable, str(ROOT / "tests" / "fake_photos_site.py"), str(port)],
                            stdout=site_log, stderr=subprocess.STDOUT, env=env)
    try:
        time.sleep(2)
        os.environ.update(env)
        import gphotos_web as gw
        for prof, who in (("prof-main", "main"), ("prof-backup", "backup")):
            w = gw.PhotosWeb(str(tmp / prof), headless=True)
            w.goto(gw.BASE_URL + "login?as=" + who)
            w._settle()
            time.sleep(35)   # let Chrome write the cookie to disk before closing
            w.close()
        cfg = tmp / "t.toml"
        cfg.write_text("\n".join([
            f'archive_dir = "{(tmp / "archive").as_posix()}"',
            'since = "2026-11-01"', 'keep_album = "Trip"',
            f'main_browser_profile = "{(tmp / "prof-main").as_posix()}"',
            f'backup_browser_profile = "{(tmp / "prof-backup").as_posix()}"',
            'headless = true', 'loki_url = ""', ""]), encoding="utf-8")
        cmd = [args.exe] if args.exe else [sys.executable, str(ROOT / "gphotos_backup_v2.py")]
        results = []
        for n in (1, 2):
            r = subprocess.run(cmd + ["--config", str(cfg), "run"], env=env,
                               capture_output=True, text=True, encoding="utf-8", errors="replace")
            out = r.stdout + r.stderr
            print(f"---- run {n} (exit {r.returncode})")
            print("\n".join(l for l in out.splitlines() if "downloaded:" not in l))
            site_log.flush()
            text = (tmp / "site.log").read_text(encoding="utf-8")
            results.append((r.returncode, len(re.findall(r"^SAVED ", text, re.M)),
                            len(re.findall(r"^DELETED ", text, re.M)), out))
        (rc1, saved1, del1, out1), (rc2, saved2, del2, out2) = results
        checks = {
            "run 1 exit 0": rc1 == 0,
            "run 1 saved 16 in backup": saved1 == 16,
            "run 1 trashed 9 from main": del1 == 9,
            "run 1 no PROBLEM": "PROBLEM" not in out1,
            "run 2 exit 0": rc2 == 0,
            "run 2 changed nothing": (saved2, del2) == (saved1, del1),
        }
        for k, ok in checks.items():
            print(("PASS " if ok else "FAIL ") + k)
        return 0 if all(checks.values()) else 1
    finally:
        site.terminate()


if __name__ == "__main__":
    sys.exit(main())
