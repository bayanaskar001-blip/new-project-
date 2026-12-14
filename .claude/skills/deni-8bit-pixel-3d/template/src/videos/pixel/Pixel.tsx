// DENI 8-bit: one three.js world rendered at a LOW internal resolution (output / SCALE), palette-quantised with
// an ordered dither, then upscaled with nearest-neighbour (CSS image-rendering: pixelated). A pixel HUD (counter,
// labels) is drawn on its own canvas at the same internal resolution, so its pixels match the world's grid.
import React, { useEffect, useLayoutEffect, useMemo, useRef } from "react";
import * as THREE from "three";
import { AbsoluteFill, continueRender, delayRender, useCurrentFrame, useVideoConfig } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import { useThree } from "@react-three/fiber";
import { EffectComposer } from "@react-three/postprocessing";
import { World } from "./world";
import { PaletteEffect, PALETTE_STEPPE } from "./palette";
import { pixelText } from "./sprites";
import { TOTAL, litresAt, shotAt, W, FPS } from "./timeline";

export const PIXEL_FRAMES = TOTAL;
export const SCALE = 4; // 1080x1920 -> 270x480 art pixels; 1440x2560 -> 360x640. Keep it an integer.

const Inner: React.FC = () => {
  const f = useCurrentFrame();
  const { camera, scene } = useThree();
  const advance = useThree((s) => s.advance);
  // headless fix (Mac, R3F 9): advance once more after the commit so the frame is drawn after the world is posed
  useEffect(() => {
    const h = delayRender(`pixel advance ${f}`);
    const raf = requestAnimationFrame(() => { advance(performance.now()); requestAnimationFrame(() => continueRender(h)); });
    return () => { cancelAnimationFrame(raf); continueRender(h); };
  }, [f, advance]);
  const world = useMemo(() => new World(), []);
  const pal = useMemo(() => new PaletteEffect(PALETTE_STEPPE, 0.08), []);
  useMemo(() => { scene.background = new THREE.Color("#8cb8e8"); scene.fog = new THREE.Fog("#8cb8e8", 18, 40); }, [scene]);
  world.update(f, camera as THREE.PerspectiveCamera);
  return (
    <>
      <primitive object={world.root} dispose={null} />
      <EffectComposer multisampling={0}>
        <primitive object={pal} dispose={null} />
      </EffectComposer>
    </>
  );
};

const Hud: React.FC<{ w: number; h: number }> = ({ w, h }) => {
  const f = useCurrentFrame();
  const ref = useRef<HTMLCanvasElement>(null);
  useLayoutEffect(() => {
    const g = ref.current!.getContext("2d")!;
    g.clearRect(0, 0, w, h);
    if (f / FPS >= W.counter || shotAt(f).id === 3) {
      const txt = `${String(litresAt(f)).padStart(3, "0")}`;
      g.fillStyle = "#14101e"; g.fillRect(8, 8, 4 * 3 * txt.length + 10, 22);
      pixelText(g, txt, 13, 12, "#fff4dc", 3);
    }
  }, [f, w, h]);
  return <canvas ref={ref} width={w} height={h} style={{ position: "absolute", inset: 0, width: "100%", height: "100%" }} />;
};

export const PixelShort: React.FC = () => {
  const { width, height } = useVideoConfig();
  const w = Math.round(width / SCALE), h = Math.round(height / SCALE);
  return (
    <AbsoluteFill style={{ background: "#14101e", imageRendering: "pixelated" }}>
      <div style={{ width: w, height: h, transform: `scale(${SCALE})`, transformOrigin: "top left", imageRendering: "pixelated" }}>
        <ThreeCanvas width={w} height={h} dpr={1} shadows={{ type: THREE.BasicShadowMap }} flat
          gl={{ antialias: false, stencil: false, preserveDrawingBuffer: true }} camera={{ fov: 38, near: 0.2, far: 200 }}>
          <Inner />
        </ThreeCanvas>
        <Hud w={w} h={h} />
      </div>
    </AbsoluteFill>
  );
};
