---
name: user-persona-research
description: Conduct in-depth qualitative User Persona research for any market the user names (niche + geography). Produces a Word document with an Executive Summary, 4–6 psychographic persona clusters (each with Profile, Real Voices, Language Bank table, Creative Directions), and a Source Directory of verified URLs. Trigger this skill whenever the user asks to analyze a target audience, build customer personas, map ICPs, do psychographic segmentation, find "portraits" of buyers, run JTBD or audience discovery for a market — including phrasings like "проведи анализ целевой аудитории", "сделай user personas", "найди портреты ЦА", "research personas for X market", "build ICP for Y niche", "psychographic segmentation". Trigger even when the user doesn't say the word "skill" — any combination of "niche + geo + audience research" is a strong signal. Do NOT trigger for purely quantitative market sizing, SWOT analyses, or competitor-only research that doesn't involve customer voice.
---

# User Persona Research

## What this skill does

It runs a full qualitative persona-research workflow end-to-end:

1. Clarifies the brief with 4 short multiple-choice questions.
2. Researches the market in parallel across multiple source families (competitor sites + reviews + Reddit/alternatives + Quora/blogs + local-language forums).
3. Extracts emotional themes, real verbatim language, pain points, and desire signals — never invented.
4. Synthesizes 4–6 persona clusters organized by **dominant emotional mode**, not by demography.
5. Generates a polished `.docx` deliverable with a fixed structure (Executive Summary → Personas → Source Directory).
6. Verifies every URL it cites.

The output language matches the language the user is writing in (Russian, Ukrainian, English, etc.). Do not translate the user's brief.

## Step 1 — Clarify the brief

Before any research, ask the user 3–4 short multiple-choice questions using the `AskUserQuestion` tool. The exact axes depend on the category, but the canonical set is:

1. **Price/quality segment** — mass-market vs. mid-premium vs. luxury vs. all.
2. **Product/service sub-category focus** — list 2–4 plausible sub-categories for the named niche.
3. **Buyer focus** — primary user, gifter/decision-maker, both.
4. **Goal of research** — ad campaign, brand/product launch, UX/conversion, general strategic understanding.

Do not skip this step. Skipping it produces "average temperature in the hospital" personas that are useless. See `references/clarifying-questions.md` for the question bank organized by category type.

## Step 2 — Research

Once parameters are confirmed, run research in parallel via four subagents. Detailed prompts for each subagent live in `references/workflow.md` — read that file before spawning. The four research streams are:

- **Stream A — Competitors + reviews.** Find 8–10 brands/apps in the segment, then mine Google Maps, Trustpilot, local aggregators (e.g. vidhuk.ua, otzyvua.net, hotline.ua for UA; otzovik.com, irecommend.ru for RU; etc.), brand-owned review pages, and YouTube/Instagram comments.
- **Stream B — Reddit (or functional equivalents).** Subreddit lists per category live in `references/research-sources.md`. **CRITICAL — Reddit access rule: research Reddit ONLY through the web browser via the Claude in Chrome extension (the `mcp__Claude_in_Chrome__*` tool family — `navigate`, `get_page_text`, `find`, `read_page`). Do NOT use `WebFetch` / `mcp__workspace__web_fetch`, `curl`, `wget`, Python `requests`, or any other HTTP client for `reddit.com` or `old.reddit.com` URLs.** Reddit blocks non-browser user-agents and returns empty/blocked responses (HTTP 403 or a placeholder shell), which silently corrupts research with "no data" gaps that look like missing themes. If Claude in Chrome is unavailable in this environment, do not silently fall back to broken WebFetch results — pivot to PriceScope / Mumsnet / WeddingWire / Bogleheads / TripAdvisor forums / category-specific equivalents and say so transparently in the deliverable.
- **Stream C — Quora + industry blogs + media.** Long-form expert observations, Q&A psychology threads, trade press, Vogue/Marie Claire/Forbes/CNBC-class commentary.
- **Stream D — Local-language forums + cultural context.** The geography-specific layer. For Ukraine that's Sovetchitsa Kidstaff / Wedding.ua / Vesilya.com.ua / TG; for Poland — Wizaz / Kobieta.pl; etc. See the source catalog in `references/research-sources.md`.

Launch all four agents in a **single message with four `Agent` tool calls** so they run concurrently. Each agent should return ~2,000–2,500 words structured as: list of quotes with source URLs, observed patterns, source directory.

Critical instruction to repeat verbatim in every subagent prompt: *"Do not invent quotes or URLs. If a source is restricted, say so. Every quote must have the source URL it came from. For Reddit specifically — use Claude in Chrome browser tools ONLY; do not use WebFetch or any HTTP client because Reddit blocks restricted user-agents."*

## Step 3 — Synthesize personas

After the four streams return, cluster the inputs along **emotional/motivational axes**, not demographic ones. A good final set is **4–6 personas**, each with a distinct emotional center of gravity.

Naming convention: a short evocative Russian/Ukrainian/English phrase + an English archetype tag in parentheses. Examples that worked: `"Я заслужила" (The Earned-It Self-Rewarder)`, `"Боюсь облажаться" (The Anxious Proposer)`, `"Оберіг війни" (The Wartime Ritual-Buyer)`.

Why emotional clustering wins: in mid-premium and emotionally-loaded categories (jewelry, dating, fertility, luxury, weddings, therapy), demographics fail to predict purchase behavior — the same 35-year-old woman acts completely differently when in "I-earned-it" mode vs. "tiha-zrada" mode. Personas organized by emotion produce creative briefs that actually convert; personas organized by age + income produce wallpaper.

For each persona produce:

- **Profile** — gender/age, income, geography, habits, triggers, psychotype (6–8 bullet points).
- **Real Voices** — 4–5 paraphrased-but-faithful quotes from the research, each with attribution and source URL.
- **Language Bank** — three-column table: *Fear Phrases* (what they're afraid of, in their own words) / *Objections* (what stops them buying) / *What Converts Them* (specific levers that work).
- **Creative Directions** — three labeled paragraphs: *Visual Style*, *Narrative Angle*, *Hook Approach*. Be specific (sample headlines, palette, format), not generic.

See `references/document-format.md` for the exact required structure, including the Executive Summary and Source Directory templates.

## Step 4 — Generate the `.docx`

Once personas are written, assemble a single JSON payload describing the whole document, then run the bundled builder:

```bash
node scripts/build_persona_doc.js <input.json> <output.docx>
```

The script accepts a JSON file matching the schema documented at the top of `scripts/build_persona_doc.js` and produces a Word document with:

- Title page (market + segment + categories + date)
- Executive Summary (paragraphs + bullets + a summary table of personas)
- One section per persona (Profile bullets → Real Voices with golden vertical accent → Language Bank table → Creative Directions paragraphs)
- Source Directory grouped into 6–9 thematic sub-sections, every URL clickable
- Optional Limitations section (transparency about what couldn't be retrieved)

Validate the produced file with the docx skill's validator:

```bash
python /var/folders/89/xlywcnmx1pj_p8_k7vx68c1c0000gp/T/claude-hostloop-plugins/98c7fdd041d28e4d/skills/docx/scripts/office/validate.py <output.docx>
```

The exact JSON schema is in `scripts/build_persona_doc.js` (top of file) and a populated example is in `assets/example_payload.json`.

## Step 5 — Verify sources

Before delivering, run a quick HTTP spot-check on the cited URLs:

```bash
for url in <list-of-cited-urls>; do
  code=$(curl -s -o /dev/null -w "%{http_code}" -L -A "Mozilla/5.0" --max-time 8 "$url")
  echo "$code  $url"
done
```

200/301/302 = good. 403 from PriceScope or Cloudflare-protected sites is acceptable (anti-bot, works in browser). **403 from reddit.com is also expected** — Reddit blocks non-browser user-agents; the URL still works in a real browser, so do not treat a 403 from Reddit as a broken link. 404/500 = fix or replace before delivering. **Never silently keep a broken URL** — either find the working version or drop the citation and replace with another verified source.

## Step 6 — Deliver

Save the `.docx` to the outputs folder, then present it with `mcp__cowork__present_files` so the user can open it. In the chat summary, surface:

- The named personas (1 line each)
- The single biggest strategic insight that fell out of the research
- Any transparency caveats (e.g. "Reddit was researched via Claude in Chrome; X subreddits could not be opened, used PriceScope as equivalent")
- A note that the file imports cleanly into Google Docs via drag-and-drop

Do **not** restate the full document in chat — the user can open it.

## Output language

Always produce the deliverable in the language the user has been writing in. If they wrote the brief in Russian, the doc is in Russian (with original-language quotes preserved verbatim from the source). If in English, English. Persona names can be code-switched (e.g. Russian cluster name + English archetype tag) when it adds emotional precision — this is a feature, not a bug.

## Anti-patterns to avoid

- Inventing quotes. Every quote must be traceable to a URL the user could open and read.
- **Fetching Reddit with WebFetch / curl / Python requests.** Reddit blocks restricted user-agents and returns empty or 403 responses — so the subagent ends up with no real Reddit data while *thinking* it tried. Always use the Claude in Chrome browser MCP tools (`mcp__Claude_in_Chrome__navigate` + `get_page_text` / `find`) for any reddit.com URL.
- Demographic-only clustering. "Women 25–35, $50k+, urban" is not a persona; it's a Facebook ad set.
- Generic Creative Directions like "use modern visuals, target on Instagram". Each direction must contain a sample headline, palette, narrative, or hook.
- Source Directory that lumps everything into one bullet list. Group by source type (brand sites, aggregators, forums, Reddit-alternatives, Quora, industry blogs, local media, limitations).
- Skipping clarifying questions. The 4 multiple-choice questions are the difference between a useful skill and a generic one.
- Hiding limitations. If Reddit was blocked, or Quora was JS-walled, or Telegram couldn't be parsed — say so explicitly in a "Limitations" subsection of the Source Directory. Transparency is what makes the deliverable defensible to a CMO.
