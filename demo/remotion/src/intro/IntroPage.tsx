// Demo-video cold open: the showcase page itself. One clip, the language pills light up one after another
// as the same sentence passes from language to language, then every language at once.
import React from "react";
import { AbsoluteFill, Easing, Sequence, interpolate, staticFile, useCurrentFrame } from "remotion";
import { Audio, Video } from "@remotion/media";
import beats from "./beats.json";
import data from "./intro.json";
import { ACC, Cascade, EndCard, FONT, FPS, TRACKS, byCode, clamp, f } from "./Intro";

const XF = 4;
const GROW = 14;                       // frames: the stage grows to fill the frame before the grid
const STAGE = { x: 320, y: 132, w: 1280, h: 720 };
export const introPageFrames = f(beats.linearEnd + beats.cascadeSeconds + beats.endSeconds);

const Page: React.FC = () => {
  const frame = useCurrentFrame();
  const t = frame / FPS;
  const order = beats.linear;
  const end = f(beats.linearEnd);
  const idx = order.reduce((k, b, i) => (t >= b.from ? i : k), 0);
  const cur = byCode[order[idx].code];
  const fixed = (order[idx] as { caption?: string }).caption;
  const cue = fixed ? { text: fixed } : cur.cues.find(c => t >= c.from && t < c.to);
  const span = (i: number) => [f(order[i].from), i + 1 < order.length ? f(order[i + 1].from) : end];
  const gain = (i: number) => (fr: number) => {
    const [a, b] = span(i);
    const up = i === 0 ? 1 : interpolate(fr, [a - XF, a], [0, 1], clamp);
    const down = i === order.length - 1 ? 1 : interpolate(fr, [b - XF, b], [1, 0], clamp);
    return Math.min(up, down);
  };
  const g = interpolate(frame, [end - GROW, end], [0, 1], { ...clamp, easing: Easing.bezier(0.7, 0, 0.2, 1) });
  const box = { left: STAGE.x * (1 - g), top: STAGE.y * (1 - g), width: STAGE.w + (1920 - STAGE.w) * g, height: STAGE.h + (1080 - STAGE.h) * g };
  const chrome = 1 - interpolate(frame, [end - GROW, end - GROW + 6], [0, 1], clamp);
  const intro = interpolate(frame, [0, 14], [0, 1], { ...clamp, easing: Easing.bezier(0.16, 1, 0.3, 1) });
  const k = box.width / 1920;           // caption and label scale with the stage
  const pills = [...TRACKS.map(tr => tr.name), ];
  const activeName = cur.name;
  const since = frame - f(order[idx].from);
  const pop = interpolate(since, [0, 4, 10], [0.86, 1.08, 1], clamp);
  return (
    <AbsoluteFill style={{ background: "#0c0c0d", fontFamily: FONT, color: "#f4f2ee" }}>
      <div style={{ opacity: chrome * intro, position: "absolute", left: STAGE.x, right: STAGE.x, top: 34, display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
        <div style={{ fontSize: 54, fontWeight: 700, letterSpacing: "-0.02em" }}>Your voice. <span style={{ color: ACC }}>Every language.</span></div>
        <div style={{ fontSize: 24, fontWeight: 600, color: "#9a968f" }}>VibeRick Dub</div>
      </div>
      <div style={{ position: "absolute", ...box, borderRadius: 22 * (1 - g), overflow: "hidden", background: "#000" }}>
        <Video src={staticFile("intro/picture.mp4")} volume={gain(0)} style={{ width: "100%", height: "100%" }} />
        <div style={{ position: "absolute", left: "24%", right: "24%", bottom: `${2.6}%`, minHeight: `${8.6}%`, background: "#000", borderRadius: 12 * k,
          display: "flex", alignItems: "center", justifyContent: "center", padding: `${10 * k}px ${26 * k}px`, color: "#fff", fontSize: 40 * k,
          fontWeight: 500, textAlign: "center", lineHeight: 1.25 }}>{cue ? cue.text : ""}</div>
        <div style={{ position: "absolute", left: 26 * k * 1.4, top: 26 * k * 1.4, display: "flex", alignItems: "center", gap: 14, opacity: chrome }}>
          <div style={{ background: idx === 0 ? "#111214" : ACC, color: idx === 0 ? "#fff" : "#111214", padding: "10px 24px", borderRadius: 999,
            fontSize: 38, fontWeight: 700, border: "2px solid rgba(255,255,255,.2)", transform: `scale(${pop})`, transformOrigin: "left center" }}>{activeName}</div>
          <div style={{ background: "rgba(0,0,0,.72)", padding: "8px 14px", borderRadius: 9, fontSize: 21, fontWeight: 500 }}>
            {idx === 0 ? "original" : "same moment · his own voice"}</div>
        </div>
      </div>
      {order.map((b, i) => (byCode[b.code].file ? <Audio key={b.code} src={staticFile(byCode[b.code].file!)} volume={gain(i)} /> : null))}
      <div style={{ opacity: chrome * intro, position: "absolute", left: STAGE.x, right: STAGE.x, top: STAGE.y + STAGE.h + 22, display: "flex", flexWrap: "wrap", gap: 10 }}>
        {pills.map((name, i) => {
          const on = name === activeName;
          const done = order.slice(0, idx).some(b => byCode[b.code].name === name);
          return (
            <div key={name} style={{ padding: "9px 18px", borderRadius: 999, fontSize: 22, fontWeight: 600, whiteSpace: "nowrap",
              border: `2px solid ${on ? "#fff" : done ? ACC : "#34322f"}`, background: on ? "#fff" : "#161617", color: on ? "#111" : "#f4f2ee",
              transform: `scale(${on ? pop : 1})` }}>{i === 0 ? `${name} · original` : name}</div>
          );
        })}
        <div style={{ padding: "9px 18px", borderRadius: 999, fontSize: 22, fontWeight: 600, border: `2px dashed ${ACC}`, color: ACC }}>
          + {(data.others as string[]).length} more</div>
      </div>
    </AbsoluteFill>
  );
};

export const IntroPage: React.FC = () => (
  <AbsoluteFill style={{ background: "#0c0c0d" }}>
    <Sequence durationInFrames={f(beats.linearEnd)}><Page /></Sequence>
    <Sequence from={f(beats.linearEnd)} durationInFrames={f(beats.cascadeSeconds)}><Cascade /></Sequence>
    <Sequence from={f(beats.linearEnd + beats.cascadeSeconds)} durationInFrames={f(beats.endSeconds)}><EndCard /></Sequence>
  </AbsoluteFill>
);
