// DENI 8-bit: sprites drawn from text maps (one character = one art pixel), plus a 3x5 pixel font.
// Everything is our own drawing. Textures use NearestFilter and no mipmaps, so a sprite pixel stays a hard square.
import * as THREE from "three";

/** Character -> colour. "." is transparent. Keep these inside the film's palette (palette.ts). */
export const INK: Record<string, string> = {
  k: "#14101e", v: "#4a3b63", s: "#e8b060", b: "#b8743a", w: "#fff4dc", r: "#d24a3a", g: "#6b8f3a", u: "#4f7fbf", y: "#e8b060",
};

/** A herder in a felt hat, two walk frames (12 x 18). Edit freely: every row must have the same length. */
export const HERDER: string[][] = [
  [
    "....kkkk....", "...kwwwwk...", "..kkkkkkkk..", "....kssssk..", "....ksksk...", "....kssk....",
    "...krrrrk...", "..krrrrrrk..", "..ksrrrrsk..", "..ksrrrrsk..", "...krrrrk...", "...kbbbbk...",
    "...kbbbbk...", "...kb..bk...", "...kb..bk...", "...kk..kk...", "..kkk..kkk..", "............",
  ],
  [
    "....kkkk....", "...kwwwwk...", "..kkkkkkkk..", "....kssssk..", "....ksksk...", "....kssk....",
    "...krrrrk...", "..krrrrrrk..", "..ksrrrrsk..", "..ksrrrrsk..", "...krrrrk...", "...kbbbbk...",
    "...kbbbbk...", "..kb....bk..", "..kb....bk..", ".kk......kk.", "kkk......kkk", "............",
  ],
];

export const spriteTexture = (map: string[], ink = INK) => {
  const h = map.length, w = map[0].length;
  const c = document.createElement("canvas"); c.width = w; c.height = h;
  const g = c.getContext("2d")!;
  map.forEach((row, y) => [...row].forEach((ch, x) => { if (ch !== "." && ink[ch]) { g.fillStyle = ink[ch]; g.fillRect(x, y, 1, 1); } }));
  const t = new THREE.CanvasTexture(c);
  t.magFilter = t.minFilter = THREE.NearestFilter; t.generateMipmaps = false; t.colorSpace = THREE.SRGBColorSpace;
  return t;
};

// 3x5 font: digits, latin caps, cyrillic/kazakh is drawn the same way (add glyphs as needed)
const F: Record<string, string> = {
  "0": "111101101101111", "1": "010110010010111", "2": "111001111100111", "3": "111001111001111", "4": "101101111001001",
  "5": "111100111001111", "6": "111100111101111", "7": "111001010010010", "8": "111101111101111", "9": "111101111001111",
  ":": "000010000010000", ".": "000000000000010", "-": "000000111000000", " ": "000000000000000", "%": "101001010100101",
  M: "101111111101101", S: "111100111001111", K: "101110100110101", X: "101101010101101",
};
/** Draw pixel text into a 2D context at integer art-pixel positions (scale = pixel size in art pixels). */
export const pixelText = (g: CanvasRenderingContext2D, text: string, x: number, y: number, color: string, scale = 1) => {
  g.fillStyle = color;
  [...text.toUpperCase()].forEach((ch, i) => {
    const m = F[ch] ?? F[" "];
    for (let k = 0; k < 15; k++) if (m[k] === "1") g.fillRect(x + (i * 4 + (k % 3)) * scale, y + Math.floor(k / 3) * scale, scale, scale);
  });
};
