import React from "react";
import { Composition } from "remotion";
import { PixelShort, PIXEL_FRAMES } from "./videos/pixel/Pixel";

// DENI 8-bit: one composition per short. Copy src/videos/pixel to src/videos/<name>, rename, register it here.
export const Root: React.FC = () => (
  <>
    <Composition id="PixelShort" component={PixelShort} durationInFrames={PIXEL_FRAMES} fps={30} width={1080} height={1920} />
    <Composition id="PixelShort2K" component={PixelShort} durationInFrames={PIXEL_FRAMES} fps={30} width={1440} height={2560} />
  </>
);
