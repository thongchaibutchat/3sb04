---
name: "remotion"
description: "Build videos in code with Remotion (React to MP4): animated titles, templated clips, and the layer that assembles an ElevenLabs voiceover, Pixabay b-roll and Higgsfield clips into one render."
---

# Remotion — programmatic video in React

Remotion renders React components to MP4. Every frame is a React render at a known
frame number, so animation is deterministic and the same project re-renders
pixel-identical. It is the best fit when a video is **code-driven**: templated clips
you reproduce with different data, precise animated text/motion graphics, or a pipeline
that assembles generated audio + stock footage + AI clips into one timeline.

This skill is the **assembly hub** of the AI video pipeline:

```
ElevenLabs  ->  narration .mp3 + word timings   ┐
Pixabay     ->  free b-roll (video/images)      ├─>  Remotion composition  ->  render  ->  out.mp4
Higgsfield  ->  AI-generated clips (img/txt2vid) ┘        (+ FFmpeg for burned-in captions / final QA)
```

For burning Thai captions, loudness/QA, and FFmpeg glue, hand the rendered file to the
`clip-editing-toolkit` / `first-family-trip` skills — Remotion produces the motion;
those finish the clip.

## 1. Setup

Requires Node 18+. Scaffold a new project:

```bash
npm init video            # interactive; pick the "Hello World" or "Blank" TypeScript template
# or
npx create-video@latest   # same thing, non-interactive flags available
```

Project shape:

```
my-video/
├── package.json
├── remotion.config.ts      # render defaults (codec, image format, etc.)
├── public/                 # media referenced with staticFile("name.mp4")
└── src/
    ├── index.ts            # entry: registerRoot(RemotionRoot)
    ├── Root.tsx            # declares every <Composition>
    └── MyComp.tsx          # a composition component
```

Start the visual editor (preview + scrub timeline) with `npx remotion studio`.

### Rendering needs headless Chrome

Remotion renders by driving Chrome Headless Shell, which it normally downloads on first
render. **In a restricted-network sandbox the download is blocked** — point Remotion at
the Chromium that is already installed instead:

```bash
npx remotion render src/index.ts MyComp out/video.mp4 \
  --browser-executable=/opt/pw-browsers/chromium
```

or set it once in `remotion.config.ts`:

```ts
import { Config } from "@remotion/cli/config";
Config.setBrowserExecutable("/opt/pw-browsers/chromium");
```

Network hosts to allow for `npm install` / first render: `registry.npmjs.org` (package
registry, usually already allowed). If you let Remotion fetch its own Chrome, also allow
its download host; using the preinstalled Chromium above avoids that.

## 2. The three concepts you always use

**Composition** — one renderable video. Declared in `Root.tsx`:

```tsx
// src/Root.tsx
import { Composition } from "remotion";
import { MyComp } from "./MyComp";

export const RemotionRoot: React.FC = () => (
  <Composition
    id="MyComp"                 // the id you pass on the CLI
    component={MyComp}
    durationInFrames={300}      // 10s at 30fps
    fps={30}
    width={1080}                // 9:16 vertical short
    height={1920}
    defaultProps={{ title: "สวัสดี" }}
  />
);
```

```ts
// src/index.ts
import { registerRoot } from "remotion";
import { RemotionRoot } from "./Root";
registerRoot(RemotionRoot);
```

**useCurrentFrame + interpolate / spring** — drive animation from the frame number:

```tsx
// src/MyComp.tsx
import { AbsoluteFill, useCurrentFrame, useVideoConfig, interpolate, spring } from "remotion";

export const MyComp: React.FC<{ title: string }> = ({ title }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const opacity = interpolate(frame, [0, 15], [0, 1], { extrapolateRight: "clamp" });
  const y = spring({ frame, fps, config: { damping: 200 } }); // 0 -> 1 ease
  const translateY = interpolate(y, [0, 1], [60, 0]);

  return (
    <AbsoluteFill style={{ backgroundColor: "#0B1F3A", justifyContent: "center", alignItems: "center" }}>
      <h1 style={{ color: "#FFC93C", fontSize: 128, opacity, transform: `translateY(${translateY}px)`, fontFamily: "Loma, sans-serif" }}>
        {title}
      </h1>
    </AbsoluteFill>
  );
};
```

**Sequence** — place elements on the timeline. `from` = start frame, `durationInFrames`
= how long it shows. Children see a frame relative to the Sequence start:

```tsx
<Sequence from={0} durationInFrames={60}><Hook /></Sequence>
<Sequence from={60} durationInFrames={120}><BRoll /></Sequence>
<Sequence from={180}><EndCard /></Sequence>
```

## 3. Media (how the other three tools plug in)

Put generated files in `public/` and reference with `staticFile()`:

```tsx
import { Audio, OffthreadVideo, Img, staticFile, Sequence } from "remotion";

// ElevenLabs narration — the clip's spine; time everything to it
<Audio src={staticFile("voiceover.mp3")} />

// Pixabay b-roll (download first — do not hotlink). Use OffthreadVideo for reliable frames.
<OffthreadVideo src={staticFile("pixabay/ocean.mp4")} />

// Higgsfield AI clip
<Sequence from={90} durationInFrames={120}>
  <OffthreadVideo src={staticFile("higgsfield/shot01.mp4")} />
</Sequence>

// Pixabay still
<Img src={staticFile("pixabay/mountain.jpg")} />
```

Trim/offset a video with `startFrom` / `endAt` (or `trimBefore`/`trimAfter` in newer
versions). Audio volume takes a number or a function of frame for fades.

## 4. Dynamic data & duration from the voiceover

Pass data in without editing code using `--props`, and compute the composition length
from the narration with `calculateMetadata` so the video is exactly as long as the audio:

```tsx
import { getAudioDurationInSeconds } from "@remotion/media-utils";

export const RemotionRoot = () => (
  <Composition
    id="Clip" component={Clip} fps={30} width={1080} height={1920}
    defaultProps={{ audio: "voiceover.mp3", lines: [] as string[] }}
    calculateMetadata={async ({ props }) => {
      const seconds = await getAudioDurationInSeconds(staticFile(props.audio));
      return { durationInFrames: Math.ceil(seconds * 30) };
    }}
  />
);
```

```bash
# JSON string (small) or a file (large payloads)
npx remotion render src/index.ts Clip out/clip.mp4 --props='{"audio":"vo.mp3","lines":["ตอนที่ 1"]}'
npx remotion render src/index.ts Clip out/clip.mp4 --props=./data/ep01.json
```

For captions synced to speech, feed ElevenLabs word/character timestamps (see the
`elevenlabs` skill) into a `<Sequence>` per word, or use `@remotion/captions` +
`@remotion/install-whisper-cpp` to generate an SRT and render it with `<captions>`.

## 5. Render

```bash
# render <entry> <composition-id> <output>
npx remotion render src/index.ts Clip out/clip.mp4 \
  --browser-executable=/opt/pw-browsers/chromium \
  --codec=h264 --concurrency=1       # concurrency=1 on a 1-core sandbox; raise on bigger machines

npx remotion still src/index.ts Clip out/thumb.png --frame=30   # one frame (thumbnail / QA)
npx remotion compositions src/index.ts                          # list ids
```

Defaults for vertical social: `width=1080 height=1920 fps=30`, `--codec=h264`, yuv420p
(Remotion's default pixel format is broadly compatible). Long renders on a 1-core box are
slow — render, then inspect with `npx remotion still` or ffprobe before calling it done.

## 6. Cost & honesty

Remotion is open source and free to self-host render (the command above costs nothing but
compute). A commercial **company** license may be required by Remotion's license for teams
above a size threshold — check remotion.pro/license. Remotion Lambda (cloud render) is
optional and bills on AWS. Never report a render as "final" until the output file has been
inspected (duration, resolution, audio present, text legible) — see the QA gates in
`first-family-trip` / `clip-editing-toolkit`.

## Official docs (verify specifics — the API moves)
- Fundamentals: https://www.remotion.dev/docs/the-fundamentals
- Render CLI: https://www.remotion.dev/docs/cli/render
- `<Composition>`: https://www.remotion.dev/docs/composition
- `calculateMetadata`: https://www.remotion.dev/docs/data-fetching
- Captions: https://www.remotion.dev/docs/captions
- License: https://www.remotion.dev/docs/license
