# Video-editing skills (project skills)

Claude Code auto-loads every `*/SKILL.md` here when a session opens in this repo.
These four cover an AI video pipeline:

| Skill | Role | API key needed |
|-------|------|----------------|
| `remotion` | Assemble + render video in code (React → MP4) | no (free) |
| `elevenlabs` | AI voiceover / narration (Thai TTS) + SFX + caption timestamps | yes |
| `pixabay` | Free royalty-free stock b-roll (video/photo) | yes (free) |
| `higgsfield` | AI video generation (image→video / text→video) | yes |

Pipeline: ElevenLabs (audio) + Pixabay (footage) + Higgsfield (AI clips) → **Remotion**
assembles → render → hand to FFmpeg for Thai captions / QA.

To use them in **every** Claude chat (not just this repo), upload each skill folder as a
`.zip` at claude.ai → Customize → Skills → Create skill → Upload a skill.

When actually calling the APIs, set the keys as environment variables and allow the hosts
`api.elevenlabs.io`, `pixabay.com`, `api.higgsfield.ai` in the session's network settings.
