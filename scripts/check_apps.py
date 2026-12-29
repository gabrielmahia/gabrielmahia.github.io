"""Weekly check of the deployed Streamlit apps.

1. Each address must exist. Streamlit answers 404 for an address with no app; a running or sleeping app answers 200.
2. Every page of every app must open. Streamlit answers 200 even when a page shows an error, so the code is
   fetched and each page is opened once with Streamlit's own test tool, as a visitor with no secrets.

A pass does not prove that the live copy runs the newest code, or that anything behind a button works.
Usage: python scripts/check_apps.py [--addresses-only]
"""
import http.cookiejar
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

# repository, address, main file. Taken from the Streamlit dashboard on 29 December 2026.
APPS = [
    ("afya-ai", "afyaai", "app.py"), ("bajeti-ai", "bajeti", "app.py"), ("biashara-ai", "biashara", "app.py"),
    ("budget-sentinel", "hesabu", "app.py"), ("jumuia", "jumuia", "app.py"), ("civic-decoder", "macho-ya-wananchi", "app.py"),
    ("dagoretti-community-hub", "dagoretti-high-school-community-app", "app.py"), ("daraja-ai", "darajaniai", "app.py"),
    ("dawa-ai", "dawahapa", "app.py"), ("diaspora-ai", "diasporaai", "app.py"), ("floodwatch-kenya", "floodwatch-kenya", "app.py"),
    ("gospelmap", "gospelmap-global", "app.py"), ("hati-ai", "hatiniai", "app.py"), ("hela", "helaismoney", "app.py"),
    ("jibu", "jibuyangu", "app.py"), ("kazi-ai", "kaziniai", "app.py"), ("kenya-agui", "aguikenya", "demo_app.py"),
    ("landwatch", "hifadhi", "app.py"), ("mazao-intel", "juamazao", "app.py"), ("ongea-ai", "semanami", "app.py"),
    ("openresilience", "wapimaji", "app.py"), ("remit-ai", "tumapesanaai", "app.py"), ("remit-lens", "tumapesa", "app.py"),
    ("sacco-scout", "chaguasacco", "app.py"), ("saccoai", "saccoai", "app.py"), ("shamba-ai", "shambaniai", "app.py"),
    ("shule-ai", "shuleniai", "app.py"), ("taarifa-ai", "taarifaai", "app.py"), ("tafsiri-ai", "tafsirihii", "app.py"),
    ("afyanipoa", "afyanipoa", "app.py"), ("hakiyangu", "hakiyangu", "app.py"), ("kenya-nowcast", "kenya-nowcast", "app.py"),
    ("kilimo-bima", "kilimo-bima", "app.py"), ("portfolio-pulse", "ikomfuko", "app.py"), ("shamba", "shamba", "app.py"),
]
ADDRESS_ONLY = [("quantum-maestro", "easystocktrader")]   # address checked, code not opened here

OPEN_PAGE = """
import sys
from streamlit.testing.v1 import AppTest
at = AppTest.from_file(sys.argv[1], default_timeout=90).run()
for e in at.exception:
    print((e.message or str(e))[:200].replace(chr(10), " "))
sys.exit(1 if at.exception else 0)
"""


def address_status(name: str) -> int:
    """Streamlit redirects through a cookie step, so a cookie jar is needed to reach the real answer."""
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    for attempt in range(3):
        try:
            with opener.open(f"https://{name}.streamlit.app/", timeout=30) as r:
                return r.status
        except urllib.error.HTTPError as e:
            if e.code < 500:
                return e.code
        except OSError:
            pass
        time.sleep(5 * (attempt + 1))
    return 0


def check_code(repo: str, main: str, tmp: Path) -> list[str]:
    d = tmp / repo
    c = subprocess.run(["git", "clone", "-q", "--depth", "1", f"https://github.com/gabrielmahia/{repo}.git", str(d)], capture_output=True, text=True)
    if c.returncode:
        return ["could not fetch the code"]
    venv = tmp / f"{repo}-env"   # each app gets its own packages, as on Streamlit
    subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True)
    py = str(venv / "bin" / "python")
    req = ["-r", "requirements.txt"] if (d / "requirements.txt").exists() else ["streamlit"]
    i = subprocess.run([py, "-m", "pip", "install", "-q", "--disable-pip-version-check", *req], cwd=d, capture_output=True, text=True)
    if i.returncode:
        return ["packages did not install: " + i.stderr.strip().splitlines()[-1][:200]]
    bad = []
    for page in [d / main, *sorted((d / "pages").glob("*.py"))]:
        try:
            r = subprocess.run([py, "-W", "ignore", "-c", OPEN_PAGE, str(page)], cwd=d, capture_output=True, text=True, timeout=180, env={"PATH": "/usr/bin:/bin", "PYTHONPATH": str(d), "HOME": str(tmp)})
        except subprocess.TimeoutExpired:
            bad.append(f"{page.name}: took more than 3 minutes to open")
            continue
        if r.returncode:
            bad.append(f"{page.name}: {(r.stdout.strip() or r.stderr.strip()[-200:])}")
    subprocess.run(["rm", "-rf", str(venv)])
    return bad


def main() -> int:
    problems = []
    for repo, name, *_ in APPS + ADDRESS_ONLY:
        code = address_status(name)
        if code != 200:
            problems.append(f"{repo}: https://{name}.streamlit.app answered {code or 'nothing'}")
    print(f"{len(APPS) + len(ADDRESS_ONLY)} addresses checked", flush=True)
    if "--addresses-only" not in sys.argv:
        with tempfile.TemporaryDirectory() as t:
            for repo, _, main_file in APPS:
                found = check_code(repo, main_file, Path(t))
                print(("FAIL  " if found else "ok    ") + repo, *found, sep="\n        " if found else "", flush=True)
                problems += [f"{repo}: {p}" for p in found]
    print(f"\n{len(problems)} problem(s)", *problems, sep="\n  ")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
