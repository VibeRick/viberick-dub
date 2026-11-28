// "One voice, every language": the creator's own clip, the same moment handed from language to language,
// then every language at once. Assets: demo/intro/prep.py. Beats: beats.json (seconds from the clip start).
import React from "react";
import { AbsoluteFill, Easing, Img, Sequence, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { Audio, Video } from "@remotion/media";
import data from "./intro.json";
import beats from "./beats.json";

type Cue = { from: number; to: number; text: string };
type Track = { code: string; name: string; file: string | null; cues: Cue[] };
export const TRACKS = data.tracks as Track[];
export const byCode = Object.fromEntries(TRACKS.map(t => [t.code, t]));
export const FPS = 30;
export const f = (s: number) => Math.round(s * FPS);
export const ACC = "#ff6a2b";
export const FONT = "'Inter Tight', 'Pretendard', -apple-system, 'Noto Sans', sans-serif";
export const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

export const introFrames = f(beats.linearEnd + beats.cascadeSeconds + beats.endSeconds);

const XF = 4; // frames of crossfade between languages

const Linear: React.FC = () => {
  const frame = useCurrentFrame();
  const t = frame / FPS;
  const order = beats.linear;
  const idx = order.reduce((k, b, i) => (t >= b.from ? i : k), 0);
  const cur = byCode[order[idx].code];
  const since = frame - f(order[idx].from);
  const pop = interpolate(since, [0, 8], [0, 1], { ...clamp, easing: Easing.bezier(0.16, 1, 0.3, 1) });
  const fixed = (order[idx] as { caption?: string }).caption;
  const cue = fixed ? { text: fixed } : cur.cues.find(c => t >= c.from && t < c.to);
  const span = (i: number) => [f(order[i].from), i + 1 < order.length ? f(order[i + 1].from) : f(beats.linearEnd)];
  const gain = (i: number) => (fr: number) => {
    const [a, b] = span(i);
    const up = i === 0 ? 1 : interpolate(fr, [a - XF, a], [0, 1], clamp);
    const down = i === order.length - 1 ? 1 : interpolate(fr, [b - XF, b], [1, 0], clamp);
    return Math.min(up, down);
  };
  return (
    <AbsoluteFill style={{ background: "#000" }}>
      <Video src={staticFile("intro/picture.mp4")} volume={gain(0)} style={{ width: "100%", height: "100%" }} />
      {order.map((b, i) => (byCode[b.code].file ? <Audio key={b.code} src={staticFile(byCode[b.code].file!)} volume={gain(i)} /> : null))}
      {/* covers the Korean captions burned into the picture */}
      <div style={{ position: "absolute", left: 360, right: 360, bottom: 28, minHeight: 92, background: "#000", borderRadius: 12,
        display: "flex", alignItems: "center", justifyContent: "center", padding: "12px 28px", color: "#fff", fontFamily: FONT,
        fontSize: 40, fontWeight: 500, textAlign: "center", lineHeight: 1.25 }}>{cue ? cue.text : ""}</div>
      <div style={{ position: "absolute", left: 56, top: 96, display: "flex", alignItems: "center", gap: 18, fontFamily: FONT,
        transform: `translateY(${(1 - pop) * 14}px)`, opacity: 0.25 + 0.75 * pop }}>
        <div style={{ background: idx === 0 ? "#111214" : ACC, color: idx === 0 ? "#fff" : "#111214", padding: "14px 30px", borderRadius: 999,
          fontSize: 54, fontWeight: 700, border: "2px solid rgba(255,255,255,.18)" }}>{cur.name}</div>
        <div style={{ color: "#fff", fontSize: 28, fontWeight: 500, background: "rgba(0,0,0,.72)", padding: "10px 18px", borderRadius: 10 }}>
          {idx === 0 ? "original" : "same moment · his own voice"}</div>
      </div>
      <div style={{ position: "absolute", left: 56, top: 190, display: "flex", gap: 8 }}>
        {order.map((b, i) => <div key={b.code} style={{ width: 54, height: 6, borderRadius: 3, background: i <= idx ? ACC : "rgba(255,255,255,.3)" }} />)}
      </div>
    </AbsoluteFill>
  );
};

const N = 13; // grid is N × N tiles; the centre tile fills the frame at scale N
const cells = (() => {
  const all: { c: number; r: number; d: number }[] = [];
  for (let r = 0; r < N; r++) for (let c = 0; c < N; c++) all.push({ c, r, d: Math.hypot(c - 6, (r - 6) * 0.72) + (r * N + c) * 1e-4 });
  return all.sort((a, b) => a.d - b.d);
})();

export const Cascade: React.FC = () => {
  const frame = useCurrentFrame();
  const total = f(beats.cascadeSeconds);
  const scale = interpolate(frame, [f(0.5), total - f(1.2)], [N, 1], { ...clamp, easing: Easing.bezier(0.7, 0, 0.2, 1) });
  const W = 1920 / N, H = 1080 / N;
  const names = [...TRACKS.map(t => t.name), ...(data.others as string[])];
  const out = interpolate(frame, [total - 10, total], [1, 0], clamp);
  return (
    <AbsoluteFill style={{ background: "#0c0c0d" }}>
      <AbsoluteFill style={{ transform: `scale(${scale})`, transformOrigin: "50% 50%" }}>
        {cells.map((cell, i) => {
          if (i >= names.length) return null;
          const live = i < TRACKS.length;
          const seen = scale < N / (1 + cell.d * 1.6) + 0.6;   // skip tiles still far outside the frame
          return (
            <div key={i} style={{ position: "absolute", left: cell.c * W, top: cell.r * H, width: W, height: H, overflow: "hidden",
              boxSizing: "border-box", border: "0.5px solid #0c0c0d" }}>
              {live ? <Video muted src={staticFile("intro/tile.mp4")} trimBefore={f(beats.cascadeFrom)} style={{ width: "100%", height: "100%" }} />
                : seen ? <Img src={staticFile("intro/still.jpg")} style={{ width: "100%", height: "100%", opacity: 0.6 }} /> : null}
              <div style={{ position: "absolute", left: 0, right: 0, bottom: 0, height: "24%", background: live ? ACC : "#161617",
                color: live ? "#111214" : "#d9d6d0", fontFamily: FONT, fontWeight: 700, fontSize: 15, display: "flex", alignItems: "center",
                justifyContent: "center", whiteSpace: "nowrap" }}>{names[i]}</div>
            </div>
          );
        })}
      </AbsoluteFill>
      {TRACKS.map((t, i) => {
        const enter = f(0.3 + i * 0.22);
        const vol = (fr: number) => interpolate(fr, [enter, enter + 8], [0, i === 0 ? 0.5 : 0.42], clamp) * interpolate(fr, [total - 12, total], [1, 0], clamp);
        return <Audio key={t.code} src={staticFile(t.file ?? "intro/picture.mp4")} trimBefore={f(beats.cascadeFrom)} volume={vol} />;
      })}
      <AbsoluteFill style={{ background: "#0c0c0d", opacity: 1 - out }} />
    </AbsoluteFill>
  );
};

export const EndCard: React.FC = () => {
  const frame = useCurrentFrame();
  const a = interpolate(frame, [0, 12], [0, 1], { ...clamp, easing: Easing.bezier(0.16, 1, 0.3, 1) });
  return (
    <AbsoluteFill style={{ background: "#0c0c0d", alignItems: "center", justifyContent: "center", fontFamily: FONT, color: "#fff" }}>
      <div style={{ opacity: a, transform: `translateY(${(1 - a) * 18}px)`, textAlign: "center" }}>
        <div style={{ fontSize: 112, fontWeight: 700, letterSpacing: "-0.02em", lineHeight: 1.05 }}>One video. <span style={{ color: ACC }}>125 languages.</span></div>
        <div style={{ fontSize: 112, fontWeight: 700, letterSpacing: "-0.02em", lineHeight: 1.05 }}>Your own voice.</div>
        <div style={{ marginTop: 40, fontSize: 36, color: "#9a968f", fontWeight: 500 }}>VibeRick Dub · viberick-dub.web.app</div>
      </div>
    </AbsoluteFill>
  );
};

export const Intro: React.FC = () => {
  useVideoConfig();
  return (
    <AbsoluteFill style={{ background: "#0c0c0d" }}>
      <Sequence durationInFrames={f(beats.linearEnd)}><Linear /></Sequence>
      <Sequence from={f(beats.linearEnd)} durationInFrames={f(beats.cascadeSeconds)}><Cascade /></Sequence>
      <Sequence from={f(beats.linearEnd + beats.cascadeSeconds)} durationInFrames={f(beats.endSeconds)}><EndCard /></Sequence>
    </AbsoluteFill>
  );
};
