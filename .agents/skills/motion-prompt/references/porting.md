# Port a Motion Prompt element

Read the spec, the element code from `get <id>` and the shared code from `kit <pack>`. The element header gives its card dimensions, cycle and kit. The kit header shows how to draw one cell. Each element assigns `CELLS[index]` using its index **inside the pack**. For example, `#012` assigns `CELLS[11]` in `motion` and `#045` assigns `CELLS[20]` in `camera`.

## Timing

The cell takes `(ctx, width, height, u)`, where `u` is seconds in `[0, cycle)`. Use the cycle in the element header. Internal constants can represent a shorter phase, as in the camera wipe `#045` with a 9.4-second round trip.

- **Loop** with `u = t % cycle`, where `t` is seconds since the scene started.
- **Play once and hold** with `u = Math.min(t, uHold)`. Choose `uHold` within the resting phase after the entrance.
- **Play once with an exit** by advancing through the entrance, holding, then resuming at the start of the exit so it finishes within the scene.
- **Fit a fixed scene** by adjusting the hold. If the slot is shorter than the entrance and exit combined, scale time evenly and report the change.
- Check the first frame at the actual entry time and keep every sample within the element's cycle.

## Canvas 2D

Place one kit and its selected element blocks in each module or isolated scope. Kits declare common names such as `CELLS` and `C`. Keep the source attribution above each block and include the [MIT notice](../LICENSE) in copies or substantial portions of the source.

```js
// motion-prompt-motion.js (kit motion, then #012)
export const shapeMorph = CELLS[11];
export const SHAPE_MORPH = { width: 539, height: 208, cycle: 4.7 };

// motion-prompt-camera.js (kit camera, then #045)
export const wipe = CELLS[20];
export const WIPE = { width: 539, height: 208, cycle: 9.4 };
```

Clear the output at the start of each frame, then draw layers back to front. Scale and clip the context to position the card while passing its original dimensions to the cell.

```js
function drawElement(ctx, cell, u, x, y, scale, { width, height }) {
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(scale, scale);
  ctx.beginPath();
  ctx.rect(0, 0, width, height);
  ctx.clip();
  ctx.beginPath();
  cell(ctx, width, height, u);
  ctx.restore();
}
```

- Use final output dimensions for the canvas backing buffer. Frame or crop the card to suit the output aspect ratio and check the visible area.
- For overlays, check whether the element paints a background and remove or replace that fill where needed.
- Some cells use `document.createElement('canvas')` for effects. In a Node renderer, provide a compatible canvas factory where needed and check support for properties such as `ctx.filter`. Check the sharpness of offscreen buffers when scaling up.
- Resolve the fonts and any image assets the pack uses before drawing. Map kit palette `C` entries to project colors by role. Keep text legible, and recheck layout after replacing sample labels or switching fonts.

## Remotion

Derive time from the frame and frame rate. Inside a `<Sequence>`, `useCurrentFrame()` gives the local frame number. Draw after the canvas ref is set and derive every frame from that time.

```tsx
import { useCurrentFrame, useVideoConfig } from 'remotion';
import { useLayoutEffect, useRef } from 'react';
import { shapeMorph, SHAPE_MORPH } from './motion-prompt-motion';

export function ShapeMorph({ hold }: { hold?: number }) {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const ref = useRef<HTMLCanvasElement>(null);
  const { width, height, cycle } = SHAPE_MORPH;
  const time = frame / fps;
  const u = hold === undefined ? time % cycle : Math.min(time, hold);

  useLayoutEffect(() => {
    const ctx = ref.current?.getContext('2d');
    if (!ctx) return;
    ctx.clearRect(0, 0, width, height);
    ctx.save();
    shapeMorph(ctx, width, height, u);
    ctx.restore();
  }, [u, width, height]);

  return <canvas ref={ref} width={width} height={height} />;
}
```

For a larger display, scale the backing buffer and the context together. Use `delayRender()` and `continueRender()` if fonts or images need time to load.

## CSS, SVG, Lottie and After Effects

For each property, record the start and end times, values and easing from the spec and code. Scale distances by the card-to-output ratio and preserve angles, scale factors, phase durations and stagger order. Retain overshoot and settle points with explicit keyframes or samples. Match the kit's easing curve as closely as the target allows.

| Target | Mapping |
| --- | --- |
| CSS | Use `@keyframes` with offsets expressed as percentages of the duration. For a single entrance, keep its final pose with an appropriate fill mode. |
| SVG | Use stroke dashes for stroke drawing and `clipPath` or `mask` for reveals. Map cubic Bézier easing with `keySplines`. |
| Lottie | Convert seconds to frames with `time * fps` and match the keyframe interpolation. |
| After Effects | Match timing and easing in keyframes or run a compatible easing function from an expression driven by `time - inPoint`. Include attribution in the script or in the layer or composition comment. |

Use the closest available effect for blur, glow, grain or compositing and compare it against the demo. Record any visible differences or easing approximations.

## Verification

Render or play the result and inspect the start, middle, resting pose and exit. For loops, compare the end and start for a seamless transition. Check scene boundaries, label fit, fonts, frame size and frame rate.
