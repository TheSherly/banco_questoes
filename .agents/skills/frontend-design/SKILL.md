---
name: frontend-design
description: Create distinctive, production-grade frontend interfaces with high design quality. Use this skill when the user asks to build web components, pages, or applications. Generates creative, polished code that avoids generic AI aesthetics.
---

This skill guides creation of distinctive, production-grade frontend interfaces that avoid generic "AI slop" aesthetics. Implement real working code with exceptional attention to aesthetic details and creative choices.

The user provides frontend requirements: a component, page, application, or interface to build. They may include context about the purpose, audience, or technical constraints.

## Design Thinking

Before coding, understand the context and commit to a BOLD aesthetic direction:
- **Purpose**: What problem does this interface solve? Who uses it?
- **Tone**: Pick an intentional, refined aesthetic direction — here, an **Editorial Academic Study Atelier** (inspired by Swiss editorial typography, high-focus reading rooms, and tactile archival exam sheets) tailored for prolonged, low-fatigue exam preparation with crisp dark and warm-ivory light modes.
- **Constraints**: Technical requirements (React 18+, TypeScript, Tailwind CSS, shadcn/ui patterns, Motion / Framer Motion, Recharts, Lucide React, keyboard-first navigation).
- **Differentiation**: Tactile exam-sheet clarity (`~780px` reading column), razor-sharp typographic hierarchy pairing an editorial serif/display with a geometric technical sans and monospace badges, zero visual clutter, and choreographed keyboard-driven answer transitions.

**CRITICAL**: Choose a clear conceptual direction and execute it with precision. Bold maximalism and refined minimalism both work — the key is intentionality, not intensity.

## Frontend Aesthetics Guidelines

Focus on:
- **Typography**: Choose fonts that are beautiful, unique, and interesting. Avoid generic fonts like Arial, Roboto, and Inter; opt instead for distinctive choices that elevate the project (e.g., *Newsreader* or *Instrument Serif* / *Fraunces* for editorial headers & reading passages, *Plus Jakarta Sans* or *Bricolage Grotesque* / *Outfit* for crisp UI controls, and *JetBrains Mono* for exam codes, shortcut keys, and metrics). Pair a distinctive display/editorial font with a refined body font.
- **Color & Theme**: Commit to a cohesive aesthetic. Use CSS variables for consistency. Dominant surfaces with sharp, intentional accents outperform timid, evenly-distributed palettes. Support a warm archival paper Light Mode and a low-glare obsidian/slate Dark Mode with emerald-jade confirmation and coral-vermilion error states. NEVER use generic purple-on-white gradients.
- **Motion**: Use animations for functional micro-interactions and high-impact moments. Use Motion (`AnimatePresence`, layout transitions) in React: subtle `opacity` + `8px` vertical/horizontal slide when advancing questions, tactile spring feedback on option selection (`A`–`E`), animated reveal on answer confirmation, and smooth sidebar collapse/expand.
- **Spatial Composition**: Controlled reading measure (`max-w-[780px]`) for the question workspace, generous breathing room, crisp hairlines (`1px` subtle borders), asymmetric summary metrics in Desempenho, and split-view inline curation in Problemas.
- **Backgrounds & Visual Details**: Create atmosphere and depth rather than flat generic boxes — subtle paper/grain texture, crisp keycap badges (`A`–`E`, `Enter`, `→`), contextual status pills, and smooth image zoom lightbox.

NEVER use generic AI-generated aesthetics like overused font families (Inter, Roboto, Arial), cliched color schemes (purple gradients on white backgrounds), or cookie-cutter component layouts devoid of context-specific character.
