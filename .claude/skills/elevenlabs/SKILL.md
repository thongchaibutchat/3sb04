---
name: "elevenlabs"
description: "AI voiceover, narration and sound effects via ElevenLabs, including Thai text-to-speech and word-level timestamps for caption sync. The mp3 is the audio spine for a Remotion or FFmpeg edit."
---

# ElevenLabs — AI voice, dubbing & sound effects

Turns text into natural speech (Thai included), clones/selects voices, and generates sound
effects. In the video pipeline it produces the **narration track** that everything else is
timed to, plus optional **word-level timestamps** for perfectly synced captions.

## 1. Setup & key

Get a key from the ElevenLabs dashboard (Profile -> API Keys). Store it as an env var —
never hardcode it:

```bash
export ELEVENLABS_API_KEY="sk_..."
```

In a cloud session that needs to call the API, request the key through the secure
credential form (host `api.elevenlabs.io`, header `xi-api-key`) rather than asking the
user to paste it in chat. Network host to allow: `api.elevenlabs.io`.

Official Node/TS SDK:

```bash
npm install @elevenlabs/elevenlabs-js
```

## 2. Text to speech (the core call)

```ts
import { ElevenLabsClient } from "@elevenlabs/elevenlabs-js";
import { writeFileSync } from "fs";

const client = new ElevenLabsClient({ apiKey: process.env.ELEVENLABS_API_KEY });

const audio = await client.textToSpeech.convert("JBFqnCBsd6RMkjVDRZzb", {
  text: "สวัสดีครับ วันนี้เราจะพาไปเที่ยวญี่ปุ่นครั้งแรก",
  modelId: "eleven_multilingual_v2",      // supports Thai; stable for long-form
  outputFormat: "mp3_44100_128",
  voiceSettings: { stability: 0.5, similarityBoost: 0.75, style: 0.0, useSpeakerBoost: true },
});

// `audio` is a stream/bytes; collect to a file for Remotion's public/ folder
const chunks: Buffer[] = [];
for await (const c of audio) chunks.push(c as Buffer);
writeFileSync("public/voiceover.mp3", Buffer.concat(chunks));
```

Raw REST equivalent (any language / curl):

```bash
curl -X POST "https://api.elevenlabs.io/v1/text-to-speech/JBFqnCBsd6RMkjVDRZzb?output_format=mp3_44100_128" \
  -H "xi-api-key: $ELEVENLABS_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{"text":"สวัสดีครับ","model_id":"eleven_multilingual_v2"}' \
  --output public/voiceover.mp3
```

- Endpoint: `POST https://api.elevenlabs.io/v1/text-to-speech/{voice_id}`
- Auth header: `xi-api-key`
- `voice_id` is the first path/arg; browse/choose voices (next section).

## 3. Choosing a model

| model_id | Use it for | Notes |
|---|---|---|
| `eleven_multilingual_v2` | Thai & 28 other languages, long-form narration | Most stable; good default for clips |
| `eleven_v3` | Most expressive / emotional delivery, audio tags | Newest flagship; check language + availability |
| `eleven_flash_v2_5` | Real-time / low latency (~75ms), high volume | Cheaper, slightly less rich |
| `eleven_turbo_v2_5` | Balance of quality and latency | |

ElevenLabs is adding newer models (e.g. v4 variants) — **list current models before
hardcoding**: `GET https://api.elevenlabs.io/v1/models` or `client.models.list()`. Thai is
covered by the multilingual/v3 family; write Thai text directly (no romanization).

**output_format** options include `mp3_44100_128` (default, good for video),
`mp3_22050_32` (smaller/faster), and PCM/`pcm_44100` for lossless editing.

**voice_settings**: `stability` (0=variable/expressive, 1=flat/consistent),
`similarity_boost`, `style` (exaggeration), `use_speaker_boost`, and `speed` where
supported.

## 4. Voices

```ts
const { voices } = await client.voices.getAll();   // or GET /v1/voices
// pick voices[i].voiceId; the Voice Library has many multilingual voices usable for Thai
```

For a consistent series, lock one `voiceId` per on-screen role and reuse it.

## 5. Captions: word/character timestamps

For captions that land exactly on each word, use the timestamps endpoint — it returns the
audio plus character-level alignment you can convert to SRT or per-word Remotion
`<Sequence>`s:

```bash
# returns JSON with audio_base64 + alignment (characters, start/end seconds)
POST https://api.elevenlabs.io/v1/text-to-speech/{voice_id}/with-timestamps
```

SDK: `client.textToSpeech.convertWithTimestamps(voiceId, { text, modelId })`. Feed the
alignment to the `remotion` skill (per-word sequences) or build an `.srt` for
`clip-editing-toolkit` to burn with FFmpeg.

## 6. Sound effects

```ts
const sfx = await client.textToSoundEffects.convert({
  text: "whoosh transition, short",
  durationSeconds: 1.5,         // optional; omit to let the model decide
});
// REST: POST https://api.elevenlabs.io/v1/sound-generation  { "text": "...", "duration_seconds": 1.5 }
```

Use for risers, whooshes, impacts on reveals — layer in Remotion/FFmpeg.

## 7. Cost & honesty

ElevenLabs bills by **characters/credits** against a plan (there is a free tier with a
monthly character quota). TTS cost scales with text length; SFX and higher models cost
more. Check current pricing/quota at elevenlabs.io/pricing — do not promise a cost.
Generated voices are synthetic; keep real people's actual words to a verified transcript
(do not fabricate a real person's speech — see `first-family-trip` rules).

## Helper script
`scripts/tts.mjs` — one-shot CLI: reads text, writes an mp3. Run:
`node scripts/tts.mjs "ข้อความ" <voiceId> public/voiceover.mp3`

## Official docs (verify specifics — models/pricing change often)
- TTS convert: https://elevenlabs.io/docs/api-reference/text-to-speech/convert
- Models: https://elevenlabs.io/docs/models
- Voices: https://elevenlabs.io/docs/api-reference/voices
- Timestamps: https://elevenlabs.io/docs/api-reference/text-to-speech/convert-with-timestamps
- Sound effects: https://elevenlabs.io/docs/api-reference/sound-generation
- Node SDK: https://github.com/elevenlabs/elevenlabs-js
