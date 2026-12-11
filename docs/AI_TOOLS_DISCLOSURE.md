# AI tools disclosure

Required by section 7 of the problem statement. The team should complete the last column with what each member checked or changed.

| AI tool / platform | Purpose / task | Where used in project | Team's contribution / verification |
|---|---|---|---|
| Claude Code (Anthropic, Claude Opus) | Read the problem statement; complexity analysis and solution options; built the Framer page through Framer's MCP tools; wrote the demo and review-card components; wrote the backend detection engine, API and tests, and tuned rules against the answer key; ffmpeg upscaling commands; local mirror; documentation | Whole website, `framer-components/`, `backend/`, `tools/`, `docs/` | *To fill:* reviewed rules and weights against the master prompt; tested navigation, demo and review workflow on localhost |
| Framer (with its AI agent tools) | Visual page building, colour styles, effects, publishing | Website design and hosting | *To fill* |
| Juice (design model) | One reference design for an early dashboard layout (later dropped) | Exploration only | *To fill* |
| Google Flow (Veo video model) | Generated the 10-second looping hero video from the prompt in `VIDEO_PROMPTS.md` | Hero video | *To fill:* chose the frosted-tower version over the live-action one |
| ffmpeg (not AI) | Denoise, Lanczos upscaling and sharpening to 1080p and 4K | `media/`, hero video | Compared frames before and after (`docs/screenshots/video-*.png`) |
| scikit-learn Isolation Forest | Unsupervised anomaly detection on direct-supply invoices (14 features, 200 trees, 5% contamination, seed 42); names the three features that make each record unusual | `backend/app/services/engine/anomaly.py` | *To fill:* checked that it only supports other evidence and never flags alone (`docs/DECISIONS.md` #13) |
| Local LLM via Ollama (optional) | Rewrites flag explanations from structured reasons only; off by default, falls back to the template | `backend/app/services/engine/explain.py` (`EXPLAIN_MODE=llm`) | *To fill* |

All data, vendors and officials shown are synthetic or fictional. No confidential or personal data was given to any AI tool.
