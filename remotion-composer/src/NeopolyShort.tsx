import React from "react";
import {
  AbsoluteFill,
  Audio,
  CalculateMetadataFunction,
  Img,
  interpolate,
  OffthreadVideo,
  Sequence,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

// Neopoly vertical short: persistent hook title, cropped 16:9 footage window,
// word-by-word Greek captions, progress bar, source line, end card.

type Word = { t: string; s: number; e: number };
export type NeopolyShortProps = {
  video: string; // path under public/
  dur: number; // seconds of footage
  hook: string; // "\n" = line break, *word* = accent
  src?: string;
  words: Word[];
  joins?: number[]; // seconds where segments join (punch-in reset)
  wide?: [number, number][]; // ranges shown fit-to-width (charts)
  endTitle: string;
};

const FPS = 30;
const END = 2.8; // end card seconds
const C = {
  bg: "#F0E8D6",
  ink: "#161616",
  orange: "#E8692C",
  blue: "#2F6BEA",
  hi: "#FFB547",
  muted: "#6B645A",
};

const fontFace = `
@font-face{font-family:NInter;src:url(${staticFile("neopoly/Inter-Black.otf")});font-weight:900}
@font-face{font-family:NInter;src:url(${staticFile("neopoly/Inter-ExtraBold.otf")});font-weight:800}
@font-face{font-family:NInter;src:url(${staticFile("neopoly/Inter-Bold.otf")});font-weight:700}
@font-face{font-family:NInter;src:url(${staticFile("neopoly/Inter-SemiBold.otf")});font-weight:600}
`;

export const calculateNeopolyShortMetadata: CalculateMetadataFunction<NeopolyShortProps> = ({ props }) => ({
  durationInFrames: Math.ceil((props.dur + END) * FPS),
});

const Accent: React.FC<{ text: string }> = ({ text }) => {
  const parts = text.split(/(\*[^*]+\*)/g).filter(Boolean);
  return (
    <>
      {parts.map((p, i) =>
        p.startsWith("*") ? (
          <span key={i} style={{ color: C.orange }}>{p.slice(1, -1)}</span>
        ) : (
          <span key={i}>{p}</span>
        )
      )}
    </>
  );
};

const HookTitle: React.FC<{ hook: string }> = ({ hook }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const lines = hook.split("\n");
  return (
    <div style={{ position: "absolute", top: 250, left: 50, right: 50, textAlign: "center" }}>
      {lines.map((l, i) => {
        const sp = spring({ frame: frame - i * 4, fps, config: { damping: 14, stiffness: 180 } });
        const scale = interpolate(sp, [0, 1], [0.88, 1]);
        const y = interpolate(sp, [0, 1], [18, 0]);
        return (
          <div
            key={i}
            style={{
              fontFamily: "NInter",
              fontWeight: 900,
              fontSize: lines.join("").length > 44 ? 66 : 76,
              lineHeight: 1.12,
              letterSpacing: -1.5,
              color: C.ink,
              transform: `translateY(${y}px) scale(${scale})`,
              opacity: 1,
            }}
          >
            <Accent text={l} />
          </div>
        );
      })}
    </div>
  );
};

const WIN_TOP = 470;
const WIN_H = 880;

const Footage: React.FC<{ p: NeopolyShortProps }> = ({ p }) => {
  const frame = useCurrentFrame();
  const t = frame / FPS;
  const joins = [0, ...(p.joins || []), p.dur];
  let segStart = 0;
  let segEnd = p.dur;
  for (let i = 0; i < joins.length - 1; i++) {
    if (t >= joins[i] && t < joins[i + 1]) {
      segStart = joins[i];
      segEnd = joins[i + 1];
    }
  }
  const segProg = Math.min(1, (t - segStart) / Math.max(1, segEnd - segStart));
  const isWide = (p.wide || []).some(([a, b]) => t >= a && t < b);
  // tight: fill window height with the 1920x924 source; slow push-in per segment
  const baseTight = WIN_H / 924;
  const zoom = 1 + 0.07 * segProg;
  const scale = isWide ? 1080 / 1720 : baseTight * zoom;
  const w = 1920 * scale;
  const h = 924 * scale;
  return (
    <div
      style={{
        position: "absolute",
        top: WIN_TOP,
        left: 0,
        width: 1080,
        height: WIN_H,
        overflow: "hidden",
        background: C.bg,
      }}
    >
      <OffthreadVideo
        src={staticFile(p.video)}
        style={{
          position: "absolute",
          width: w,
          height: h,
          left: (1080 - w) / 2,
          top: (WIN_H - h) / 2,
        }}
      />
    </div>
  );
};

type Chunk = { words: Word[]; s: number; e: number };
const chunkWords = (words: Word[]): Chunk[] => {
  const out: Chunk[] = [];
  let cur: Word[] = [];
  let len = 0;
  const flush = () => {
    if (cur.length) out.push({ words: cur, s: cur[0].s, e: cur[cur.length - 1].e });
    cur = [];
    len = 0;
  };
  for (const w of words) {
    if (cur.length && (len + w.t.length > 20 || cur.length >= 4)) flush();
    cur.push(w);
    len += w.t.length + 1;
    if (/[.;;!?:,»]$/.test(w.t) && len > 8) flush();
  }
  flush();
  // extend each chunk until next starts (no flicker), max +0.6s
  for (let i = 0; i < out.length; i++) {
    const next = out[i + 1];
    out[i].e = next ? Math.min(next.s, out[i].e + 0.6) : out[i].e + 0.4;
  }
  return out;
};

const Captions: React.FC<{ words: Word[] }> = ({ words }) => {
  const frame = useCurrentFrame();
  const t = frame / FPS;
  const chunks = React.useMemo(() => chunkWords(words), [words]);
  const c = chunks.find((k) => t >= k.s && t < k.e);
  if (!c) return null;
  const local = (t - c.s) * FPS;
  const pop = interpolate(local, [0, 4], [0.9, 1], { extrapolateRight: "clamp" });
  return (
    <div style={{ position: "absolute", top: 1440, left: 40, right: 40, display: "flex", justifyContent: "center" }}>
      <div
        style={{
          background: C.ink,
          padding: "14px 30px 18px",
          borderRadius: 14,
          transform: `scale(${pop})`,
          fontFamily: "NInter",
          fontWeight: 800,
          fontSize: 68,
          lineHeight: 1.15,
          color: "#FFFFFF",
          textAlign: "center",
          maxWidth: 980,
        }}
      >
        {c.words.map((w, i) => {
          const active = t >= w.s && t < (c.words[i + 1]?.s ?? c.e);
          return (
            <span key={i} style={{ color: active ? C.hi : "#FFFFFF" }}>
              {w.t}
              {i < c.words.length - 1 ? " " : ""}
            </span>
          );
        })}
      </div>
    </div>
  );
};

const EndCard: React.FC<{ title: string }> = ({ title }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const sp = spring({ frame, fps, config: { damping: 16, stiffness: 140 } });
  const y = interpolate(sp, [0, 1], [1920, 0]);
  const pulse = 1 + 0.06 * Math.sin((frame / fps) * Math.PI * 3);
  return (
    <AbsoluteFill style={{ background: C.bg, transform: `translateY(${y}px)`, alignItems: "center" }}>
      <Img src={staticFile("neopoly/neopoly_logo.png")} style={{ position: "absolute", top: 420, width: 560 }} />
      <div
        style={{
          position: "absolute",
          top: 700,
          left: 70,
          right: 70,
          textAlign: "center",
          fontFamily: "NInter",
          color: C.ink,
        }}
      >
        <div style={{ fontWeight: 700, fontSize: 50, color: C.muted }}>Ολόκληρο το βίντεο στο YouTube</div>
        <div style={{ fontWeight: 900, fontSize: 62, lineHeight: 1.15, marginTop: 30, letterSpacing: -1 }}>{title}</div>
        <div
          style={{
            margin: "60px auto 0",
            width: 150,
            height: 150,
            borderRadius: 75,
            background: C.orange,
            transform: `scale(${pulse})`,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
          }}
        >
          <div
            style={{
              width: 0,
              height: 0,
              marginLeft: 14,
              borderTop: "34px solid transparent",
              borderBottom: "34px solid transparent",
              borderLeft: "56px solid white",
            }}
          />
        </div>
        <div style={{ fontWeight: 800, fontSize: 48, marginTop: 50 }}>
          Neopoly · <span style={{ color: C.blue }}>link στο bio</span>
        </div>
      </div>
    </AbsoluteFill>
  );
};

export const NeopolyShort: React.FC<NeopolyShortProps> = (p) => {
  const frame = useCurrentFrame();
  const total = p.dur * FPS;
  const prog = Math.min(1, frame / total);
  return (
    <AbsoluteFill style={{ background: C.bg }}>
      <style>{fontFace}</style>
      <Img
        src={staticFile("neopoly/neopoly_logo.png")}
        style={{ position: "absolute", top: 120, left: (1080 - 300) / 2, width: 300 }}
      />
      <HookTitle hook={p.hook} />
      <Footage p={p} />
      <div style={{ position: "absolute", top: WIN_TOP + WIN_H, left: 0, width: 1080, height: 10, background: "#D9CDB4" }}>
        <div style={{ width: `${prog * 100}%`, height: "100%", background: C.orange }} />
      </div>
      {p.src ? (
        <div
          style={{
            position: "absolute",
            top: WIN_TOP + WIN_H + 22,
            width: 1080,
            textAlign: "center",
            fontFamily: "NInter",
            fontWeight: 600,
            fontSize: 28,
            color: C.muted,
          }}
        >
          {p.src}
        </div>
      ) : null}
      <Captions words={p.words} />
      <Sequence from={Math.round(total)}>
        <EndCard title={p.endTitle} />
        <Audio src={staticFile("neopoly/whoosh-short.mp3")} volume={0.5} />
      </Sequence>
    </AbsoluteFill>
  );
};
