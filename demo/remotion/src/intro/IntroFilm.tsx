// Cold open, film cut. One clip of the creator; the same sentence is handed from language to language while one
// continuous waveform keeps running underneath (same voice, new language); then the frame becomes one tile of 125.
import React from "react";
import { AbsoluteFill, Easing, Img, Sequence, interpolate, staticFile, useCurrentFrame } from "remotion";
import { Audio, Video } from "@remotion/media";
import beats from "./beats.json";
import data from "./intro.json";
import envJson from "./env.json";
import { ACC, FONT, FPS, TRACKS, byCode, clamp, f } from "./Intro";

const ENV = envJson as Record<string, number[]>;
const MONO = "'JetBrains Mono', 'SF Mono', Menlo, monospace";
const BG = "#0b0b0c";
const OUT = Easing.bezier(0.16, 1, 0.3, 1);
const INOUT = Easing.bezier(0.7, 0, 0.2, 1);
const XF = 4;
const STAGE = { x: 256, y: 96, w: 1408, h: 792 };
const order = beats.linear;
const END = f(beats.linearEnd);
const CAS = f(beats.cascadeSeconds);
const FIN = f(beats.endSeconds + 0.5);
export const introFilmFrames = END + CAS + FIN;

const idxAt = (frame: number) => order.reduce((k, b, i) => (frame >= f(b.from) ? i : k), 0);
const crop: React.CSSProperties = { width: "100%", height: "100%", objectFit: "cover", transform: "scale(1.12)", transformOrigin: "100% 100%" };
const plate: React.CSSProperties = { background: "rgba(11,11,12,.9)", border: "1px solid rgba(255,255,255,.1)", boxShadow: "0 10px 40px rgba(0,0,0,.45)" };

const Wave: React.FC<{ frame: number; opacity: number }> = ({ frame, opacity }) => {
  const W = STAGE.w, H = 92, n = END, step = W / n;
  return (
    <div style={{ position: "absolute", left: STAGE.x, top: 928, width: W, height: 130, opacity }}>
      <svg width={W} height={H} style={{ display: "block" }}>
        {Array.from({ length: n }, (_, i) => {
          const k = idxAt(i);
          const v = (ENV[order[k].code] ?? [])[i] ?? 0;
          const h = 3 + v * (H - 6);
          const past = i <= frame;
          const near = past ? interpolate(frame - i, [0, 10], [1.25, 1], clamp) : 1;
          return <rect key={i} x={i * step} y={(H - h * near) / 2} width={Math.max(1.4, step - 1)} height={h * near} rx={0.7}
            fill={k === 0 ? "#f4f2ee" : ACC} opacity={past ? 1 : 0.2} />;
        })}
        <rect x={Math.min(W - 2, frame * step)} y={0} width={2} height={H} fill="#fff" />
      </svg>
      {order.map((b, i) => {
        const on = idxAt(frame) === i, done = frame >= f(b.from);
        return (
          <div key={b.code} style={{ position: "absolute", left: f(b.from) * step, top: H + 8, fontFamily: FONT, fontSize: 21, fontWeight: 600,
            color: on ? (i === 0 ? "#fff" : ACC) : done ? "#8d8a84" : "#4a4845", whiteSpace: "nowrap" }}>
            <span style={{ display: "inline-block", width: 2, height: 10, background: "currentColor", marginRight: 8, verticalAlign: "middle" }} />
            {byCode[b.code].name}
          </div>
        );
      })}
    </div>
  );
};

const Stage: React.FC<{ frame: number; box: { left: number; top: number; width: number; height: number }; radius: number; ui: number; videoFrom?: number }> = ({ frame, box, radius, ui, videoFrom }) => {
  const t = frame / FPS;
  const idx = idxAt(Math.min(frame, END - 1));
  const cur = byCode[order[idx].code];
  const fixed = (order[idx] as { caption?: string }).caption;
  // hold a caption until the next one, so the plate over the burned-in captions is never empty mid-sentence
  const cue = fixed ? { text: fixed, from: 0 } : [...cur.cues].reverse().find(c => t >= c.from && c.from >= order[idx].from - 0.4);
  const since = frame - f(order[idx].from);
  const amp = (ENV[order[idx].code] ?? [])[frame] ?? 0;
  const k = box.width / STAGE.w;
  const glow = idx === 0 ? "255,255,255" : "255,106,43";
  return (
    <div style={{ position: "absolute", ...box, borderRadius: radius, overflow: "hidden", background: "#000",
      boxShadow: `0 0 ${50 + amp * 90}px rgba(${glow},${(0.08 + amp * 0.2) * ui}), 0 30px 80px rgba(0,0,0,.6)`, outline: "1px solid rgba(255,255,255,.09)" }}>
      <Video src={staticFile("intro/picture.mp4")} muted trimBefore={videoFrom ?? 0} style={crop} />
      <div style={{ ...plate, background: "#0b0b0c", position: "absolute", left: "16.5%", width: "55%", bottom: "2.4%", minHeight: "10.2%", borderRadius: 14 * k, display: "flex",
        alignItems: "center", justifyContent: "center", padding: `${8 * k}px ${24 * k}px` }}>
        <div style={{ fontFamily: FONT, fontSize: 33 * k, fontWeight: 500, color: "#fff", textAlign: "center", lineHeight: 1.25,
          opacity: (cue ? interpolate(t - (cue as { from: number }).from, [0, 0.16], [0.2, 1], clamp) : 0) * ui }}>{cue ? cue.text : ""}</div>
      </div>
      <div style={{ ...plate, position: "absolute", left: 26, top: 26, borderRadius: 18, padding: "14px 26px 16px", opacity: ui, overflow: "hidden" }}>
        <div style={{ fontFamily: MONO, fontSize: 17, letterSpacing: "0.12em", color: idx === 0 ? "#b9b5ae" : ACC, marginBottom: 2 }}>
          {idx === 0 ? "ORIGINAL" : "DUBBED · HIS OWN VOICE"}</div>
        <div style={{ height: 78, overflow: "hidden" }}>
          <div style={{ fontFamily: FONT, fontSize: 64, fontWeight: 700, letterSpacing: "-0.02em", color: "#fff", lineHeight: "78px", whiteSpace: "nowrap",
            transform: `translateY(${interpolate(since, [0, 11], [78, 0], { ...clamp, easing: OUT })}px)` }}>{cur.name}</div>
        </div>
      </div>
    </div>
  );
};

// ---- grid of 125 ----
const COLS = 14, ROWS = 9, GAP = 8, GX = 40, GY = 262;
const TW = (1920 - GX * 2 - GAP * (COLS - 1)) / COLS, TH = TW * 9 / 16;
const cellBox = (c: number, r: number) => ({ left: GX + c * (TW + GAP), top: GY + r * (TH + GAP), width: TW, height: TH });
const CENTER = { c: 6, r: 4 };
const cells = (() => {
  const all: { c: number; r: number; d: number }[] = [];
  for (let r = 0; r < ROWS; r++) for (let c = 0; c < COLS; c++) all.push({ c, r, d: Math.hypot(c - CENTER.c, (r - CENTER.r) * 1.25) + (r * COLS + c) * 1e-4 });
  return all.sort((a, b) => a.d - b.d);
})();
const NAMES = [...TRACKS.map(t => t.name), ...(data.others as string[])];
const SHRINK = 26;
const appear = (i: number) => SHRINK - 8 + Math.round(cells[i].d * 5.2);
const voiceIn = (i: number) => f(0.3 + i * 0.22);

const Grid: React.FC = () => {
  const frame = useCurrentFrame();
  const g = interpolate(frame, [0, SHRINK], [0, 1], { ...clamp, easing: INOUT });
  const to = cellBox(CENTER.c, CENTER.r);
  const box = { left: STAGE.x + (to.left - STAGE.x) * g, top: STAGE.y + (to.top - STAGE.y) * g, width: STAGE.w + (to.width - STAGE.w) * g, height: STAGE.h + (to.height - STAGE.h) * g };
  const shown = NAMES.reduce((n, _, i) => n + (frame >= appear(i) ? 1 : 0), 0);
  const leave = interpolate(frame, [CAS - 12, CAS], [1, 0], { ...clamp, easing: INOUT });
  const head = interpolate(frame, [SHRINK - 6, SHRINK + 10], [0, 1], { ...clamp, easing: OUT });
  return (
    <AbsoluteFill style={{ background: BG, opacity: leave, transform: `scale(${0.96 + 0.04 * leave})` }}>
      <div style={{ position: "absolute", left: GX, right: GX, top: 62, display: "flex", alignItems: "baseline", justifyContent: "space-between",
        opacity: head, transform: `translateY(${(1 - head) * 16}px)`, fontFamily: FONT, color: "#f4f2ee" }}>
        <div style={{ display: "flex", alignItems: "baseline", gap: 22 }}>
          <div style={{ fontSize: 150, fontWeight: 700, letterSpacing: "-0.04em", lineHeight: 1, color: ACC, fontVariantNumeric: "tabular-nums", minWidth: 270 }}>{Math.max(1, shown)}</div>
          <div style={{ fontSize: 64, fontWeight: 700, letterSpacing: "-0.02em" }}>languages.</div>
        </div>
        <div style={{ fontSize: 64, fontWeight: 700, letterSpacing: "-0.02em" }}>One voice.</div>
      </div>
      {cells.map((cell, i) => {
        if (i === 0 || i > NAMES.length) return null;
        const b = cellBox(cell.c, cell.r);
        const a = interpolate(frame, [appear(Math.min(i, NAMES.length - 1)), appear(Math.min(i, NAMES.length - 1)) + 9], [0, 1], { ...clamp, easing: OUT });
        if (a <= 0) return null;
        if (i === NAMES.length) {
          return <div key="yours" style={{ position: "absolute", ...b, borderRadius: 10, border: `2px dashed ${ACC}`, color: ACC, fontFamily: FONT, fontSize: 19,
            fontWeight: 700, display: "flex", alignItems: "center", justifyContent: "center", opacity: a, transform: `scale(${0.7 + 0.3 * a})` }}>+ yours</div>;
        }
        const live = i < TRACKS.length;
        const hit = live ? interpolate(frame, [voiceIn(i), voiceIn(i) + 5, voiceIn(i) + 26], [0, 1, 0.3], clamp) : 0;
        return (
          <div key={i} style={{ position: "absolute", ...b, borderRadius: 10, overflow: "hidden", opacity: a, transform: `scale(${0.7 + 0.3 * a + hit * 0.06})`,
            outline: live ? `2px solid rgba(255,106,43,${0.35 + hit * 0.65})` : "1px solid rgba(255,255,255,.07)", background: "#151516", zIndex: live ? 2 : 1 }}>
            <Img src={staticFile("intro/still.jpg")} style={{ ...crop, opacity: live ? 0.34 + hit * 0.3 : 0.2 }} />
            <div style={{ position: "absolute", inset: 0, display: "flex", alignItems: "center", justifyContent: "center", padding: "0 6px", textAlign: "center",
              fontFamily: FONT, fontSize: NAMES[i].length > 13 ? 14 : 17, fontWeight: 700, color: live ? "#fff" : "#cfcbc4", textShadow: "0 1px 8px rgba(0,0,0,.9)" }}>{NAMES[i]}</div>
          </div>
        );
      })}
      <Stage frame={END - 1} box={box} radius={26 - 16 * g} ui={0} videoFrom={f(beats.cascadeFrom)} />
      {g >= 1 ? <div style={{ position: "absolute", ...to, borderRadius: 10, outline: "2px solid #fff", display: "flex", alignItems: "flex-end", justifyContent: "center",
        paddingBottom: 6, fontFamily: FONT, fontSize: 15, fontWeight: 700, color: "#fff", textShadow: "0 1px 8px #000" }}>{TRACKS[0].name}</div> : null}
      {TRACKS.map((t, i) => {
        const vol = (fr: number) => interpolate(fr, [voiceIn(i), voiceIn(i) + 8], [0, i === 0 ? 0.5 : 0.42], clamp) * interpolate(fr, [CAS - 14, CAS], [1, 0], clamp);
        return <Audio key={t.code} src={staticFile(t.file ?? "intro/picture.mp4")} trimBefore={f(beats.cascadeFrom)} volume={vol} />;
      })}
    </AbsoluteFill>
  );
};

const Linear: React.FC = () => {
  const frame = useCurrentFrame();
  const intro = interpolate(frame, [0, 16], [0, 1], { ...clamp, easing: OUT });
  const span = (i: number) => [f(order[i].from), i + 1 < order.length ? f(order[i + 1].from) : END];
  const gain = (i: number) => (fr: number) => {
    const [a, b] = span(i);
    const up = i === 0 ? 1 : interpolate(fr, [a - XF, a], [0, 1], clamp);
    const down = i === order.length - 1 ? interpolate(fr, [END - 6, END], [1, 0.6], clamp) : interpolate(fr, [b - XF, b], [1, 0], clamp);
    return Math.min(up, down);
  };
  return (
    <AbsoluteFill style={{ background: BG }}>
      <AbsoluteFill style={{ background: "radial-gradient(1200px 700px at 50% 42%, rgba(255,106,43,.07), rgba(11,11,12,0) 70%)" }} />
      <div style={{ position: "absolute", left: STAGE.x, right: STAGE.x, top: 36, display: "flex", justifyContent: "space-between", alignItems: "baseline", opacity: intro }}>
        <div style={{ fontFamily: FONT, fontSize: 26, fontWeight: 700, color: "#f4f2ee" }}>VibeRick Dub</div>
        <div style={{ fontFamily: MONO, fontSize: 17, letterSpacing: "0.14em", color: "#8d8a84" }}>ONE VIDEO · ONE VOICE · 125 LANGUAGES</div>
      </div>
      <div style={{ opacity: intro, transform: `scale(${0.985 + 0.015 * intro})`, transformOrigin: "50% 45%", position: "absolute", inset: 0 }}>
        <Stage frame={frame} box={{ left: STAGE.x, top: STAGE.y, width: STAGE.w, height: STAGE.h }} radius={26} ui={1} />
      </div>
      <Wave frame={frame} opacity={intro} />
      <Audio src={staticFile("intro/picture.mp4")} volume={gain(0)} />
      {order.map((b, i) => (byCode[b.code].file ? <Audio key={b.code} src={staticFile(byCode[b.code].file!)} volume={gain(i)} /> : null))}
    </AbsoluteFill>
  );
};

const Line: React.FC<{ at: number; children: React.ReactNode }> = ({ at, children }) => {
  const frame = useCurrentFrame();
  const a = interpolate(frame, [at, at + 14], [0, 1], { ...clamp, easing: OUT });
  return <div style={{ height: 132, overflow: "hidden" }}><div style={{ transform: `translateY(${(1 - a) * 132}px)`, lineHeight: "132px" }}>{children}</div></div>;
};

const Finish: React.FC = () => {
  const frame = useCurrentFrame();
  const url = interpolate(frame, [30, 44], [0, 1], clamp);
  return (
    <AbsoluteFill style={{ background: BG, alignItems: "center", justifyContent: "center", fontFamily: FONT, color: "#fff" }}>
      <AbsoluteFill style={{ background: "radial-gradient(900px 520px at 50% 50%, rgba(255,106,43,.10), rgba(11,11,12,0) 70%)" }} />
      <div style={{ fontSize: 118, fontWeight: 700, letterSpacing: "-0.03em", textAlign: "center" }}>
        <Line at={2}>One video.</Line>
        <Line at={9}><span style={{ color: ACC }}>125 languages.</span></Line>
        <Line at={16}>Your own voice.</Line>
      </div>
      <div style={{ position: "absolute", bottom: 120, fontFamily: MONO, fontSize: 26, letterSpacing: "0.06em", color: "#8d8a84", opacity: url }}>viberick-dub.web.app</div>
    </AbsoluteFill>
  );
};

export const IntroFilm: React.FC = () => (
  <AbsoluteFill style={{ background: BG }}>
    <Sequence durationInFrames={END}><Linear /></Sequence>
    <Sequence from={END} durationInFrames={CAS}><Grid /></Sequence>
    <Sequence from={END + CAS} durationInFrames={FIN}><Finish /></Sequence>
  </AbsoluteFill>
);
