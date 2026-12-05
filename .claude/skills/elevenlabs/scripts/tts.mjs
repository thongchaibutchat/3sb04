#!/usr/bin/env node
// Minimal ElevenLabs text-to-speech CLI.
// Usage: node tts.mjs "ข้อความที่จะอ่าน" [voiceId] [outPath] [modelId]
// Requires: npm i @elevenlabs/elevenlabs-js  and  ELEVENLABS_API_KEY in the environment.

import { writeFileSync } from "node:fs";
import { ElevenLabsClient } from "@elevenlabs/elevenlabs-js";

const [, , text, voiceId = "JBFqnCBsd6RMkjVDRZzb", outPath = "voiceover.mp3", modelId = "eleven_multilingual_v2"] = process.argv;

if (!text) {
  console.error('Usage: node tts.mjs "text" [voiceId] [outPath] [modelId]');
  process.exit(1);
}
if (!process.env.ELEVENLABS_API_KEY) {
  console.error("Set ELEVENLABS_API_KEY first.");
  process.exit(1);
}

const client = new ElevenLabsClient({ apiKey: process.env.ELEVENLABS_API_KEY });

const audio = await client.textToSpeech.convert(voiceId, {
  text,
  modelId,
  outputFormat: "mp3_44100_128",
});

const chunks = [];
for await (const chunk of audio) chunks.push(Buffer.from(chunk));
writeFileSync(outPath, Buffer.concat(chunks));
console.log(`Wrote ${outPath} (${chunks.length} chunks) with voice ${voiceId} / ${modelId}`);
