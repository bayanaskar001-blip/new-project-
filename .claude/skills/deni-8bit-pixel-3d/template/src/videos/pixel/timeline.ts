// DENI 8-bit: the ONE timeline of the film. Rendering, sound and captions all read it.
// Demo story (6 s): how a shadoof well (lever well) lifts water with half the effort. Replace SHOTS, W and CAMS
// with your own; time everything from voice/words.json (W = seconds of the key words).
export const FPS = 30;
export const TOTAL = 180;
export type V3 = [number, number, number];

export const clamp01 = (x: number) => Math.max(0, Math.min(1, x));
export const smooth = (x: number) => { const u = clamp01(x); return u * u * u * (u * (u * 6 - 15) + 10); }; // smootherstep
export const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
export const lerp3 = (a: V3, b: V3, t: number): V3 => [lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)];

/** seeded random: same seed, same numbers, in every render (never Math.random in a frame) */
export const rng = (seed: number) => () => { seed |= 0; seed = (seed + 0x6d2b79f5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };

// key word times (s) from words.json
export const W = { walk: 0.2, pull: 2.0, counter: 3.6 };

export type ShotDef = { id: number; a: number; b: number; cutaway?: boolean };
export const SHOTS: ShotDef[] = [
  { id: 1, a: 0, b: 60 },                  // wide: steppe, the well, the herder walks in
  { id: 2, a: 60, b: 120, cutaway: true }, // cutaway: the ground opens, the bucket goes down into the water
  { id: 3, a: 120, b: TOTAL },             // close: the counterweight does the work, counter ticks up
];
export const shotAt = (f: number) => SHOTS.find((s) => f >= s.a && f < s.b) ?? SHOTS[SHOTS.length - 1];

/** camera per shot: a glide between two keys plus a slow creep, so no frame is ever static */
type Cam = { pos: V3; look: V3; fov: number };
const CAMS: Record<number, [Cam, Cam]> = {
  1: [{ pos: [14, 9, 16], look: [0, 1.5, 0], fov: 38 }, { pos: [9, 6, 13], look: [0, 1.8, 0], fov: 36 }],
  2: [{ pos: [1.5, -0.5, 14], look: [0, -1.2, 0], fov: 40 }, { pos: [1, -1.2, 11], look: [0, -1.8, 0], fov: 38 }],
  3: [{ pos: [-2.5, 4.2, 11], look: [-5.5, 2.4, 0], fov: 36 }, { pos: [-3, 4, 9.5], look: [-5.5, 2.6, 0], fov: 34 }],
};
export const camAt = (f: number): Cam => {
  const s = shotAt(f), [k0, k1] = CAMS[s.id];
  const u = smooth((f - s.a) / Math.max(1, s.b - s.a));
  return { pos: lerp3(k0.pos, k1.pos, u), look: lerp3(k0.look, k1.look, u), fov: lerp(k0.fov, k1.fov, u) };
};

/** the mechanism, as a pure function of the frame: lever angle (rad) and litres lifted */
export const leverAt = (f: number) => {
  const t = f / FPS;
  if (t < W.pull) return 0.45;                              // at rest: bucket up, weight down
  const cyc = ((t - W.pull) / 1.6) % 1;                     // one dip every 1.6 s
  return 0.45 - 0.9 * Math.sin(Math.PI * cyc);              // bucket goes down into the water and comes back
};
export const litresAt = (f: number) => Math.max(0, Math.floor(((f / FPS) - W.pull) / 1.6)) * 12;
