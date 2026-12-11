# Design system and page structure

## Direction

Calm, white and spacious, in the same family as the team's earlier *Intent* site: large light serif headlines, plain sans-serif body, small monospaced figures, pill buttons and softly rounded cards. Three earlier dense dashboard layouts (reviewer desk, editorial brief, dark command centre) were explored and rejected in favour of this direction.

## Typography

| Role | Font |
|---|---|
| Headlines, big figures | Instrument Serif |
| Body, UI | Inter |
| Codes, small numbers | Geist Mono (tabular figures) |

## Colour

Saved as Framer colour styles named `Ledger Lens/…`, so the palette can be changed in one place.

| Style | Hex | Used for |
|---|---|---|
| bg | `#FFFFFF` | Page background |
| surf | `#F6F8EF` | Alternate sections, cards |
| line | `#E3E8D7` | Borders, dividers |
| ink | `#1A2117` | Text |
| mute / faint | `#5B6555` / `#9AA391` | Secondary text |
| acc (chartreuse) | `#C2C73B` | Primary buttons, highlighted bars |
| accSoft (pale sage) | `#D4E1AD` | Soft fills, bars |
| green | `#99C368` | Released money, progress |
| teal / mint | `#6DC1AB` / `#94DDC8` | Spent line, low risk, tints |
| olive | `#9CA13B` (text `#7A7E22`) | Medium risk, italic headline |
| marble | `#0D4B37` + green marble texture | A few highlights: logo mark, nav button, flagged KPI card, closing band |
| hi (terracotta) | `#B4513A` | High risk only |

Text on light palette colours is dark ink, never white, for contrast.

## Page structure (single page, `/`)

1. Fixed, translucent navigation (How it works · Dashboard · Review · Trust · Open the demo).
2. **Scroll story**: full-screen hero video pinned; three frosted cards appear one per scroll (intro, what it checks, every flag explained).
3. **Content panel** with rounded top that slides over the video:
   headline figures → How it works (5 steps) → Dashboard → Explainable review (interactive card) → Try it (demo) → Review workflow → Built for trust → closing marble band → footer.
4. Flowing vector ribbons fixed to both sides, moving in opposite directions with scroll.

## Motion

- Hero cards: fade up on entering view, fade out upward when leaving (replays).
- Section contents: fade-up reveal; step, trust and workflow cards staggered.
- Scroll-linked drift of 30–65 px on headings, figures, review card and closing text.
- Hover: cards lift with a soft shadow, rows highlight, buttons rise 2 px.

Lesson learned: Framer's built-in parallax `speed` is a percentage applied to the whole page scroll, so small values pushed lower content ~9,000 px off-screen. Scroll-linked transforms with bounded offsets are used instead.

## Hero video

Generated in Google Flow (prompt in [VIDEO_PROMPTS.md](VIDEO_PROMPTS.md)) at 640×360, then upscaled with ffmpeg:

```
4K:   hqdn3d=1.5:1.5:3:3, scale=1920:1080 (lanczos), unsharp=5:5:0.6, scale=3840:2160 (lanczos), unsharp=7:7:0.5
      libx264 -preset slow -crf 21 -movflags +faststart   →  3840×2160, 10 s, 9.4 MB
1080p: hqdn3d, scale=1920:1080 (lanczos), unsharp=5:5:0.8, -crf 17  →  4.9 MB
```

Comparison frames: `screenshots/video-640p-original.png`, `video-1080p-upscale.png`, `video-4k-upscale.png`.
