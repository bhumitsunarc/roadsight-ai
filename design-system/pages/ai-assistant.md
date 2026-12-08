# AI Assistant Page Overrides

> **PROJECT:** RoadSight AI
> **Route:** `/ai-assistant`
> **Page Type:** Conversational Engineering & RAG Workspace

> Rules in this file **override** `design-system/MASTER.md`. All unspecified tokens inherit from `MASTER.md`.

---

## Page-Specific Rules

### Layout Overrides
- **Reading Measure:** Center the primary chat transcript within `max-w-4xl` (`~800px` readable message measure) alongside a compact agent/RAG status sidebar or header bar.
- **Layout:** Clean configuration status banner (`GET /api/v1/ai/status`) + agent role selector (`auto`, `road_inspection`, `measurement_estimation`, `report_knowledge`) + `Use RAG` toggle + scrollable transcript + sticky prompt composer.

### Motion & Truthfulness Overrides
- **Reduced Motion Compliance:** Override generic pulsing animations—use a crisp, static or `useReducedMotion`-aware `"Generating response..."` indicator (`Loader2` icon only when reduced motion is false) rather than continuous pulsing blobs.
- **Unconfigured AI Handling:** When `gemini.configured === false` (or `POST /api/v1/chat` returns `503 AI_NOT_CONFIGURED`), display a clear inline setup banner referencing `GEMINI_API_KEY` in `backend/.env` without fabricating AI answers or fake RAG citations.
- **AI Content Labeling:** Explicitly label assistant turns with `agent_used`, `model`, and `rag_status` (`disabled` | `unconfigured` | `ready`).
