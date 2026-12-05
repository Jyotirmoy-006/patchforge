# Tool and intervention disclosure

| Tool or model | Role |
|---|---|
| Gemini API | Live task generation and repair. Recorded successful versions include Gemini 3.1 Flash-Lite and Gemini 3.5 Flash-Lite. The [usage ledger](models-used.json) lists model calls and fallbacks. |
| Harbor 0.25.x, Docker, and pytest | Isolated feature and regression testing, baseline and reference scoring, and mutation validation. |
| Terminus-2 with Gemini 3.1 Flash-Lite | One blind regex evaluation. The agent preserved the existing tests and missed the required feature. |
| Google Antigravity | Assisted with local editing, troubleshooting, and validation runs. |
| OpenAI Codex | Assisted with technical review, documentation, and creation of submission materials. |
| Microsoft Zira (US English), Python presentation tooling, and FFmpeg | Synthesized walkthrough narration (Microsoft Zira), presentation editing, and walkthrough assembly. |

The first automated strict-JSON repair regressed Click's lightweight-import test. The reference change was manually revised to keep JSON imports lazy, reject non-standard numeric constants, and add four feature cases. The revised package was rebuilt and verified. See the [run history](../reports/T07.md) and [saved judge summary](judge-summary.json).
