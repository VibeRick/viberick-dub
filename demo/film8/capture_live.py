"""Record the deployed studio doing a real job, start to finish (headless Chrome, no mouse taken over).

uv run --no-project --with playwright python demo/film8/capture_live.py <youtube url> <out dir> [site] [token file]
Writes <out>/live.webm (real time), <out>/marks.json (seconds at which things happened) and stills in <out>/stills.
"""
import json, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright

url, out = sys.argv[1], Path(sys.argv[2])
site = sys.argv[3] if len(sys.argv) > 3 else "https://viberick-dub.web.app"
token_file = Path(sys.argv[4]) if len(sys.argv) > 4 else None
(out / "stills").mkdir(parents=True, exist_ok=True)
marks = {}
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", args=["--autoplay-policy=no-user-gesture-required"])
    ctx = b.new_context(viewport={"width": 1920, "height": 1080}, record_video_dir=str(out), record_video_size={"width": 1920, "height": 1080})
    pg = ctx.new_page()
    t0 = time.time()
    mark = lambda k: marks.__setitem__(k, round(time.time() - t0, 2))
    save = lambda: (out / "marks.json").write_text(json.dumps(marks))
    pg.goto(site + "/", wait_until="domcontentloaded")
    pg.wait_for_timeout(3500); mark("home")
    pg.locator("#try").scroll_into_view_if_needed(); pg.wait_for_timeout(1200)
    pg.locator("#url").click(); mark("type")
    pg.locator("#url").type(url, delay=45); pg.wait_for_timeout(900); mark("typed")
    pg.locator("#go").click(); mark("submit")
    pg.wait_for_url("**job=**", timeout=60000); mark("studio")
    marks["job"] = pg.url.split("job=")[1].split("&")[0]
    if token_file:
        token_file.write_text(pg.evaluate("j => localStorage.getItem('dub-token:' + j) || ''", marks["job"]))
    save()
    last, shot = "", 0
    while time.time() - t0 < 12 * 60:
        st = pg.locator("#j-status").inner_text().strip()
        stage = st.split(" · ")[0]
        if stage != last:
            marks.setdefault("status", []).append([round(time.time() - t0, 1), st]); last = stage; save()
        if time.time() - shot > 45:
            shot = time.time(); pg.screenshot(path=str(out / "stills" / f"{int(time.time() - t0):04d}.png"))
        if st.upper().startswith(("FINISHED", "DONE", "PARTIAL", "JOB FAILED", "ERROR")):
            break
        pg.wait_for_timeout(2000)
    mark("done"); pg.wait_for_timeout(5000); pg.screenshot(path=str(out / "stills" / "done.png"))
    if pg.locator("#show-fixed").count():
        pg.locator("#show-fixed").click(); mark("show_fixed"); pg.wait_for_timeout(7000); pg.screenshot(path=str(out / "stills" / "fixed.png"))
    pg.locator("#tab-agent").click(); mark("agent"); pg.wait_for_timeout(5000); pg.screenshot(path=str(out / "stills" / "agent.png"))
    mark("end"); save()
    ctx.close(); b.close()
vid = sorted(out.glob("*.webm"), key=lambda f: f.stat().st_mtime)[-1]
vid.rename(out / "live2.webm")
print(json.dumps(marks))
