// DENI 8-bit: palette quantisation + 4x4 ordered (Bayer) dither as one postprocessing Effect.
// The scene renders at the LOW internal resolution (e.g. 270x480), so gl_FragCoord is one art pixel: the dither
// pattern stays locked to the pixel grid. Colours are compared in sRGB (what the eye sees), then sent back to linear.
import { Effect } from "postprocessing";
import { Uniform, Vector3 } from "three";

/** One coherent limited palette per film. 16 colours: dark-to-light ramps for ground, sky, skin, accent. Our own. */
export const PALETTE_STEPPE = [
  "#14101e", "#2b2141", "#4a3b63", "#6e5a8a", // night / shadow ramp (violet, never pure black)
  "#2f4a7a", "#4f7fbf", "#8cb8e8", "#d8ecff", // sky / water ramp
  "#3d5a2a", "#6b8f3a", "#a9c25a",            // grass ramp
  "#7a4a2a", "#b8743a", "#e8b060",            // earth / wood / skin ramp
  "#d24a3a", "#fff4dc",                       // accent red, highlight
];
const MAX = 32;
const hex = (h: string) => { const n = parseInt(h.slice(1), 16); return new Vector3(((n >> 16) & 255) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255); };

const frag = /* glsl */ `
uniform vec3 pal[${MAX}];
uniform int palN;
uniform float dither;   // 0 = flat bands, ~0.08 = classic, 0.15 = heavy
vec3 enc(vec3 c) { c = clamp(c, 0.0, 1.0); return mix(c * 12.92, 1.055 * pow(c, vec3(1.0 / 2.4)) - 0.055, step(vec3(0.0031308), c)); }
vec3 dec(vec3 c) { return mix(c / 12.92, pow((c + 0.055) / 1.055, vec3(2.4)), step(vec3(0.04045), c)); }
float bayer(vec2 p) {
  int x = int(mod(p.x, 4.0)), y = int(mod(p.y, 4.0)), i = x + y * 4;
  int m[16] = int[16](0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5);
  return float(m[i]) / 16.0 - 0.5;
}
void mainImage(const in vec4 inputColor, const in vec2 uv, out vec4 outputColor) {
  vec3 c = enc(inputColor.rgb) + bayer(gl_FragCoord.xy) * dither;
  float best = 1e9; vec3 pick = pal[0];
  for (int i = 0; i < ${MAX}; i++) {
    if (i >= palN) break;
    vec3 d = (c - pal[i]) * vec3(0.30, 0.59, 0.11);   // luma-weighted distance keeps ramps in order
    float e = dot(d, d) + 0.25 * dot(c - pal[i], c - pal[i]);
    if (e < best) { best = e; pick = pal[i]; }
  }
  outputColor = vec4(dec(pick), 1.0);
}`;

export class PaletteEffect extends Effect {
  constructor(colors: string[] = PALETTE_STEPPE, dither = 0.08) {
    const arr = colors.slice(0, MAX).map(hex);
    while (arr.length < MAX) arr.push(new Vector3());
    super("PaletteEffect", frag, {
      uniforms: new Map<string, Uniform>([["pal", new Uniform(arr)], ["palN", new Uniform(Math.min(colors.length, MAX))], ["dither", new Uniform(dither)]]),
    });
  }
}
