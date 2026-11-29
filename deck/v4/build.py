"""VibeRick Dub finale deck, HTML (2026-11-29).

    uv run --with qrcode python deck-html/build.py      # writes deck-html/index.html
    node deck-html/export.mjs                           # writes VibeRick-Dub-deck.pdf + png/ (one per slide)

One 1920x1080 page per slide. Story order follows film v9 (problem -> one agent -> line length -> understands -> the loop
-> production ready -> studio -> consent -> one real run on Google Cloud), laid onto the prescribed template's sections
(each slide carries its template heading as the eyebrow). Colour carries the film's meaning: graphite = the original
speaker, blue = the dub, green = fits, red = misses, grey = someone else's system.
Every number is from a real run; sources are in the footnotes and in NUMBERS.md.
"""
import html, io, json
from pathlib import Path
import qrcode, qrcode.image.svg

HERE = Path(__file__).resolve().parent
FILM = HERE.parent / "viberick-dub-gpu/demo/remotion/src/film9"
LINKS = {  # (8) update video + product last, after film v9 and the live cutover
    "github": "https://github.com/VibeRick/viberick-dub",
    "video": "https://youtu.be/SF0wdKN7E1k",
    "product": "https://viberick-dub.web.app",
}
e = html.escape


def qr(url):
    img = qrcode.make(url, image_factory=qrcode.image.svg.SvgPathImage, box_size=10, border=1)
    b = io.BytesIO(); img.save(b)
    s = b.getvalue().decode()
    return s[s.index("<svg"):]


# ---------------------------------------------------------------- real data
ry = json.loads((FILM / "rythmo.json").read_text())
film = json.loads((FILM / "film.json").read_text())
cast = json.loads((FILM / "cast.json").read_text())
loop = film["loop"]["line"]
notes = film["understand"]["notes"]

# rythmo band: Jaeho's first 19 s (ko) and the English dub, one run
def rythmo(width=1560, x0=0):
    W, win = width, 19.0
    px = W / win
    out = [f'<svg class="rythmo" viewBox="0 0 {W} 250" width="{W}" height="250">']
    out.append(f'<rect x="0" y="0" width="{W}" height="250" rx="10" fill="var(--band)"/>')
    for s in range(0, 20, 2):
        out.append(f'<line x1="{s*px:.1f}" y1="0" x2="{s*px:.1f}" y2="250" stroke="rgba(20,23,27,.07)"/>'
                   f'<text x="{s*px+5:.1f}" y="242" class="tick">{s}s</text>')
    out.append('<text x="10" y="22" class="lane">HE SAYS · 한국어</text><text x="10" y="132" class="lane" fill="var(--dub)">THE DUB · ENGLISH</text>')
    for w in ry["words"]:
        x, ww = w["s"] * px, max(6, (w["e"] - w["s"]) * px - 3)
        out.append(f'<rect x="{x:.1f}" y="76" width="{ww:.1f}" height="14" rx="3" fill="var(--src)" opacity=".22"/>')
    for l, t in zip(ry["lines"], film["understand"]["thoughts"]):
        x, spk = l["start"] * px, (l["end"] - l["start"]) * px
        txt = t["text"]
        fs = min(22, (spk - 14) / (len(txt) * 0.98))
        out.append(f'<rect x="{x:.1f}" y="32" width="{spk:.1f}" height="40" rx="5" fill="var(--src)" opacity=".10"/>'
                   f'<text x="{x+7:.1f}" y="59" class="band-ko" style="font-size:{fs:.1f}px">{e(txt)}</text>')
    for l in ry["lines"]:
        x, spk = l["start"] * px, (l["end"] - l["start"]) * px
        dw = l["dur"] * px
        pct = round(100 * l["dur"] / (l["end"] - l["start"]))
        out.append(f'<rect x="{x:.1f}" y="144" width="{spk:.1f}" height="60" rx="5" fill="none" stroke="var(--src)" stroke-dasharray="4 4" opacity=".55"/>'
                   f'<rect x="{x:.1f}" y="144" width="{dw:.1f}" height="60" rx="5" fill="var(--dub)" opacity=".12"/>'
                   f'<text x="{x+6:.1f}" y="182" class="band-en" textLength="{dw-12:.1f}" lengthAdjust="spacingAndGlyphs">{e(l["tr"])}</text>'
                   f'<text x="{x+dw-4:.1f}" y="225" class="pct" text-anchor="end">{pct}%</text>')
    out.append("</svg>")
    return "".join(out)


def take_bars(scale=92):
    goal = loop["goal"]
    labels = ["Take 1 · first draft", "Take 2 · same words, slower", "Take 3 · rewritten with the gap", "Take 4 · rewritten again"]
    rows = []
    for i, t in enumerate(loop["takes"]):
        pct = t["seconds"] / goal
        ok = pct >= 0.9
        col = "var(--fit)" if ok else "var(--miss)"
        verdict = "fits" if ok else "too short"
        rows.append(f'''<div class="take">
          <div class="take-k"><span>{labels[i]}</span><b style="color:{col}">{t["seconds"]:.1f} s · {verdict}</b></div>
          <div class="take-t">“{e(t["text"])}”</div>
          <div class="take-bar"><div class="fill" style="width:{pct*scale:.1f}%;background:{col}"></div><div class="goal" style="left:{scale}%"></div></div>
        </div>''')
    return "".join(rows)


# the real run, from the landing's Firestore log (job ObxjRToDAa0-e27c347aee8fa874)
RUN = [  # (start s, end s, row label, bar label, colour) from the job's Firestore events
    (0, 52.2, "Chirp 3", "314 words", "ai"),
    (0, 80.1, "Cloud Run GPU", "voice / music", "gpu"),
    (52.2, 79.1, "Gemini 4 watches", "20 thoughts", "ai"),
    (79.1, 94.2, "Voices cast", "voices", "ai"),
    (94.2, 118.0, "Translate × 7", "7 languages", "ai"),
    (118.0, 329.9, "Speak · measure · rewrite", "Gemini TTS · 3.5 min", "tts"),
    (329.9, 377.8, "Mix × 7", "files", "gcs"),
]


TA, TB, K = 118.0, 329.9, 0.28  # TTS span drawn at 28% scale (axis break)


def tmap(t):
    return t if t <= TA else (TA + (t - TA) * K if t <= TB else TA + (TB - TA) * K + (t - TB))


def run_timeline(W=1680, LW=250, RH=25):
    T, X0 = tmap(378.4), LW
    px = (W - LW - 10) / T
    H = len(RUN) * RH + 26
    cols = {"ai": "var(--dub)", "gpu": "var(--ink)", "tts": "var(--dub)", "gcs": "var(--fit)"}
    out = [f'<svg viewBox="0 0 {W} {H}" width="{W}" height="{H}" class="runline">']
    for m in (0, 1, 6):
        x = X0 + tmap(m * 60) * px
        out.append(f'<line x1="{x:.1f}" y1="0" x2="{x:.1f}" y2="{H-22}" stroke="rgba(20,23,27,.10)"/><text x="{x+4:.1f}" y="{H-6}" class="tick">{m}:00</text>')
    for i, (a, b, row, lab, c) in enumerate(RUN):
        y = i * RH
        x, w = X0 + tmap(a) * px, max(6, (tmap(b) - tmap(a)) * px - 1)
        out.append(f'<text x="0" y="{y+17}" class="run-row">{e(row)}</text>')
        out.append(f'<rect x="{x:.1f}" y="{y+3}" width="{w:.1f}" height="{RH-6}" rx="4" fill="{cols[c]}" opacity="{0.55 if c=="ai" and row!="Chirp 3" else 1}"/>')
        if w >= 420:
            tx, fill, anc = x + 10, "#fff", "start"
        elif x + w + 330 < W:
            tx, fill, anc = x + w + 10, "var(--muted)", "start"
        else:
            tx, fill, anc = x - 10, "var(--muted)", "end"
        out.append(f'<text x="{tx:.1f}" y="{y+17}" class="run-l" fill="{fill}" text-anchor="{anc}">{e(lab)}</text>')
    bx = X0 + tmap((TA + TB) / 2) * px
    out.append(f'<path d="M{bx-9:.1f},-2 l8,{H-20} M{bx+3:.1f},-2 l8,{H-20}" stroke="var(--bg)" stroke-width="7"/>')
    xe = X0 + T * px
    out.append(f'<line x1="{xe:.1f}" y1="0" x2="{xe:.1f}" y2="{H-22}" stroke="var(--fit)" stroke-width="3"/>')
    out.append("</svg>")
    return "".join(out)


# per-language results of the same job (studio + Firestore log)
LANGS = [("Bahasa Melayu", 98, 20), ("中文", 98, 20), ("Español", 98, 19), ("தமிழ்", 96, 17), ("हिन्दी", 96, 18), ("English", 94, 16), ("日本語", 94, 15)]


def lang_bars():
    rows = []
    for name, ll, ok in LANGS:
        rows.append(f'''<div class="lb"><div class="lb-n">{name}</div>
          <div class="lb-bar"><div class="lb-fill" style="width:{ll:.0f}%"></div><div class="lb-goal"></div></div>
          <div class="lb-v">{ll}%</div><div class="lb-ok">{ok}<small>/20</small></div></div>''')
    return "".join(rows)


def note_card(lang, title, key):
    n = notes[key]
    c = ([x for x in n["culture"] if "AX" in x["what"]] or [x for x in n["culture"] if "국내" in x["what"]])[0]
    return f'''<div class="note"><div class="note-h">{title}</div>
      <div class="note-k">Tone</div><div class="note-r">{e(n["register"][:150])}…</div>
      <div class="note-k">Wouldn't get</div>
      <div class="note-c"><b>{e(c["what"])}</b><br>{e(c["handle"])}</div></div>'''


th = film["understand"]["thoughts"]
words_html = "".join(
    '<div class="thought"><div class="tw">' + "".join(
        f'<span class="w{" bad" if w["w"] in ("파이플릭", "클라우드") else ""}">{e(w["w"])}</span>' for w in ry["words"][t["first"]:t["last"] + 1])
    + '</div><div class="tt">' + e(t["text"]).replace("바이브릭", "<b>바이브릭</b>").replace("클로드", "<b>클로드</b>") + '</div></div>' for t in th)


# ---------------------------------------------------------------- slides
S = []


def slide(eyebrow, body, cls=""):
    S.append((eyebrow, body, cls))


# 1 · cover / team details
tracks = film["cold"]["l0"]["tracks"]
cards = "".join(f'<div class="lc lc{i}"><img src="assets/intro_{t}.jpg" alt=""></div>' for i, t in enumerate([1, 11, 16, 21]))
slide("Team details", f'''
<img class="cv-hero" src="assets/tpl-cover.png" alt="Google Cloud · H2S · AI Builder Cup">
<div class="cv">
  <div class="cv-l">
    <div class="brand"><img src="assets/logo.png" alt="">VibeRick Dub</div>
    <h1 class="cv-t">One video. One voice. <span class="blue">125 languages.</span></h1>
    <p class="cv-lede">One Gemini agent does a dubbing team's job, in the creator's own voice, timed to the seconds they spoke.</p>
  </div>
  <div class="cv-r">
    <div class="k">Team details</div>
    <ol class="cv-team">
      <li><span>Team name</span><b>VibeRick</b></li>
      <li><span>Team leader name</span><b>Jaeho Shin</b></li>
      <li><span>Problem statement</span><b>Media, Content &amp; Digital Experiences: language barriers limit creators' international reach.</b></li>
    </ol>
  </div>
</div>''', "s-cover")

# 2 · brief
slide("Brief about the idea", f'''
<h2>Good dubbing takes a team.<br>We give the whole job to <span class="blue">one Gemini agent.</span></h2>
<div class="team-row">
  {''.join(f'<div class="role"><b>{a}</b><span>{b}</span></div>' for a,b in [("Translator","turns every line into the language"),("Adapter","makes it sound local: idioms, names, politeness"),("Director","fits every line to the speaker's seconds"),("Voice actors","one per speaker, per language"),("Checker","times every take")])}
  <div class="role-price"><s>$20–60 a minute</s><span>and days, per language</span></div>
</div>
<svg class="merge" viewBox="0 0 1680 90" width="1680" height="90">
  {''.join(f'<path d="M{110+i*268},0 C{110+i*268},50 840,40 840,88" fill="none" stroke="var(--dub)" stroke-width="2.5" opacity=".55"/>' for i in range(5))}
</svg>
<div class="agent-bar">
  <div class="agent-name"><small>One Gemini agent</small>VibeRick Dub</div>
  {''.join(f'<div class="verb"><i>✓</i>{v}</div>' for v in ["Watches the video","Writes like a native","Speaks in your voice","Measures and rewrites"])}
</div>
<div class="brief-foot">
  <div class="io"><b>In</b> a YouTube link or a file · up to 10 of 125 languages</div>
  <div class="io"><b>Out</b> dubbed video, an audio track for YouTube, subtitles</div>
  <div class="big98"><b>98%</b><span>median line length: each dubbed line takes 98% of the seconds the speaker took</span></div>
</div>
<table class="bcmp"><thead><tr><th></th><th>Dubbing studio</th><th>YouTube auto-dub</th><th class="us">VibeRick Dub</th></tr></thead><tbody>
  <tr><th>Price</th><td>$20–60 a minute, per language</td><td>Free, for eligible creators</td><td class="us"><b>$0.20</b> a minute, proposed</td></tr>
  <tr><th>Time</th><td>Days</td><td>Hours, whenever YouTube schedules it</td><td class="us"><b>Minutes</b></td></tr>
  <tr><th>Timing</th><td>Synced by hand</td><td>Speeds the voice up when you talk fast</td><td class="us"><b>Every line measured</b> against the speaker's seconds</td></tr>
</tbody></table>''')

# 3 · opportunities: why it matters
slide("Opportunities · market", f'''
<h2>Market opportunity:<br>every creator.</h2>
<p class="sub3">Build in JAPAC, build for the world: a creator in Seoul, Chennai or Kuala Lumpur speaks one language; their audience speaks 125.</p>
<div class="stats3">
  <div class="stat"><small>Growing market</small><b>$2.56B</b><p>AI dubbing tools by 2030, from $1.15B in 2025: 17.3% a year.</p><cite>The Business Research Company, 2026 (forecast)</cite></div>
  <div class="stat"><small>Creator base</small><b>3M+</b><p>creators in the YouTube Partner Program, most speaking one language.</p><cite>YouTube, 2026</cite></div>
  <div class="stat"><small>Global demand</small><b>25%+</b><p>of watch time came from viewers in other languages, for creators who added dubbed audio.</p><cite>YouTube Official Blog, 2023</cite></div>
  <div class="stat"><small>Viewers ready</small><b>6M+</b><p>viewers a day watch 10+ minutes of auto-dubbed video.</p><cite>YouTube, Dec 2025</cite></div>
</div>
<div class="quote-row">
  <div class="quote"><small>Free automatic dubbing skips the team. Its own help page says:</small>
    “Dubs may have challenges translating <u>proper nouns, idioms, and jargon</u>.”<cite>YouTube Help, “Use automatic dubbing”</cite></div>
  <div class="market rev"><small>If 1.5% of those creators dub</small><b>$10.8M <em>/ year</em></b><span>3M × 1.5% × 100 min a month × $0.20 × 12</span><cite>Illustrative: adoption and usage are hypothetical. 250 min a month → $27M.</cite></div>
</div>''')

# 4 · how different / USP
rows = [
    ("Understanding", "<b>Gemini watches and listens</b>: video + audio. Fixes the transcript, writes a cultural note per language", "Translator adapts", "Transcript only", "Transcript + translation"),
    ("Languages", "<b>125</b>, each in the creator's own voice", "Where voice talent exists", "Depends on the language pair", "90+"),
    ("Timing", "<b>Every line measured</b> against the speaker's seconds and rewritten until it fits", "Editor syncs by hand", "Speeds the voice up when you talk fast", "Pacing tools"),
    ("Voice", "<b>The creator's own voice</b>, directed per line by Gemini TTS: pace, emotion; a matching voice per other speaker", "Voice actors", "Automatic voice", "AI voice cloning"),
    ("Music", "The original music kept; only the voice changes", "Separate mix", "Automatic", "On some platforms"),
    ("Control", "Studio: every line editable", "Manual corrections", "Review only; no line edits", "Edit and regenerate"),
    ("Price", "<b>$0.20 / min</b>, proposed", "$20–60 / min", "Free, eligible creators", "Subscription / usage"),
]
tbl = "".join(f'<tr><th>{r[0]}</th><td class="us">{r[1]}</td><td>{r[2]}</td><td>{r[3]}</td><td>{r[4]}</td></tr>' for r in rows)
slide("Opportunities · how it is different · USP", f'''
<h2>Others translate a transcript.<br>We direct a performance, line by line.</h2>
<table class="cmp"><thead><tr><th></th><th class="us">VibeRick Dub</th><th>Human dubbing studio</th><th>YouTube auto-dub</th><th>AI dubbing platforms<br><small>e.g. ElevenLabs</small></th></tr></thead><tbody>{tbl}</tbody></table>
<p class="usp"><b>USP</b> Gemini understands the video, audio and picture together, then every line is measured: each takes the seconds the speaker took (median 98%), in the speaker's own voice.</p>
<p class="fn">Competitor cells describe documented capabilities, not measured quality. Sources: YouTube Help; ElevenLabs dubbing docs (90+ languages), Nov 2026. 125 = advertised language options; timing measured in 7 so far.</p>''')

# 5 · features (film order)
feats = [
    ("Watches and listens", "Gemini's audio + video understanding: whole thoughts, who is speaking, names read off the screen."),
    ("Fixes the transcript", "Chirp heard “클라우드 코드” (Cloud Code); Gemini wrote Claude Code."),
    ("A cultural note per language", "How formal to be, and what a viewer there wouldn't get."),
    ("Casts every speaker", "A matching voice and tone for each person on screen."),
    ("Speaks in your voice", "Gemini TTS, directed line by line: pace and emotion."),
    ("Measures and rewrites", "Every take timed against the speaker's seconds; a miss is rewritten."),
    ("Keeps the music", "Only the voice changes; the original score stays."),
    ("125 languages, as files", "MP4, an audio track for YouTube, SRT and VTT subtitles, plus a studio to edit any line."),
]
fg = "".join(f'<div class="feat"><span class="fn-n">{i+1:02d}</span><b>{a}</b><p>{b}</p></div>' for i, (a, b) in enumerate(feats))
slide("List of features offered by the solution", f'''
<h2>Everything a dubbing team does, in one run.</h2>
<div class="feats feats8">{fg}</div>''')

# 6 · features 2/2: it understands
slide("List of features offered by the solution · in depth", f'''
<h2>It understands before it speaks.</h2>
<div class="und">
  <div class="und-col">
    <div class="k">1 · Chirp's words → Gemini's whole thoughts</div>
    <div class="words">{words_html}</div>
    <div class="fix"><s>클라우드 코드</s> “Cloud Code” → <b>Claude Code</b><span>Chirp wrote what it heard; Gemini knew what he meant.</span></div>
    <div class="fix sm"><s>파이플릭</s> → <b>VibeRick</b><span>Read off the screen.</span></div>
  </div>
  <div class="und-col wide">
    <div class="k">2 · A cultural note per language, by Gemini</div>
    <div class="notes">{note_card("en","English","en")}{note_card("zh","中文","zh")}{note_card("hi","हिन्दी","hi")}</div>
    <div class="says">He says “AX 컨설팅” → <s>“AX consulting”</s> → <b class="blue">“AI transformation consulting”</b><span>Gemini's note: “AX” is Korean business shorthand; viewers abroad wouldn't know it. Likewise “국내” becomes “in Korea”, not “in this country”.</span></div>
  </div>
  <div class="und-col">
    <div class="k">3 · Gemini watches, and casts the voices</div>
    <div class="cast"><img src="assets/team.jpg" alt="">
      <div class="cast-r"><div class="heard"><span>Speech recognition</span><s>3 speakers</s><span>Gemini, watching</span><b>2 people</b></div>
      {''.join(f'<div class="voice"><small>Speaker {i+1}</small><b>{p["voice"]}</b><span>“{e(p["why"])}”</span></div>' for i,p in enumerate(cast["people"]))}
      <div class="tone"><small>Tone, for the whole video</small>{e(cast["tone"])}</div></div></div>
  </div>
</div>
<p class="fn">Real Gemini 4 output: Jaeho's Korean tutorial and Team VibeRick's own 23-second intro, one run each. Preset voices for the intro: no consent recording on file.</p>''')

# 6b · features in depth: speakers and music
slide("List of features offered by the solution · in depth", f'''
<h2>Two speakers, two voices. The music never changes.</h2>
<div class="sep">
  <div class="sep-c">
    <div class="k">Speaker separation · NASA's “Houston We Have a Podcast”, into Spanish</div>
    <img src="assets/sep-speakers.jpg" alt="">
    <div class="sep-n"><b>46 / 46</b><span>lines went to the right speaker, checked against NASA's official transcript. Chirp 3 labels the voices; Gemini, watching, decides who is who and gives each a matching voice.</span></div>
  </div>
  <div class="sep-c">
    <div class="k">Background music kept · NASA's Mars landing film, into Tamil</div>
    <img src="assets/sep-music.jpg" alt="">
    <div class="sep-n"><b>29–38 s</b><span>to separate the voice from the music in 15 minutes of audio on a Cloud Run L4 GPU (8–11 min on CPU). The original music and effects play under every language.</span></div>
  </div>
</div>
<p class="fn">NASA public-domain videos, frames from our film. Separation: htdemucs on Cloud Run GPU, scales to zero. Speaker figure: earlier engine, one run.</p>''')

# 7 · process flow: the loop. One coordinate system: boxes are HTML at (x, y, w, h); arrows in one SVG on the same grid.
def bx(x, y, w, h, num, title, sub, cls=""):
    n = f'<i>{num}</i>' if num else ""
    return f'<div class="fb {cls}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px">{n}<b>{title}</b><span>{sub}</span></div>'


def arrow(pts, col="var(--ink)", dash=False):
    d = "M" + " L".join(f"{x},{y}" for x, y in pts)
    da = ' stroke-dasharray="6 6"' if dash else ""
    mk = {"var(--ink)": "ai", "var(--fit)": "af", "var(--miss)": "am", "var(--muted)": "au"}[col]
    return f'<path d="{d}" fill="none" stroke="{col}" stroke-width="2.5"{da} marker-end="url(#{mk})"/>'


pace = film["loop"]["pace"]
ln = film["loop"]["line"]
T0, T1, X0, X1 = 4.5, 10.5, 830, 1450
tx = lambda t: X0 + (t - T0) / (T1 - T0) * (X1 - X0)
mini = [f'<rect x="{tx(ln["lo"]):.1f}" y="562" width="{tx(ln["hi"])-tx(ln["lo"]):.1f}" height="134" fill="var(--fit)" opacity=".13"/>',
        f'<line x1="{tx(ln["goal"]):.1f}" x2="{tx(ln["goal"]):.1f}" y1="562" y2="696" stroke="var(--ink)" stroke-dasharray="3 4"/>']
for t in (5, 6, 7, 8, 9, 10):
    mini.append(f'<text x="{tx(t):.1f}" y="711" class="g-t" text-anchor="middle">{t} s</text>')
for r, pc in enumerate(pace):
    y = 572 + r * 19
    mini.append(f'<text x="690" y="{y+5}" class="g-l">{e(pc["lang"])}</text>')
    pts = pc["takes"] + [pc["placed"]]
    mini.append(f'<line x1="{tx(pts[0]):.1f}" x2="{tx(pc["placed"]):.1f}" y1="{y}" y2="{y}" stroke="var(--rule)" stroke-width="2"/>')
    for t in pc["takes"]:
        mini.append(f'<circle cx="{tx(t):.1f}" cy="{y}" r="5" fill="var(--miss)" opacity=".85"/>')
    mini.append(f'<circle cx="{tx(pc["placed"]):.1f}" cy="{y}" r="7" fill="var(--fit)"/>')
    mini.append(f'<text x="1480" y="{y+5}" class="g-v">{len(pc["takes"])} takes → <tspan fill="var(--fit)">{pc["placed"]:.1f} s</tspan></text>')
markers = "".join(f'<marker id="{k}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="{c}"/></marker>'
                  for k, c in [("ai", "var(--ink)"), ("af", "var(--fit)"), ("am", "var(--miss)"), ("au", "var(--muted)")])
flow_svg = f'''<svg class="flow-svg" viewBox="0 0 1680 740" width="1680" height="740">
  {arrow([(115,128),(115,168)])}
  {arrow([(230,214),(258,214),(258,100),(288,100)])}
  {arrow([(440,166),(440,206)])}
  {arrow([(590,278),(648,278)])}
  {arrow([(650,520),(592,520)])}
  {arrow([(290,520),(232,520)])}
  {arrow([(880,146),(938,146)])}
  {arrow([(1040,204),(1040,246)])}
  {arrow([(960,276),(882,276)], "var(--miss)")}
  {arrow([(780,228),(780,206)], "var(--miss)")}
  {arrow([(1040,304),(1040,344)], "var(--fit)")}
  <text x="1052" y="332" class="lbl" fill="var(--fit)">yes</text>
  <text x="900" y="266" class="lbl" fill="var(--miss)">no</text>
  {''.join(mini)}
  <text x="690" y="552" class="g-h">THE SAME LINE IN ALL 7 LANGUAGES · <tspan fill="var(--miss)">●</tspan> TAKES · <tspan fill="var(--fit)">●</tspan> KEPT, INSIDE {ln["lo"]:.1f}–{ln["hi"]:.1f} S</text>
</svg>'''
slide("Process flow diagram", f'''
<h2>It doesn't leave a line until the line fits.</h2>
<p class="sub3 iso">Dubbing's core timing constraint is <b>isochrony</b>: the dub speaks while the speaker speaks. Languages carry information at different densities, so durations mismatch and that <b>"significantly impact[s] viewer experience"</b> <cite>(Alibaba, Cui et al., 2025)</cite>; LLMs translate long, and prompting alone struggles <cite>(Bilibili HOMURA, 2026)</cite>. So Gemini measures and rewrites every line: this one went <b>62% → 95%</b> of the speaker's time.</p>
<div class="flow">
  <div class="loop-panel"></div>
  <div class="fl-k" style="left:0;top:8px">Creator · in</div>
  <div class="fl-k" style="left:290px;top:8px">Gemini agent · one Cloud Run Job</div>
  <div class="fl-k" style="left:0;top:440px">Creator · out</div>
  <div class="fl-k" style="left:680px;top:18px">For every line, in every language</div>
  {bx(0,36,230,92,"1","Paste a link","or drop a file")}
  {bx(0,168,230,92,"2","Pick languages","up to 10 of 125")}
  {bx(290,36,300,130,"3","Understand","Chirp 3 times the words; Gemini 4 watches: whole thoughts, names, speakers")}
  {bx(290,208,300,140,"4","Direct","A cultural note per language, a voice per speaker, and each line's target seconds")}
  {bx(290,466,300,108,"7","Mix","The dub over the original music · MP4 · M4A · SRT · VTT")}
  {bx(0,466,230,108,"8","Review","In the studio: edit a line, hear it again, download")}
  {bx(680,100,200,104,"5","Speak","Gemini TTS, your voice")}
  {bx(940,100,200,104,"6","Measure","against the speaker's seconds")}
  <div class="fb pill" style="left:960px;top:248px;width:160px;height:56px">Fits?</div>
  {bx(680,228,200,96,"","Rewrite","Gemini, told the seconds it is missing","miss")}
  {bx(940,346,200,92,"","Keep","at the speaker's moment","fit")}
  <div class="loop-note" style="left:680px;top:456px">Fitted before it is spoken, then up to two rewrites from the measured seconds. The kept take is set to the target with a pace change of at most 10%.</div>
  {flow_svg}
  <div class="trace">
    <div class="k">One real line · Korean → English<br>the speaker took {loop["goal"]:.1f} s</div>
    {take_bars()}
  </div>
</div>''', "s-flow")

# 8 · wireframes -> the real studio
slide("Wireframes / mock diagrams · the real studio", f'''
<h2>The studio shows every line's length.</h2>
<div class="studio">
  <div class="shot"><img src="assets/studio.png" alt="VibeRick Dub studio"></div>
  <ol class="callouts">
    <li><b>125 / 140</b> lines on time, all seven languages · <b>8:05</b> start to finish</li>
    <li>Press <kbd>O</kbd> to flip between the original and the dub at the same moment</li>
    <li>Every line: the dub, the source, and “Retimed” where the agent rewrote it</li>
    <li>Timeline of every language against the original; click a block to open it</li>
    <li>Edit any line and hear it again in the same voice, then download</li>
  </ol>
</div>
<p class="fn">Jaeho's own Korean tutorial, dubbed into seven languages in his consented voice: job ObxjRToDAa0-e27c347aee8fa874, the same run as the film and the landing page.</p>''')

# 9 · architecture: one real run on Google Cloud. Boxes (x, y, w, h) and orthogonal connectors share one grid.
AB = [  # x, y, title, sub, cls
    (0, 62, "Browser", "Paste a link, pick languages, watch the agent live", ""),
    (340, 62, "Firebase Hosting", "The studio · /api/** → Cloud Run", ""),
    (340, 182, "Cloud Run · API", "FastAPI · quotas · signed upload URLs", ""),
    (680, 62, "Cloud Run Job · per video", "The agent loop, every language in parallel", "dark"),
    (680, 182, "Cloud Run GPU · NVIDIA L4", "Voice vs music (htdemucs) · scales to zero", ""),
    (1020, 62, "Chirp 3", "Words, timings, speakers", "ai"),
    (1020, 182, "Gemini 4", "Watches · directs · translates · rewrites", "ai"),
    (1020, 302, "Gemini TTS", "The creator's voice · SynthID", "ai"),
    (1380, 62, "Cloud Storage", "Uploads (private, 2 days) · MP4 · M4A · SRT · VTT", ""),
    (1380, 182, "Firestore", "Jobs, lines, every agent event", ""),
]
BW, BH = 290, 96
arch_boxes = "".join(f'<div class="ab {c}" style="left:{x}px;top:{y}px;width:{300 if x==1380 else BW}px;height:{BH}px"><b>{t}</b><span>{s}</span></div>' for x, y, t, s, c in AB)
arch_svg = f'''<svg class="arch-svg" viewBox="0 0 1680 440" width="1680" height="440">
  {arrow([(290,110),(338,110)])}
  {arrow([(485,158),(485,180)])}
  {arrow([(630,230),(655,230),(655,110),(678,110)])}
  {arrow([(825,158),(825,180)])}
  {arrow([(970,110),(1018,110)])}
  <path d="M994,110 L994,350" fill="none" stroke="var(--ink)" stroke-width="2.5"/>
  {arrow([(994,230),(1018,230)])}
  {arrow([(994,350),(1018,350)])}
  {arrow([(825,62),(825,40),(1350,40),(1350,110),(1378,110)])}
  {arrow([(1350,110),(1350,230),(1378,230)])}
  {arrow([(1530,278),(1530,416),(145,416),(145,160)], "var(--fit)", True)}
  <text x="560" y="408" class="lbl" fill="var(--fit)">every agent event, streamed live to the browser</text>
</svg>'''
slide("Architecture diagram of the proposed solution", f'''
<h2>One real run on Google Cloud, as logged to Firestore.</h2>
<div class="arch">
  <div class="col-h" style="left:0">Creator</div><div class="col-h" style="left:340px">Serving · serverless</div>
  <div class="col-h" style="left:680px">Work</div><div class="col-h" style="left:1020px">Google AI · Vertex AI</div><div class="col-h" style="left:1380px">Data</div>
  {arch_svg}{arch_boxes}
</div>
<div class="runbox">
  <div class="k">The same run · 3-minute video → 7 languages · speech span drawn compressed</div>
  {run_timeline()}
  <div class="run-sum"><span><b>8:05</b> start to finish</span><span><b>6:18</b> after download</span><span><b>7 / 7</b> languages ready</span></div>
</div>
<p class="fn">Operations: Secret Manager · Artifact Registry · Cloud Build · GitHub Actions → Workload Identity (keyless deploys) · hedged Gemini calls · consent voice check (ECAPA).</p>''', "s-arch")

# 10 · technologies
slide("Technologies used in the solution", f'''
<h2>Google AI does the thinking.<br>Google Cloud runs the product.</h2>
<div class="tech">
  <div class="tg"><div class="tg-h"><i>01</i>Google AI models · Vertex AI + AI Studio</div>
    <div class="t"><b>Gemini 4</b><span>Watches the video, writes the cultural notes, casts the voices, translates to the seconds, rewrites from measured takes</span></div>
    <div class="t"><b>Gemini TTS</b><span>The creator's voice · directed per line: pace, emotion · SynthID watermark</span></div>
    <div class="t"><b>Chirp 3</b><span>Speech-to-Text v2 · word timestamps · speaker labels</span></div></div>
  <div class="tg"><div class="tg-h"><i>02</i>Application · serverless Google Cloud</div>
    <div class="t"><b>Firebase Hosting</b><span>The studio; /api/** rewritten to Cloud Run</span></div>
    <div class="t"><b>Cloud Run + Cloud Run Jobs</b><span>FastAPI service; one agent run per video; L4 GPU service for separation</span></div>
    <div class="t"><b>Firestore</b><span>Jobs, lines and the live agent log the browser reads</span></div></div>
  <div class="tg"><div class="tg-h"><i>03</i>Storage, security, build · open source</div>
    <div class="t"><b>Cloud Storage · Secret Manager</b><span>Media in and out · keys</span></div>
    <div class="t"><b>Artifact Registry · Cloud Build</b><span>Container image, builds; keyless deploys from GitHub Actions</span></div>
    <div class="t"><b>htdemucs · ECAPA-TDNN · Silero VAD · FFmpeg</b><span>Voice vs music · speaker match · measuring · mixing</span></div></div>
</div>
<div class="scale"><div class="k">How it scales</div>
  <div class="scr">
    <div><b>1 job per video</b><span>Each video gets its own Cloud Run Job; videos never queue behind each other.</span></div>
    <div><b>10 languages at once</b><span>Every language runs its own loop in parallel inside the job.</span></div>
    <div><b>24 lines at a time</b><span>Gemini TTS takes are spoken in parallel within each language.</span></div>
    <div><b>GPU scales to zero</b><span>The L4 separation service runs only while a job needs it.</span></div>
  </div></div>''')

# 11 · cost
costs = [("Gemini 4 · watch, direct, rewrite", "$0.01–0.03", 0.03), ("Gemini TTS · incl. rewritten takes", "$0.01–0.03", 0.03), ("Chirp 3", "$0.016", 0.016), ("Cloud Run + L4 GPU", "≤ $0.006", 0.006)]
cb = "".join(f'<div class="cr"><span>{a}</span><div class="cbar"><div style="width:{v/0.03*100:.0f}%"></div></div><b>{b}</b></div>' for a, b, v in costs)
slide("Estimated implementation cost", f'''
<h2>A studio charges $20–60 a minute.<br>We propose <span class="blue">$0.20</span>.</h2>
<div class="cost">
  <div class="cost-l">
    <div class="k">Infrastructure cost per dubbed minute, one language · estimate</div>
    {cb}
    <div class="cr total"><span>Total</span><div></div><b>~$0.05</b></div>
  </div>
  <div class="cost-r">
    <div class="vs"><div><small>Human dubbing</small><b>$20–60</b><span>per minute, per language</span></div>
      <div class="blue-c"><small>VibeRick Dub, proposed</small><b>$0.20</b><span>per minute, per language</span></div></div>
    <div class="margin"><b>~75%</b><span>illustrative infrastructure margin: ($0.20 − $0.05) ÷ $0.20, before costs not allocated</span></div>
    <div class="pervid"><small>One 10-minute video into 7 languages</small><div><s>$1,400–4,200</s> studio</div><div><b class="blue">$14</b> VibeRick Dub</div></div>
    <div class="biz"><b>Model</b> usage-based pricing + optional creator subscription<br><b>First customers</b> YouTube creators going international</div>
  </div>
</div>
<p class="fn">Google list prices, Nov 2026; estimate within a $0.04–0.08 range, not a fixed cost, and not yet re-measured on the Gemini 4 engine (the real run above spoke 306 takes for 140 lines). Gemini prices rise on 1 Jan 2027. Excludes egress and other operating costs. $0.20 is proposed, not commercially validated.</p>''')

# 12 · snapshots
slide("Snapshots of the prototype", f'''
<h2>The working product, live on Firebase and Cloud Run.</h2>
<div class="snaps snaps4">
  <figure class="sn a"><img src="assets/landing.png" alt=""><figcaption>Landing: one video, switched between seven languages in Jaeho's own voice.</figcaption></figure>
  <figure class="sn b"><img src="assets/form.png" alt=""><figcaption>Paste a link or drop a file, then pick languages.</figcaption></figure>
  <figure class="sn c"><img src="assets/run.png" alt=""><figcaption>The agent's real run, as logged to Firestore: every rewrite, every language.</figcaption></figure>
  <figure class="sn d"><img src="assets/studio.png" alt=""><figcaption>Studio: 125 of 140 lines on time; every line shows what the agent changed.</figcaption></figure>
</div>''')

# 13 · benchmark
slide("Prototype performance report / benchmarking", f'''
<h2>Measured, not eyeballed.</h2>
<div class="bench">
  <div class="hero98"><b>98%</b><span>median line length</span><p>Each dubbed line takes 98% of the seconds the speaker took, in the creator's own voice.</p></div>
  <div class="bench-r">
    <div class="lb-head"><span>One 3-minute video · 7 languages · one run</span><span>line length</span><span>on time</span></div>
    <div class="lbs">{lang_bars()}</div>
  </div>
</div>
<div class="k" style="margin-top:34px">Against the others · how much of the speaker's talking time the dub is silent · lower is better</div>
<div class="gbars"><div class="gb pro"><div class="gb-n">Professional human dubs<small>a top creator's uploaded dubs · 2 language pairs</small></div><div class="gb-bar"><i style="width:16.0%"></i></div><b>4%</b></div><div class="gb yt"><div class="gb-n">YouTube auto-dub<small>NASA videos · 10 pairs · range 10–29%</small></div><div class="gb-bar"><i style="width:80.0%"></i></div><b>20%</b></div><div class="gb us"><div class="gb-n">VibeRick Dub · Gemini agent<small>first run · 14 pairs · range 2–13%</small></div><div class="gb-bar"><i style="width:32.0%"></i></div><b>8%</b></div></div><div class="gvs"><div><b>2.5×</b> less silence than YouTube auto-dub</div><div><b>4 pts</b> from professional human dubs, in minutes, not days</div><div><b>2–13%</b> our range: our best pair beats the pro average</div></div>
<div class="bench-cards">
  <div><b>~4 min</b><span>a 2:23 news clip into 4 languages, start to finish (real Cloud Run job)</span></div>
  <div><b>8:05</b><span>a 3-minute video into 7 languages, start to finish</span></div>
  <div><b>46 / 46</b><span>lines to the right speaker, against NASA's official transcript</span></div>
  <div><b>29–38 s</b><span>to lift the voice off 15 min of audio on a Cloud Run L4 GPU (8–11 min on CPU)</span></div>
</div>
<p class="fn">Line length = a dubbed line's spoken seconds ÷ the speaker's seconds for that line. On time = 90–112%. The last step may nudge tempo by at most 10%. Single runs, automated measures (Silero VAD, forced alignment), not a native-speaker panel. Speaker and separation figures: earlier engine, NASA public-domain videos. Silence: same speech detector on every system (Silero VAD on separated voices); NASA public videos with YouTube auto-dub tracks, a top creator's uploaded dubs. Third-party clips measured, never shown.</p>''', "s-bench")

# 14 · consent and safety
# 15 · future
slide("Additional details · future development", f'''
<h2>Next: from one video to a channel.</h2>
<div class="fut3"><div class="fu "><div class="mock mk-ch"><div class="mk-top"><span class="yt">▶</span><b>Jaeho Shin</b><span class="ok">● Connected</span></div>
<div class="mk-sub">New uploads dub themselves</div>
<div class="mk-row"><div class="th"></div><div><b>Claude Code로 홈페이지 만들기</b><span class="done">7 audio tracks added</span></div></div>
<div class="mk-row"><div class="th"></div><div><b>Gemini 해커톤 후기</b><span class="done">7 audio tracks added</span></div></div>
<div class="mk-row"><div class="th"></div><div><b>New upload · today</b><span class="run">Dubbing · 4 of 7</span></div></div></div><i>01</i><b>Connect your channel</b><p>Sign in with YouTube and enrol your voice in the studio: new uploads dub themselves, and each language's track goes straight onto the video.</p></div><div class="fu "><div class="mock mk-mem"><div class="mk-h">Channel memory</div>
<div class="mk-kv"><span>바이브릭</span><i>→</i><b>VibeRick</b></div>
<div class="mk-kv"><span>클로드 코드</span><i>→</i><b>Claude Code</b></div>
<div class="mk-kv"><span>Tone</span><i></i><b>casual, first person</b></div>
<div class="mk-h" style="margin-top:16px">Settings</div>
<div class="mk-chips"><em>English</em><em>Español</em><em>日本語</em><em>हिन्दी</em><em>+3</em></div>
<div class="mk-tg"><span>Review before publishing</span><u></u></div>
<div class="mk-tg"><span>Speaker 2 · Gemini voice Charon</span></div></div><i>02</i><b>Creator memory &amp; settings</b><p>Names, glossary, tone and every past edit remembered per channel. Default languages, review or fully automatic, a voice per recurring speaker.</p></div><div class="fu exp"><img src="assets/fut-lipsync.jpg" alt=""><i>03</i><b>Lip-sync</b><p>Tried with Gemini Omni: hard to steer. Next: lip-sync models on Cloud Run GPU. Slower and costlier, worth it for on-camera creators.</p></div></div>
''')

# 16 · links
slide("Links", f'''
<h2>Try it, read it, watch it.</h2>
<div class="links">
  <a class="lk" href="{LINKS['product']}"><div class="qr">{qr(LINKS['product'])}</div><small>Final product</small><b>viberick-dub.web.app</b><span>Paste a link and watch the agent work</span></a>
  <a class="lk" href="{LINKS['video']}"><div class="qr">{qr(LINKS['video'])}</div><small>Demo video</small><b>{LINKS['video'].replace('https://','')}</b><span>The film, 3–4 minutes</span></a>
  <a class="lk" href="{LINKS['github']}"><div class="qr">{qr(LINKS['github'])}</div><small>GitHub · public</small><b>github.com/VibeRick/viberick-dub</b><span>Python · FastAPI · Cloud Run</span></a>
</div>
<div class="close">You make the video. <span class="blue">VibeRick Dub takes it to the world.</span></div>''')

slide("Thank you", '<img class="ty" src="assets/tpl-thanks.png" alt="AI Builder Cup · Thank you">', "s-thanks")

# ---------------------------------------------------------------- page
CSS = (HERE / "deck.css").read_text()
pages = []
for i, (eb, body, cls) in enumerate(S, 1):
    if cls in ("s-cover", "s-thanks"):
        pages.append(f'<section class="slide {cls}" id="s{i}">{body}<div class="tfoot"></div></section>')
        continue
    pages.append(f'''<section class="slide {cls}" id="s{i}">
  <img class="tbar" src="assets/tpl-bar.png" alt="Google Cloud · AI Builder Cup · H2S">
  <div class="stage">
  <header class="top"><span class="eb">{e(eb)}</span><span class="pg"><b>VibeRick Dub</b> · {i:02d} / {len(S):02d}</span></header>
  <div class="body">{body}</div>
  </div>
  <div class="tfoot"></div>
</section>''')
doc = f'''<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>VibeRick Dub</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@500;600&family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans+KR:wght@400;500;600;700&family=IBM+Plex+Sans:wght@400;500;600;700&family=Noto+Sans+Devanagari:wght@400;600&family=Noto+Sans+SC:wght@400;600&family=Noto+Sans+Tamil:wght@400;600&display=block" rel="stylesheet">
<style>{CSS}</style></head><body>
<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>{markers}</defs></svg><main id="deck">{''.join(pages)}</main>
<script>
// Screen: one slide at a time, scaled to the window; arrows / space / click to move; P prints all.
const s=[...document.querySelectorAll('.slide')];let i=Math.max(0,Math.min(s.length-1,(parseInt(location.hash.slice(2))||1)-1));
const fit=()=>{{const k=Math.min(innerWidth/1920,innerHeight/1080);document.documentElement.style.setProperty('--k',k);}};
const show=()=>{{s.forEach((x,j)=>x.classList.toggle('on',j===i));history.replaceState(null,'','#s'+(i+1));}};
addEventListener('resize',fit);fit();show();
addEventListener('keydown',ev=>{{if(['ArrowRight','PageDown',' '].includes(ev.key))i=Math.min(s.length-1,i+1);else if(['ArrowLeft','PageUp'].includes(ev.key))i=Math.max(0,i-1);else if(ev.key==='Home')i=0;else if(ev.key==='End')i=s.length-1;else return;ev.preventDefault();show();}});
</script></body></html>'''
(HERE / "index.html").write_text(doc)
print("wrote", HERE / "index.html", len(S), "slides")
