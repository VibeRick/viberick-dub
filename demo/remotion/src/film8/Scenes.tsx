// Finale film, animated scenes. Narration lengths and the real agent-fix takes come from demo/film8/prep.py.
import React from "react";
import { AbsoluteFill, Easing, Sequence, interpolate, staticFile, useCurrentFrame } from "remotion";
import { Audio, Video } from "@remotion/media";
import data from "./data.json";
import { IntroFilm, introFilmFrames } from "../intro/IntroFilm";

const FPS = 30;
const f = (s: number) => Math.round(s * FPS);
const BG = "#0b0b0c", INK = "#f4f2ee", MUT = "#8d8a84", ACC = "#ff6a2b", RED = "#ff7a66", GRN = "#62d68c", AMB = "#f0b44c", CARD = "#141415", LINE = "rgba(255,255,255,.1)";
const FONT = "'Inter Tight', 'Pretendard', -apple-system, 'Noto Sans', sans-serif";
const MONO = "'JetBrains Mono', 'SF Mono', Menlo, monospace";
const OUT = Easing.bezier(0.16, 1, 0.3, 1);
const cl = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const N = data.narration as Record<string, number>;

/** 0→1 starting at second `at` (scene time), over `d` seconds. */
const useIn = (at: number, d = 0.5) => interpolate(useCurrentFrame(), [f(at), f(at + d)], [0, 1], { ...cl, easing: OUT });
const Rise: React.FC<{ at: number; d?: number; y?: number; style?: React.CSSProperties; children: React.ReactNode }> = ({ at, d, y = 26, style, children }) => {
  const a = useIn(at, d);
  return <div style={{ opacity: a, transform: `translateY(${(1 - a) * y}px)`, ...style }}>{children}</div>;
};
const Frame: React.FC<{ kicker: string; children: React.ReactNode; glow?: string }> = ({ kicker, children, glow = "50% 40%" }) => {
  const a = useIn(0, 0.5);
  return (
    <AbsoluteFill style={{ background: BG, fontFamily: FONT, color: INK }}>
      <AbsoluteFill style={{ background: `radial-gradient(1100px 640px at ${glow}, rgba(255,106,43,.075), rgba(11,11,12,0) 70%)` }} />
      <div style={{ position: "absolute", left: 120, right: 120, top: 64, display: "flex", justifyContent: "space-between", opacity: a }}>
        <div style={{ fontFamily: MONO, fontSize: 19, letterSpacing: "0.16em", color: ACC }}>{kicker}</div>
        <div style={{ fontSize: 22, fontWeight: 700, color: MUT }}>VibeRick Dub</div>
      </div>
      {children}
    </AbsoluteFill>
  );
};
const H: React.FC<{ at?: number; children: React.ReactNode; size?: number; style?: React.CSSProperties }> = ({ at = 0.15, children, size = 84, style }) => (
  <Rise at={at} style={{ fontSize: size, fontWeight: 700, letterSpacing: "-0.025em", lineHeight: 1.04, ...style }}>{children}</Rise>
);
const Bars: React.FC<{ env: number[]; w: number; h: number; color: string; upTo?: number; dim?: number }> = ({ env, w, h, color, upTo = 1e9, dim = 0.18 }) => {
  const step = w / env.length;
  return (
    <svg width={w} height={h} style={{ display: "block" }}>
      {env.map((v, i) => { const bh = 2 + v * (h - 4); return <rect key={i} x={i * step} y={(h - bh) / 2} width={Math.max(1.5, step - 1.2)} height={bh} rx={1} fill={color} opacity={i <= upTo ? 1 : dim} />; })}
    </svg>
  );
};

// ---------- Problem + bridge ----------
const ROLES = [["Translator", "rewrites every line"], ["Voice actors", "one per speaker, per language"], ["Dubbing director", "listens to every take"], ["Sound editor", "fits it to the picture"]];
export const problemFrames = f(N.P + 0.7 + N.B + 0.9);
export const Problem: React.FC = () => {
  const frame = useCurrentFrame();
  const tB = N.P + 0.7;                       // bridge line starts
  const merge = interpolate(frame, [f(tB + 0.2), f(tB + 1.3)], [0, 1], { ...cl, easing: Easing.bezier(0.7, 0, 0.2, 1) });
  const fade = interpolate(frame, [f(11.4), f(12.2)], [1, 0.38], cl) * (1 - merge) + merge;
  const price = Math.round(interpolate(frame, [f(8.6), f(10.2)], [20, 200], { ...cl, easing: OUT }));
  const W = 390, GAP = 28, X0 = 120;
  return (
    <Frame kicker="THE PROBLEM">
      <Audio src={staticFile("film8/nP.wav")} />
      <Sequence from={f(tB)}><Audio src={staticFile("film8/nB.wav")} /></Sequence>
      <div style={{ position: "absolute", left: 120, top: 150, right: 120, opacity: 1 - merge }}>
        <H at={0.2}>Sixteen languages. <span style={{ color: MUT }}>One recording.</span></H>
        <Rise at={3.3} style={{ fontSize: 40, fontWeight: 600, color: "#cfcbc4", marginTop: 26 }}>Dubbing a video used to take a studio.</Rise>
      </div>
      <div style={{ position: "absolute", left: 120, top: 150, right: 120, opacity: merge }}>
        <H at={tB + 0.3}>One agent does the <span style={{ color: ACC }}>whole team's job.</span></H>
      </div>
      {ROLES.map(([name, what], i) => {
        const a = interpolate(frame, [f(4.2 + i * 0.75), f(4.8 + i * 0.75)], [0, 1], { ...cl, easing: OUT });
        const x = X0 + i * (W + GAP), cx = 960 - W / 2;
        const left = x + (cx - x) * merge * 0.86, top = 440 + merge * (10 + i * 0);
        return (
          <div key={name} style={{ position: "absolute", left, top: top + (1 - a) * 30, width: W, height: 220, borderRadius: 22, background: CARD, border: `1px solid ${LINE}`,
            padding: 28, opacity: a * fade * (1 - merge * 0.75), transform: `scale(${1 - merge * 0.12}) rotate(${merge * (i - 1.5) * 2.2}deg)` }}>
            <div style={{ width: 44, height: 44, borderRadius: 12, background: "rgba(255,255,255,.08)", fontFamily: MONO, fontSize: 20, display: "flex", alignItems: "center", justifyContent: "center", color: MUT }}>{`0${i + 1}`}</div>
            <div style={{ fontSize: 36, fontWeight: 700, marginTop: 22 }}>{name}</div>
            <div style={{ fontSize: 22, color: MUT, marginTop: 6 }}>{what}</div>
          </div>
        );
      })}
      <div style={{ position: "absolute", left: 960 - 330, top: 420, width: 660, height: 270, borderRadius: 28, background: ACC, color: "#111", padding: "34px 40px",
        opacity: interpolate(merge, [0.55, 1], [0, 1], cl), transform: `scale(${0.9 + 0.1 * merge})`, boxShadow: "0 30px 120px rgba(255,106,43,.35)" }}>
        <div style={{ fontFamily: MONO, fontSize: 18, letterSpacing: "0.14em" }}>VIBERICK DUB · BUILT ON GEMINI</div>
        <div style={{ fontSize: 58, fontWeight: 700, letterSpacing: "-0.02em", marginTop: 8 }}>One agent</div>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 8, marginTop: 16 }}>
          {["hears", "translates", "casts", "speaks", "listens", "fixes"].map(v => <div key={v} style={{ border: "2px solid #111", borderRadius: 999, padding: "5px 16px", fontSize: 24, fontWeight: 600 }}>{v}</div>)}
        </div>
      </div>
      <div style={{ position: "absolute", left: 120, right: 120, top: 760, display: "flex", alignItems: "baseline", gap: 26, opacity: (1 - merge) }}>
        <Rise at={8.4} style={{ fontSize: 130, fontWeight: 700, letterSpacing: "-0.04em", color: ACC, fontVariantNumeric: "tabular-nums" }}>${"20"}–{price}</Rise>
        <Rise at={8.9} style={{ fontSize: 40, fontWeight: 600, color: "#cfcbc4" }}>per minute, per language. And days of waiting.</Rise>
      </div>
      <div style={{ position: "absolute", left: 120, top: 940, opacity: 1 - merge }}>
        <Rise at={12.0} style={{ fontSize: 40, fontWeight: 600 }}>So most creators never do it.</Rise></div>
    </Frame>
  );
};

// ---------- Agent checks its own work ----------
const FX = data.fixes as { id: number; source: string; first: string; issue: string; final: string; badSec: number; goodSec: number; badEnv: number[]; goodEnv: number[] }[];
const tA = FX[0].badSec + 0.5;                       // narration starts after the first take is heard
const tGood = tA + N.A + 0.4;
export const agentFrames = f(tGood + FX[0].goodSec + 0.9);
const Step: React.FC<{ at: number; tag: string; color: string; children: React.ReactNode }> = ({ at, tag, color, children }) => (
  <Rise at={at} y={18} style={{ display: "flex", gap: 20, alignItems: "flex-start", marginTop: 18 }}>
    <div style={{ fontFamily: MONO, fontSize: 19, letterSpacing: "0.08em", color, width: 190, flex: "none", paddingTop: 8 }}>{tag}</div>
    <div style={{ fontSize: 33, fontWeight: 500, lineHeight: 1.3 }}>{children}</div>
  </Rise>
);
export const Agent: React.FC = () => {
  const frame = useCurrentFrame();
  const a = FX[0], b = FX[1];
  const badHead = Math.floor((frame / f(a.badSec)) * a.badEnv.length);
  const goodHead = Math.floor(((frame - f(tGood)) / f(a.goodSec)) * a.goodEnv.length);
  const flip = interpolate(frame, [f(tA + 8.6), f(tA + 9.2)], [0, 1], cl);
  const second = useIn(tA + 11.6, 0.6);
  return (
    <Frame kicker="THE AGENT CHECKS ITS OWN WORK" glow="30% 55%">
      <Audio src={staticFile("film8/bad4.wav")} />
      <Sequence from={f(tA)}><Audio src={staticFile("film8/nA.wav")} /></Sequence>
      <Sequence from={f(tGood)}><Audio src={staticFile("film8/good4.wav")} /></Sequence>
      <div style={{ position: "absolute", left: 120, top: 138, right: 120 }}><H size={76}>It listens to every line it makes.</H></div>
      <div style={{ position: "absolute", left: 120, top: 268, width: 1120 - second * 0, borderRadius: 26, background: CARD, border: `1px solid ${LINE}`, padding: "30px 38px 34px" }}>
        <div style={{ fontFamily: MONO, fontSize: 18, letterSpacing: "0.1em", color: MUT }}>LINE 4 · KOREAN → ENGLISH · REAL JOB</div>
        <div style={{ fontSize: 34, fontWeight: 600, marginTop: 10 }}>“{a.source}”</div>
        <div style={{ height: 1, background: LINE, margin: "22px 0 6px" }} />
        <Step at={0.1} tag="① SPEAK" color={MUT}>
          <div style={{ color: flip > 0.5 ? MUT : INK, textDecoration: flip > 0.5 ? "line-through" : "none" }}>{a.first}</div>
          <div style={{ marginTop: 10 }}><Bars env={a.badEnv} w={720} h={54} color={frame < f(tA + 4.2) ? INK : RED} upTo={badHead} /></div>
        </Step>
        <Step at={tA + 4.2} tag="② GEMINI LISTENS" color={RED}>
          <span style={{ color: RED }}>✗ heard “<b>amazed</b>”. The script says “<b>made</b>”.</span>
        </Step>
        <Step at={tA + 8.6} tag="③ REWRITE · RE-SPEAK" color={ACC}>
          <div>{a.final}</div>
          <div style={{ marginTop: 10 }}><Bars env={a.goodEnv} w={720} h={54} color={GRN} upTo={frame >= f(tGood) ? goodHead : -1} dim={0.3} /></div>
        </Step>
        <Step at={tA + 10.4} tag="④ LISTENS AGAIN" color={GRN}><span style={{ color: GRN }}>✓ right language · every word · same meaning · fits the time</span></Step>
      </div>
      <div style={{ position: "absolute", left: 1280, top: 268, width: 520, opacity: second, transform: `translateX(${(1 - second) * 40}px)` }}>
        <div style={{ borderRadius: 26, background: CARD, border: `1px solid ${LINE}`, padding: "28px 30px" }}>
          <div style={{ fontFamily: MONO, fontSize: 17, letterSpacing: "0.1em", color: MUT }}>LINE 18 · WRONG MEANING</div>
          <div style={{ fontSize: 26, fontWeight: 600, marginTop: 10 }}>“{b.source}”</div>
          <div style={{ fontSize: 25, color: MUT, textDecoration: "line-through", marginTop: 16 }}>{b.first}</div>
          <div style={{ fontSize: 22, color: RED, marginTop: 8 }}>✗ meaning deviates from the source</div>
          <Rise at={tA + 13.2} y={12} style={{ fontSize: 26, marginTop: 14 }}>{b.final}</Rise>
          <Rise at={tA + 13.8} y={12} style={{ fontSize: 22, color: GRN, marginTop: 8 }}>✓ passed</Rise>
        </div>
        <Rise at={tA + 15.0} style={{ marginTop: 20, borderRadius: 22, border: `2px solid ${AMB}`, color: AMB, padding: "20px 26px", fontSize: 27, fontWeight: 600 }}>
          Still wrong after 4 tries → flagged for a human, never hidden.</Rise>
      </div>
    </Frame>
  );
};

// ---------- Timing ----------
const TM = data.timing as { seconds: number; src: number[]; dub: number[] };
export const timingFrames = f(N.T + 1.1);
const pauses = (() => {            // source silences of 0.3 s or more
  const out: [number, number][] = []; let s = -1;
  TM.src.forEach((v, i) => { if (v < 0.09) { if (s < 0) s = i; } else { if (s >= 0 && i - s >= 9) out.push([s, i]); s = -1; } });
  return out;
})();
export const Timing: React.FC = () => {
  const frame = useCurrentFrame();
  const W = 1680, n = TM.src.length;
  const draw = interpolate(frame, [f(0.6), f(6.5)], [0, n], { ...cl, easing: Easing.bezier(0.3, 0, 0.3, 1) });
  const band = useIn(7.0, 0.7);
  const num = interpolate(frame, [f(9.6), f(10.8)], [0, 0.77], { ...cl, easing: OUT });
  return (
    <Frame kicker="TIMING" glow="60% 60%">
      <Audio src={staticFile("film8/nT.wav")} />
      <div style={{ position: "absolute", left: 120, top: 138, right: 120 }}><H size={76}>Rewritten to fit. <span style={{ color: ACC }}>Never sped up.</span></H></div>
      <div style={{ position: "absolute", left: 120, top: 300, width: W }}>
        {pauses.map(([s, e], i) => <div key={i} style={{ position: "absolute", left: (s / n) * W, width: ((e - s) / n) * W, top: 34, height: 322, background: "rgba(255,255,255,.07)",
          borderLeft: "1px dashed rgba(255,255,255,.35)", borderRight: "1px dashed rgba(255,255,255,.35)", opacity: band }} />)}
        <div style={{ fontFamily: MONO, fontSize: 18, letterSpacing: "0.1em", color: MUT, marginBottom: 12 }}>ORIGINAL · 한국어 · 13 seconds of my video</div>
        <Bars env={TM.src} w={W} h={120} color={INK} upTo={draw} dim={0.08} />
        <div style={{ height: 34 }} />
        <div style={{ fontFamily: MONO, fontSize: 18, letterSpacing: "0.1em", color: ACC, marginBottom: 12 }}>DUB · ENGLISH · same voice, same clock</div>
        <Bars env={TM.dub} w={W} h={120} color={ACC} upTo={draw} dim={0.08} />
        <Rise at={7.2} y={10} style={{ fontFamily: MONO, fontSize: 18, color: "#cfcbc4", marginTop: 16 }}>▏shaded = where I paused. The dub pauses there too.</Rise>
      </div>
      <div style={{ position: "absolute", left: 120, right: 120, top: 760, display: "flex", gap: 60, alignItems: "flex-end" }}>
        <Rise at={9.4}>
          <div style={{ fontSize: 150, fontWeight: 700, letterSpacing: "-0.04em", color: ACC, lineHeight: 1, fontVariantNumeric: "tabular-nums" }}>{num.toFixed(2)}</div>
          <div style={{ fontSize: 26, color: "#cfcbc4", marginTop: 8 }}>overlap with the original speech</div>
        </Rise>
        <Rise at={11.2}>
          <div style={{ fontSize: 96, fontWeight: 700, letterSpacing: "-0.04em", color: MUT, lineHeight: 1 }}>0.73</div>
          <div style={{ fontSize: 26, color: MUT, marginTop: 8 }}>professional human dubs</div>
        </Rise>
        <Rise at={11.6} style={{ fontSize: 19, color: MUT, maxWidth: 560, lineHeight: 1.4, marginLeft: "auto" }}>
          Our figure: one 3-minute podcast into French, three runs, measured by forced alignment. Human figure: Brannon et al. 2023, films and TV. A reference point, not a head-to-head test.</Rise>
      </div>
    </Frame>
  );
};

// ---------- Conversations: one voice per speaker ----------
const POD = data.podcast as { seconds: number; speakers: { voice: string; why: string }[]; lines: { spk: number; from: number; to: number }[]; cues: { from: number; to: number; text: string }[] };
const DUB_AT = 10.3;                          // the dub takes over here: the host welcomes the guest, the guest answers
export const voicesFrames = f(POD.seconds + 0.2);
const SPK = ["#ffb38f", "#8fc2ff"];           // guest, host
export const Voices: React.FC = () => {
  const frame = useCurrentFrame();
  const t = frame / FPS;
  const dub = interpolate(frame, [f(DUB_AT) - 5, f(DUB_AT)], [0, 1], cl);
  const cue = POD.cues.find(c => t >= c.from && t < c.to && c.from >= DUB_AT - 0.2);
  const W = 1680, talking = POD.lines.find(l => t >= l.from && t < l.to)?.spk;
  const roles = ["GUEST", "HOST"];
  return (
    <Frame kicker="CONVERSATIONS" glow="35% 50%">
      <Sequence from={f(0.3)}><Audio src={staticFile("film8/nM.wav")} /></Sequence>
      <Audio src={staticFile("film8/pod.es.m4a")} volume={fr => interpolate(fr, [f(DUB_AT) - 5, f(DUB_AT)], [0, 1], cl)} />
      <div style={{ position: "absolute", left: 120, top: 132, right: 120 }}><H size={70}>Every speaker gets <span style={{ color: ACC }}>a voice of their own.</span></H></div>
      <div style={{ position: "absolute", left: 120, top: 250, width: 1040, height: 585, borderRadius: 24, overflow: "hidden", background: "#000", outline: `1px solid ${LINE}` }}>
        <Video src={staticFile("film8/pod.mp4")} volume={fr => interpolate(fr, [f(DUB_AT) - 5, f(DUB_AT)], [0.16, 0], cl)} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
        <div style={{ position: "absolute", left: 22, top: 22, display: "flex", gap: 10, alignItems: "center" }}>
          <div style={{ background: dub > 0.5 ? ACC : "#111214", color: dub > 0.5 ? "#111" : "#fff", borderRadius: 999, padding: "8px 20px", fontSize: 30, fontWeight: 700, border: "2px solid rgba(255,255,255,.2)" }}>{dub > 0.5 ? "Español" : "English"}</div>
          <div style={{ background: "rgba(0,0,0,.72)", borderRadius: 8, padding: "6px 12px", fontSize: 19 }}>{dub > 0.5 ? "dubbed · two cast voices" : "original"}</div>
        </div>
        <div style={{ position: "absolute", left: "12%", right: "12%", bottom: 22, textAlign: "center", fontSize: 34, fontWeight: 600, color: "#fff", textShadow: "0 2px 12px #000, 0 0 3px #000", opacity: cue ? 1 : 0 }}>{cue ? cue.text : ""}</div>
      </div>
      <div style={{ position: "absolute", left: 1200, top: 250, width: 600 }}>
        {[1, 0].map((k, i) => {
          const sp = POD.speakers[k];
          const on = talking === k;
          return (
            <Rise key={k} at={2.6 + i * 2.0} style={{ marginBottom: 18 }}>
              <div style={{ borderRadius: 22, background: CARD, border: `2px solid ${on ? SPK[k] : LINE}`, padding: "22px 26px", boxShadow: on ? `0 0 50px ${SPK[k]}33` : "none" }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <div style={{ fontFamily: MONO, fontSize: 18, letterSpacing: "0.12em", color: SPK[k] }}>● {roles[k]}</div>
                  <div style={{ fontSize: 22, fontWeight: 700, border: `2px solid ${SPK[k]}`, color: SPK[k], borderRadius: 999, padding: "3px 14px" }}>voice: {sp.voice}</div>
                </div>
                <div style={{ fontSize: 18, color: MUT, marginTop: 12, fontFamily: MONO }}>GEMINI LISTENED AND HEARD</div>
                <div style={{ fontSize: 26, fontWeight: 500, marginTop: 4, lineHeight: 1.3 }}>“{sp.why.replace(/^The speaker has an? /, "").replace(/ suitable for podcasting\.?$/, "").replace(/\.$/, "")}”</div>
              </div>
            </Rise>
          );
        })}
        <Rise at={7.0} style={{ borderRadius: 22, border: `2px solid ${GRN}`, color: GRN, padding: "18px 26px", fontSize: 26, fontWeight: 600 }}>
          Not cloned. No consent on file, so the agent casts a matching voice instead.</Rise>
      </div>
      <div style={{ position: "absolute", left: 120, top: 872, width: W }}>
        {[1, 0].map((k, row) => (
          <div key={k} style={{ position: "relative", height: 34, marginBottom: 10 }}>
            <div style={{ position: "absolute", left: 0, top: 6, fontFamily: MONO, fontSize: 17, color: SPK[k], width: 90 }}>{roles[k]}</div>
            <div style={{ position: "absolute", left: 100, right: 0, top: 15, height: 2, background: "rgba(255,255,255,.08)" }} />
            {POD.lines.filter(l => l.spk === k && l.to - l.from > 0.3).map((l, i) => (
              <div key={i} style={{ position: "absolute", left: 100 + (l.from / POD.seconds) * (W - 100), width: ((l.to - l.from) / POD.seconds) * (W - 100) - 3, top: 4, height: 26, borderRadius: 7,
                background: SPK[k], opacity: t >= l.from ? (t < l.to ? 1 : 0.55) : 0.18 }} />
            ))}
            {row === 0 ? null : null}
          </div>
        ))}
        <div style={{ position: "absolute", left: 100 + (Math.min(t, POD.seconds) / POD.seconds) * (W - 100), top: -4, width: 2, height: 86, background: "#fff" }} />
        <div style={{ position: "absolute", left: 100 + (DUB_AT / POD.seconds) * (W - 100) + 8, top: 78, fontFamily: MONO, fontSize: 16, color: ACC, opacity: 0.4 + 0.6 * dub }}>▲ dub takes over</div>
      </div>
      <div style={{ position: "absolute", left: 120, bottom: 28, fontSize: 16, color: MUT }}>Source: NASA Johnson, Houston We Have a Podcast, Ep. 200. Public domain. NASA does not endorse VibeRick Dub.</div>
    </Frame>
  );
};

// ---------- The music stays ----------
const MU = data.music as { lead: number; pass: number; cues: { from: number; to: number; text: string }[]; voice: number[]; bed: number[]; dub: number[] };
const P1 = MU.lead + 0.2, P2 = P1 + MU.pass;       // pass 1: music only · pass 2: the dub over the same music
export const musicFrames = f(P2 + MU.pass + 0.3);
const TEAL = "#6fd3c7";
export const Music: React.FC = () => {
  const frame = useCurrentFrame();
  const t = frame / FPS;
  const phase = t < P1 ? 0 : t < P2 ? 1 : 2;
  const local = phase === 1 ? t - P1 : phase === 2 ? t - P2 : 0;
  const head = Math.floor((local / MU.pass) * MU.voice.length);
  const split = interpolate(frame, [f(2.6), f(3.8)], [0, 1], { ...cl, easing: OUT });
  const cue = phase === 2 ? MU.cues.find(c => local >= c.from && local < c.to) : undefined;
  const flash = phase === 2 ? interpolate(frame, [f(P2), f(P2) + 8], [0.55, 0], cl) : phase === 1 ? interpolate(frame, [f(P1), f(P1) + 8], [0.4, 0], cl) : 0;
  const W = 640;
  const badge = [["English", "original mix", "#111214", "#fff"], ["Music only", "the voice is lifted off", TEAL, "#111"], ["Español", "dub laid back over the same music", ACC, "#111"]][phase];
  const Lane: React.FC<{ label: string; color: string; env: number[]; on: boolean; struck?: boolean; note?: string }> = ({ label, color, env, on, struck, note }) => (
    <div style={{ marginBottom: 18, opacity: on ? 1 : 0.35 }}>
      <div style={{ display: "flex", justifyContent: "space-between", fontFamily: MONO, fontSize: 17, letterSpacing: "0.1em", color, marginBottom: 8 }}>
        <span style={{ textDecoration: struck ? "line-through" : "none" }}>{label}</span><span style={{ color: MUT }}>{note}</span></div>
      <Bars env={env} w={W} h={74} color={color} upTo={phase === 0 ? -1 : head} dim={phase === 0 ? 0.6 : 0.22} />
    </div>
  );
  return (
    <Frame kicker="MUSIC AND VOICE" glow="65% 55%">
      <Sequence from={f(0.3)}><Audio src={staticFile("film8/nS.wav")} /></Sequence>
      <div style={{ position: "absolute", left: 120, top: 132, right: 120 }}><H size={70}>The voice changes. <span style={{ color: TEAL }}>The music stays.</span></H></div>
      <div style={{ position: "absolute", left: 120, top: 250, width: 1040, height: 585, borderRadius: 24, overflow: "hidden", background: "#000", outline: `1px solid ${LINE}` }}>
        <Sequence durationInFrames={f(P1)}><Video src={staticFile("film8/mus.mp4")} volume={0.2} style={{ width: "100%", height: "100%", objectFit: "cover" }} /></Sequence>
        <Sequence from={f(P1)} durationInFrames={f(MU.pass)}><Video src={staticFile("film8/mus.mp4")} muted trimBefore={f(MU.lead)} style={{ width: "100%", height: "100%", objectFit: "cover" }} /></Sequence>
        <Sequence from={f(P2)}><Video src={staticFile("film8/mus.mp4")} muted trimBefore={f(MU.lead)} style={{ width: "100%", height: "100%", objectFit: "cover" }} /></Sequence>
        <div style={{ position: "absolute", inset: 0, background: "#fff", opacity: flash }} />
        <div style={{ position: "absolute", left: 22, top: 22, display: "flex", gap: 10, alignItems: "center" }}>
          <div style={{ background: badge[2], color: badge[3], borderRadius: 999, padding: "8px 20px", fontSize: 30, fontWeight: 700, border: "2px solid rgba(255,255,255,.2)" }}>{badge[0]}</div>
          <div style={{ background: "rgba(0,0,0,.72)", borderRadius: 8, padding: "6px 12px", fontSize: 19 }}>{badge[1]}</div>
        </div>
        {phase > 0 ? <div style={{ position: "absolute", right: 22, top: 26, fontFamily: MONO, fontSize: 18, color: "#fff", background: "rgba(0,0,0,.72)", borderRadius: 8, padding: "6px 12px" }}>same 6 seconds · {phase} of 2</div> : null}
        <div style={{ position: "absolute", left: "12%", right: "12%", bottom: 22, textAlign: "center", fontSize: 34, fontWeight: 600, color: "#fff", textShadow: "0 2px 12px #000, 0 0 3px #000" }}>{cue ? cue.text : ""}</div>
      </div>
      <Sequence from={f(P1)} durationInFrames={f(MU.pass)}><Audio src={staticFile("film8/mus.bed.m4a")} /></Sequence>
      <Sequence from={f(P2)}><Audio src={staticFile("film8/mus.es.m4a")} /></Sequence>
      <div style={{ position: "absolute", left: 1200, top: 250, width: W }}>
        <Rise at={0.8}>
          <div style={{ opacity: 1 - split, height: (1 - split) * 120, overflow: "hidden" }}>
            <div style={{ fontFamily: MONO, fontSize: 17, letterSpacing: "0.1em", color: INK, marginBottom: 8 }}>ONE SOUNDTRACK</div>
            <Bars env={MU.voice.map((v, i) => Math.min(1, v * 0.7 + MU.bed[i] * 0.6))} w={W} h={74} color={INK} />
          </div>
        </Rise>
        <div style={{ opacity: split, transform: `translateY(${(1 - split) * 20}px)` }}>
          {phase < 2
            ? <Lane label="VOICE · ENGLISH" color={INK} env={MU.voice} on={phase !== 1} struck={phase === 1} note={phase === 1 ? "muted" : "separated"} />
            : <Lane label="VOICE · ESPAÑOL" color={ACC} env={MU.dub} on note="cast voice, checked by Gemini" />}
          <Lane label="MUSIC" color={TEAL} env={MU.bed} on note="kept as it was" />
        </div>
        <Rise at={P1 + 0.3} style={{ marginTop: 10, borderRadius: 20, border: `2px solid ${TEAL}`, color: TEAL, padding: "16px 22px", fontSize: 25, fontWeight: 600 }}>
          His lips move. You hear only the music.</Rise>
        <Rise at={P2 + 0.3} style={{ marginTop: 14, borderRadius: 20, border: `2px solid ${ACC}`, color: ACC, padding: "16px 22px", fontSize: 25, fontWeight: 600 }}>
          Now the dub sits on that same music.</Rise>
      </div>
      <div style={{ position: "absolute", left: 120, bottom: 28, fontSize: 16, color: MUT }}>Source: NASA Johnson, Houston We Have a Podcast, Ep. 200. Public domain. NASA does not endorse VibeRick Dub.</div>
    </Frame>
  );
};

// ---------- Architecture ----------
export const archFrames = f(N.G + 1.2);
const Node: React.FC<{ at: number; x: number; y: number; w?: number; title: string; sub: string; tone?: "ai" | "plain" }> = ({ at, x, y, w = 360, title, sub, tone = "plain" }) => {
  const a = useIn(at, 0.55);
  return (
    <div style={{ position: "absolute", left: x, top: y + (1 - a) * 24, width: w, height: 132, borderRadius: 22, padding: "22px 26px", opacity: a,
      background: tone === "ai" ? "rgba(255,106,43,.12)" : CARD, border: `1.5px solid ${tone === "ai" ? "rgba(255,106,43,.6)" : LINE}` }}>
      <div style={{ fontSize: w < 340 ? 27 : 31, fontWeight: 700, whiteSpace: "nowrap" }}>{title}</div>
      <div style={{ fontSize: 21, color: tone === "ai" ? "#ffc7ad" : MUT, marginTop: 6 }}>{sub}</div>
    </div>
  );
};
const Wire: React.FC<{ at: number; x1: number; y1: number; x2: number; y2: number; flow?: boolean; color?: string }> = ({ at, x1, y1, x2, y2, flow, color = "rgba(255,255,255,.35)" }) => {
  const frame = useCurrentFrame();
  const a = interpolate(frame, [f(at), f(at + 0.5)], [0, 1], cl);
  const len = Math.hypot(x2 - x1, y2 - y1);
  const dots = flow && a >= 1 ? [0, 1, 2].map(k => ((frame - f(at)) / 34 + k / 3) % 1) : [];
  return (
    <svg width={1920} height={1080} style={{ position: "absolute", left: 0, top: 0 }}>
      <line x1={x1} y1={y1} x2={x1 + (x2 - x1) * a} y2={y1 + (y2 - y1) * a} stroke={color} strokeWidth={2.5} strokeDasharray={flow ? "2 10" : undefined} strokeLinecap="round" />
      {dots.map((p, i) => <circle key={i} cx={x1 + (x2 - x1) * p} cy={y1 + (y2 - y1) * p} r={6} fill={ACC} opacity={len > 0 ? 1 : 0} />)}
    </svg>
  );
};
export const Arch: React.FC = () => (
  <Frame kicker="BUILT ON GOOGLE CLOUD" glow="70% 45%">
    <Audio src={staticFile("film8/nG.wav")} />
    <div style={{ position: "absolute", left: 120, top: 138, right: 120 }}><H size={76}>One job per video. <span style={{ color: MUT }}>Nothing running when idle.</span></H></div>
    <Wire at={3.4} x1={480} y1={386} x2={600} y2={386} />
    <Wire at={4.6} x1={960} y1={386} x2={1080} y2={386} />
    <Wire at={6.8} x1={1260} y1={452} x2={1260} y2={560} />
    <Wire at={8.4} x1={1090} y1={452} x2={950} y2={566} flow color="rgba(255,106,43,.6)" />
    <Wire at={9.0} x1={600} y1={626} x2={480} y2={626} flow color="rgba(255,106,43,.6)" />
    <Wire at={9.0} x1={300} y1={560} x2={300} y2={452} flow color="rgba(255,106,43,.6)" />
    <Wire at={11.6} x1={1440} y1={386} x2={1500} y2={386} />
    <Wire at={11.9} x1={1470} y1={386} x2={1470} y2={686} />
    <Wire at={12.1} x1={1470} y1={536} x2={1500} y2={536} />
    <Wire at={12.5} x1={1470} y1={686} x2={1500} y2={686} />
    <Node at={1.8} x={120} y={320} title="Firebase Hosting" sub="the studio in your browser" />
    <Node at={3.6} x={600} y={320} title="Cloud Run service" sub="API · quotas · line edits" />
    <Node at={4.8} x={1080} y={320} title="Cloud Run Job" sub="one worker per video · 4 vCPU" />
    <Node at={8.6} x={600} y={560} title="Firestore" sub="every agent decision, live" />
    <Node at={9.6} x={120} y={560} title="You watch it work" sub="real-time listeners" />
    <Node at={11.4} x={1500} y={320} w={320} title="Chirp 3" sub="words · speakers" tone="ai" />
    <Node at={11.9} x={1500} y={470} w={320} title="Gemini 3.8 Flash" sub="listen · translate · check" tone="ai" />
    <Node at={12.4} x={1500} y={620} w={320} title="Gemini TTS" sub="your own voice" tone="ai" />
    <Node at={7.0} x={1080} y={560} title="Cloud Storage" sub="MP4 · audio track · subtitles" />
    <div style={{ position: "absolute", left: 120, right: 120, top: 820, display: "flex", gap: 70, alignItems: "flex-end" }}>
      <Rise at={14.2}><div style={{ fontSize: 124, fontWeight: 700, letterSpacing: "-0.04em", color: ACC, lineHeight: 1 }}>&lt; 10¢</div>
        <div style={{ fontSize: 26, color: "#cfcbc4", marginTop: 8 }}>per dubbed minute, model and compute</div></Rise>
      <Rise at={14.8}><div style={{ fontSize: 124, fontWeight: 700, letterSpacing: "-0.04em", lineHeight: 1 }}>$20–200</div>
        <div style={{ fontSize: 26, color: MUT, marginTop: 8 }}>a human studio, per minute</div></Rise>
    </div>
  </Frame>
);

// ---------- Close ----------
export const closeFrames = f(N.C + 1.8);
export const Close: React.FC = () => (
  <AbsoluteFill style={{ background: BG, fontFamily: FONT, color: "#fff", alignItems: "center", justifyContent: "center" }}>
    <AbsoluteFill style={{ background: "radial-gradient(900px 520px at 50% 50%, rgba(255,106,43,.11), rgba(11,11,12,0) 70%)" }} />
    <Audio src={staticFile("film8/nC.wav")} />
    <div style={{ textAlign: "center", fontSize: 104, fontWeight: 700, letterSpacing: "-0.03em", lineHeight: 1.08 }}>
      <Rise at={0.1}>You make the video.</Rise>
      <Rise at={1.3}><span style={{ color: ACC }}>VibeRick Dub</span> takes it to the world.</Rise>
    </div>
    <Rise at={2.4} style={{ position: "absolute", bottom: 120, fontFamily: MONO, fontSize: 26, letterSpacing: "0.06em", color: MUT }}>viberick-dub.web.app</Rise>
  </AbsoluteFill>
);

export const SCENES8 = [
  { id: "Intro", C: IntroFilm, frames: introFilmFrames }, { id: "Problem", C: Problem, frames: problemFrames }, { id: "Agent", C: Agent, frames: agentFrames },
  { id: "Timing", C: Timing, frames: timingFrames }, { id: "Voices", C: Voices, frames: voicesFrames }, { id: "Music", C: Music, frames: musicFrames }, { id: "Arch", C: Arch, frames: archFrames }, { id: "Close", C: Close, frames: closeFrames },
];
export const film8Frames = SCENES8.reduce((n, s) => n + s.frames, 0);
export const Film8: React.FC = () => {
  let at = 0;
  return <AbsoluteFill style={{ background: BG }}>{SCENES8.map(s => { const el = <Sequence key={s.id} from={at} durationInFrames={s.frames}><s.C /></Sequence>; at += s.frames; return el; })}</AbsoluteFill>;
};
