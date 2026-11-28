"""Put native.json into web/showcase.js and web/index.html."""
import html, json, re
from pathlib import Path

HERE = Path(__file__).parent  # native.json is written here by native_build.py
WEB = Path.home() / "Code/hackathons/ai-builder-cup-2026/viberick-dub-gpu/web"
OUT = Path.home() / "Code/hackathons/ai-builder-cup-2026/sync-research/native/out"
N = json.loads((HERE / "native.json").read_text())
LN = {"en": "English", "zh-Hans": "中文", "ms": "Melayu", "ta": "தமிழ்", "hi": "हिन्दी", "ja": "日本語", "es": "Español"}
dirs = {"en": "x_ko_en", **{l: f"z_ko_{l}" for l in LN if l != "en"}}
R = {l: json.loads((OUT / d / "result.json").read_text()) for l, d in dirs.items()}
e = html.escape
js = (WEB / "showcase.js").read_text()
page = (WEB / "index.html").read_text()


def sub(text, pat, new, count=1, flags=re.S):
    out, n = re.subn(pat, lambda m: new, text, count=count, flags=flags)
    assert n == count, pat[:80]
    return out


# --- hero
D = json.loads(re.search(r"^const D = (.*);$", js, re.M).group(1))
D["hero"]["tracks"] = N["tracks"]
js = sub(js, r"^const D = .*;$", "const D = " + json.dumps(D, ensure_ascii=False) + ";", flags=re.M)
js = sub(js, r"const cuts = \[[^\]]*\]", f"const cuts = [0, {round(N['tracks'][0]['cues'][1][0] - .05, 2)}]")
js = js.replace("const k = loop * 3 + s;", "const k = loop * cuts.length + s;")

# --- placement lanes (first 70 s, English)
js = sub(js, r"const real = \[\[.*?\]\], span = [\d.]+;", "const real = " + json.dumps(N["real"]) + ", span = 70.5;")

# --- the run log: measured step times of the Gemini 4 engine, languages in parallel
direct = 20.0
ev = [[0.0, "run", "fetch", "3:00 of “코딩 몰라도 클로드 코드로 홈페이지 만들기”, with the creator's recorded consent", "", {}],
      [0.0, "chirp", "chirp 3", f"{N['words']} words timed, speakers labelled", "", {}],
      [0.0, "sep", "separate", "Voice lifted off the music bed", "", {}],
      [direct, "gemini", "watch", "Gemini 4 watched the clip and grouped the words into whole thoughts. Tone: " + N["tone"].lower(), "", {}],
      [direct, "gemini", "names", "Heard “파이플릭” and “클라우드 코드”. Wrote “VibeRick” and “Claude Code”, from the screen", "fix", {}]]
for l, r in R.items():
    s, st = r["summary"], r["summary"]["step_sec"]
    t = direct + st["3 translate"]
    cul = [c["what"].split(" (")[0] for c in r["note"]["culture"]][:2]
    ev.append([t, "gemini", "note", f"{LN[l]}: director's note ({', '.join(cul)}), then {len(r['lines'])} lines translated once", "", {}])
    rounds = {x["round"]: x for x in s["rounds"]}
    p = rounds.get("pace")
    t += st["4 speak"]
    if p:
        ev.append([t, "tts", "measure", f"{LN[l]}: dub runs {round(p['whole_before'] * 100)}% of the speaker's time. All {p['spoken']} lines again, slower: {round(p['whole_after'] * 100)}%", "", {"takes": len(r["lines"]) + p["spoken"]}])
        t += p["speak_sec"]
    for k in (1, 2):
        x = rounds.get(k)
        if not x:
            continue
        t += st.get(f"5 rewrite r{k}", 0)
        ev.append([t, "gemini", "rewrite", f"{LN[l]}: {x['rewritten']} line{'s' if x['rewritten'] != 1 else ''} rewritten from measured seconds, {x['kept']} kept: {round(x['whole_after'] * 100)}%", "fix", {"takes": x["spoken"], "kept": x["kept"]}])
for l, r in R.items():
    s = r["summary"]
    t = direct + sum(s["step_sec"].get(k, 0) for k in ("3 translate", "4 speak", "5 rewrite r1", "5 rewrite r2")) + sum(x["speak_sec"] for x in s["rounds"]) + 6
    ev.append([round(t, 1), "gcs", "mix", f"{LN[l]}: {s['in_range']} of {len(r['lines'])} lines on time, {round(s['dub_over_goal'] * 100)}% of the speaker's time filled. MP4, M4A, SRT, VTT", "ok", {}])
ev.sort(key=lambda x: x[0])
tot = sum(x["summary"]["tts_calls"] for x in R.values())
kept = sum(x["kept"] for r in R.values() for x in r["summary"]["rounds"] if x["round"] != "pace")
ev.append([ev[-1][0] + 1, "gcs", "done", f"Finished. {len(R)} languages, {tot} takes spoken and measured, {kept} rewrites kept", "ok", {}])
ev = [[round(x[0], 1), *x[1:]] for x in ev]
js = sub(js, r"^const RUN = .*;$", "const RUN = " + json.dumps(ev, ensure_ascii=False) + ";", flags=re.M)
js = js.replace("// The agent's real run (job ObxjRToDAa0-ad1a91), taken from its Firestore events: [seconds after download, node, tag, text, kind].",
                "// The Gemini 4 engine on the same video: measured step times per language, languages in parallel. [seconds after Chirp, node, tag, text, kind, counts].")
js = js.replace('document.getElementById("run-bad").textContent = upto.filter(e => e[4] === "bad").length;',
                'document.getElementById("run-bad").textContent = upto.reduce((n, e) => n + (e[5]?.takes || 0), 0) + upto.filter(e => e[2] === "note").length * 0;')
js = js.replace('document.getElementById("run-fix").textContent = upto.filter(e => e[4] === "fix").length;',
                'document.getElementById("run-fix").textContent = upto.reduce((n, e) => n + (e[5]?.kept || 0), 0);')
js = js.replace('`${upto.filter(e => e[2] === "mix").length} / 4`', f'`${{upto.filter(e => e[2] === "mix").length}} / {len(R)}`')
page = page.replace("<p>A three-minute Korean video into four languages, as logged to Firestore.</p>",
                    f"<p>A three-minute Korean video into {len(R)} languages. Real step times, languages in parallel.</p>")
page = page.replace('<span>after the download</span>', '<span>after Chirp</span>')
page = page.replace('<dd id="run-ok">0 / 4</dd>', f'<dd id="run-ok">0 / {len(R)}</dd>')

# --- walk panel 1: heard vs written
en = R["en"]["lines"]
heard = "".join(f'<li><time>{int(x["at"] // 60)}:{int(x["at"] % 60):02d}</time><span><s lang="ko">{e(x["said"])}</s><b lang="ko">{e(x["text"])}</b></span></li>' for x in en[1:4])
p1 = f'''<div class="wp" role="tabpanel">
            <p class="wp-k">What Chirp heard (struck), and the line Gemini 4 wrote after watching</p>
            <ol class="heard native">{heard}</ol>
            <div class="briefcard">
              <p class="wp-k">Gemini 4’s read of the video</p>
              <p>“{e(N['context'])}”</p>
              <small>Tone for every voice: {e(N['tone'].lower())}. It returns word numbers, never times: the seconds come from Chirp.</small>
            </div>
            <p class="wp-f"><b>{N['words']}</b> words timed <b>{len(en)}</b> lines, each a whole thought <b>1</b> speaker</p>
          </div>'''
def panel(page, start_marker, new):
    a = page.index(start_marker); a = page.rindex('<div class="wp"', 0, a)
    b = page.index('<div class="wp', a + 10)
    return page[:a] + new + "\n          " + page[b:]
page = panel(page, 'Heard in the first 20 seconds', p1)

# --- panel 2: one sentence, every language, fill bar = spoken / speaker's seconds
s0 = N["src_line"]
goal = round(s0["end"] - s0["at"], 1)
fits = "".join(f'<li><span class="lg">{e(LN[x["lang"]])}</span><span class="tx" lang="{x["lang"]}">{e(x["text"])}</span><span class="fitbar"><i style="width:{min(100, x["dur"] / x["goal"] * 100):.0f}%"></i></span><time>{x["dur"]:.1f} s</time></li>' for x in N["same"])
p2 = f'''<div class="wp" role="tabpanel" hidden>
            <p class="wp-k">One sentence, said in {goal} seconds</p>
            <p class="srcline" lang="ko">{e(s0["text"])}</p>
            <ol class="fits">{fits}</ol>
            <p class="wp-f">Each bar is the {goal} seconds the speaker talks. Every version fills {min(round(x["dur"] / x["goal"] * 100) for x in N["same"])}–{max(round(x["dur"] / x["goal"] * 100) for x in N["same"])}% of it.</p>
          </div>'''
page = panel(page, '<p class="wp-k">One sentence, said in', p2)

# --- panel 3: the same sentence played in every language
btn = lambda f, name, small, lang="": f'<button type="button" data-a="showcase/same/{f}.m4a"><i></i><span><b{f" lang=" + chr(34) + lang + chr(34) if lang else ""}>{e(name)}</b><small>{small}</small></span></button>'
same = btn("ko", "한국어", "original", "ko") + "".join(btn(x["lang"], LN[x["lang"]], "dub", x["lang"]) for x in N["same"])
page = sub(page, r'<p class="wp-k">The same sentence, five times\. Press play on each\.</p>\s*<div class="same">.*?</div>',
           f'<p class="wp-k">The same sentence, {len(N["same"]) + 1} times. Press play on each.</p>\n            <div class="same">{same}</div>')

# --- panel 4: one line, every take measured
h = N["hack"][0]
bars = []
labels = {0: "First take", "pace": "Whole dub slower", 1: "Rewrite 1", 2: "Rewrite 2"}
for k, tk in enumerate(h["takes"]):
    bars.append(f'<li style="--d:{k * .35:.2f}s"><span class="tk-n">{labels.get(tk["round"], "Take")}</span><span class="tk-bar"><i style="--w:{min(100, tk["seconds"] / h["goal"] * 100):.1f}%"></i></span><time>{tk["seconds"]:.1f} s</time><q>{e(tk["text"])}</q></li>')
summ = R["en"]["summary"]
p4 = f'''<div class="wp" role="tabpanel" hidden>
            <p class="wp-k">Line {h["id"] + 1} of the English dub. The speaker talks for {h["goal"]:.1f} s.</p>
            <ol class="tk" style="--goal:{h['goal']}">{''.join(bars)}</ol>
            <p class="wp-f"><b>{summ["rounds"][0]["whole_before"] * 100:.0f}% → {summ["dub_over_goal"] * 100:.0f}%</b> of the speaker’s time, whole dub <b>{sum(x["kept"] for x in summ["rounds"] if x["round"] != "pace")}</b> rewrites kept, each one measured</p>
          </div>'''
page = panel(page, 'Line 5 of the English dub. Press play on both.', p4)

(WEB / "showcase.js").write_text(js)
(WEB / "index.html").write_text(page)
print("patched", len(ev), "run events")
