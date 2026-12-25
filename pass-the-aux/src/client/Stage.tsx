import { useEffect, useRef, useState, useSyncExternalStore, type CSSProperties, type ReactNode, type RefObject } from 'react';
import { RULES } from '../shared/rules';
import type { FeedEntry, Track } from '../shared/types';
import { css, distinct, palette, songHue } from './color';
import { isPlaying, levels, onPlayer, playSong, toggleSong } from './player';

export const HOME_HUE = 280;
let shown = HOME_HUE; // the hue on screen, so the next song can be told apart from it
export const shownHue = () => shown;

interface Props {
  /** the song that's on. It sets the color, and plays unless `silent`. */
  track?: Track | null;
  silent?: boolean;
  /** clips to hear before a new song starts, like the original behind a sample */
  lead?: () => Promise<Track | null>[];
  /** one swell of light when points land. A new id sets it off. */
  burst?: { id: number; power: number } | null;
  /** how far down the light reaches */
  size: 'play' | 'page' | 'small';
  /** what sits along the curve, oldest first, with the current song last */
  chain?: Track[];
  /** seconds left in the turn */
  left?: number | null;
  curve?: ReactNode;
  children: ReactNode;
}

export function Stage({ track, silent, lead, burst, size, chain, left, curve, children }: Props) {
  const orb = useRef<HTMLDivElement>(null);
  const halo = useRef<HTMLDivElement>(null);
  const band = useRef<HTMLDivElement>(null);
  const bloom = useRef<HTMLElement>(null);
  const flare = useRef<HTMLElement>(null);
  const ring = useRef<HTMLSpanElement>(null);
  const [hue, setHue] = useState(track ? shown : HOME_HUE);
  const hot = left != null && left <= 10;

  useEffect(() => {
    let stale = false;
    if (!track) {
      shown = HOME_HUE;
      setHue(HOME_HUE);
      return;
    }
    songHue(track).then((h) => {
      if (stale) return;
      shown = distinct(h, shown);
      setHue(shown);
    });
    return () => {
      stale = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [track?.id]);

  useEffect(() => {
    playSong(silent ? null : (track ?? null), silent ? [] : lead?.());
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [track?.id, silent]);
  useEffect(() => () => void playSong(null), []);

  const landed = useRef({ at: -Infinity, power: 0 });
  useEffect(() => {
    if (burst) landed.current = { at: performance.now(), power: burst.power };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [burst?.id]);

  // The pulse. Size follows every hit. Brightness follows `glow`, which is capped so a fast song never turns into a strobe.
  useEffect(() => {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    let id = 0;
    let bass = 0;
    let glow = 0;
    const frame = () => {
      const now = levels();
      bass += (now.bass - bass) * 0.45;
      glow += (now.glow - glow) * 0.6;
      // Points landing: one swell that takes over from the beat while it lasts, so the two never add up to a strobe.
      const since = (performance.now() - landed.current.at) / 1000;
      if (since < 1) {
        glow = landed.current.power * Math.min(1, since / 0.08) * Math.exp(-Math.max(0, since - 0.08) / 0.26);
        bass = Math.max(bass, glow);
      }
      if (orb.current) orb.current.style.transform = `scale(${1 + bass * 0.034})`;
      if (halo.current) {
        halo.current.style.transform = `scale(${1 + bass * 0.22})`;
        halo.current.style.opacity = String(0.55 + glow * 0.45);
      }
      if (bloom.current) bloom.current.style.opacity = String(glow);
      if (flare.current) flare.current.style.opacity = String(glow);
      if (band.current) band.current.style.transform = `translateY(${bass * 2.6}%) scale(${1 + now.loud * 0.04})`;
      if (ring.current) ring.current.style.transform = `scale(${1 + bass * 0.32})`;
      id = requestAnimationFrame(frame);
    };
    id = requestAnimationFrame(frame);
    return () => cancelAnimationFrame(id);
  }, []);

  // Last ten seconds: the light picks up speed.
  useEffect(() => {
    orb.current?.getAnimations({ subtree: true }).forEach((a) => a instanceof CSSAnimation && a.updatePlaybackRate(hot ? 3.2 : 1));
  }, [hot]);

  const p = palette(hue);
  const vars = Object.fromEntries(Object.entries(p).map(([k, v]) => [`--${k}`, css(v)])) as CSSProperties;

  return (
    <section className={`stage ${size} ${hot ? 'hot' : ''}`} style={vars} data-testid="stage" data-hue={Math.round(hue)}>
      <div className="glow" aria-hidden="true">
        <div className="halo" ref={halo} />
        <div className="drop">
          <i className="bloom" ref={bloom} />
          <div className="orb" ref={orb}>
            <i className="blob" />
            <i className="wisp" />
            <div className="lift" ref={band}><i className="band" /></div>
            <i className="flare" ref={flare} />
          </div>
        </div>
        {left != null && <Arc left={left} />}
      </div>
      <div className="orbtext">{children}</div>
      {chain && <Chain chain={chain} ring={ring} />}
      {curve}
    </section>
  );
}

/** The turn clock, drawn along the edge of the light. */
function Arc({ left }: { left: number }) {
  const path = 'M-54.46 83.87A100 100 0 0 0 54.46 83.87'; // the part of the circle a phone can see
  return (
    <svg className="arc" viewBox="-100 -100 200 200">
      <path d={path} />
      <path d={path} className="time" pathLength={100} strokeDasharray={`${(left / RULES.turnSeconds) * 100} 200`} />
    </svg>
  );
}

const spot = (step: number, size: number): CSSProperties =>
  ({ '--a': `${-step * 9.6}deg`, width: size, height: size }) as CSSProperties;
const SIZES = [62, 44, 34, 26];

/** Songs riding the curve: where the chain has been on the left, open spots on the right. */
function Chain({ chain, ring }: { chain: Track[]; ring: RefObject<HTMLSpanElement> }) {
  const on = useSyncExternalStore(onPlayer, isPlaying);
  const now = chain.at(-1);
  return (
    <div className="curve">
      {[3, 2, 1].map((back) => (
        <Spot key={back} step={-back} track={chain.at(-1 - back)} />
      ))}
      {now?.preview ? (
        <button className="spot now" style={spot(0, SIZES[0])} onClick={toggleSong} aria-label={on ? 'Pause the song' : 'Play the song'} data-testid="sound">
          <span className="ring" ref={ring} />
          {now.artwork && <img src={now.artwork} alt="" />}
          <svg viewBox="0 0 24 24" aria-hidden="true">{on ? <path d="M8 6v12M16 6v12" /> : <path className="solid" d="M8 5l11 7-11 7z" />}</svg>
        </button>
      ) : (
        <Spot step={0} track={now} />
      )}
      {[1, 2, 3].map((n) => <Spot key={-n} step={n} />)}
    </div>
  );
}

function Spot({ step, track }: { step: number; track?: Track }) {
  return (
    <span className="spot" style={spot(step, SIZES[Math.abs(step)])} aria-hidden="true">
      {track?.artwork ? <img src={track.artwork} alt="" /> : track ? '♪' : null}
    </span>
  );
}

/** Drawn record sleeves for the pages with no song playing. */
const SLEEVES = [
  <><rect width="100" height="100" fill="#0f5b4c" /><path d="M22 100V46a28 28 0 0 1 56 0V100Z" fill="#f2c14e" /><path d="M32 100V48a18 18 0 0 1 36 0V100Z" fill="#0a3b33" /></>,
  <><rect width="100" height="100" fill="#ffc7dc" /><path d="M0 74L100 30V52L0 96Z" fill="#e0327c" /><path d="M0 46L100 2V16L0 60Z" fill="#7a1246" /></>,
  <><rect width="100" height="100" fill="#f4efe4" /><circle cx="36" cy="50" r="26" fill="#161616" /><circle cx="66" cy="50" r="26" fill="#e5484d" /></>,
  <><rect width="100" height="100" fill="#d9361f" /><circle cx="64" cy="40" r="28" fill="#ffb02e" /><path d="M0 100V66C20 50 34 58 48 72S80 92 100 70V100Z" fill="#5a0f1e" /></>,
  <><rect width="100" height="100" fill="#1746c9" /><path d="M14 58h18v42H14zM36 42h18v58H36zM58 26h18v74H58z" fill="#ff8fb1" /></>,
];
export function Sleeves() {
  return (
    <div className="curve" aria-hidden="true">
      {[-3, -2, -1, 0, 1, 2, 3].map((step) => (
        <span key={step} className="spot" style={spot(step, SIZES[Math.abs(step)])}>
          <svg viewBox="0 0 100 100">{SLEEVES[(step + 3) % 5]}</svg>
        </span>
      ))}
    </div>
  );
}

/** Songs played so far, for the curve. */
export const songs = (feed: FeedEntry[]): Track[] => feed.filter((f) => f.kind === 'play').map((f) => f.track!);

/** Big titles that still fit when a song has a long name. */
export function Title({ text, id, as: Tag = 'h1' }: { text: string; id?: string; as?: 'h1' | 'div' }) {
  const size = text.length <= 14 ? 'xl' : text.length <= 26 ? 'l' : text.length <= 48 ? 'm' : 's';
  return <Tag className={`title ${size}`} data-testid={id}>{text}</Tag>;
}

export const clock = (s: number): string => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
