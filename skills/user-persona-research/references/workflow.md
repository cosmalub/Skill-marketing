# Research Workflow — Detailed

Launch all four research subagents in a single message with four `Agent` tool calls so they run concurrently. Below are the prompt templates for each stream. Adapt the niche/geo placeholders before sending.

## Universal rules for every subagent

Repeat the following verbatim in every subagent prompt:

> CRITICAL: Do not invent quotes or URLs. For every quote, attach the source URL it came from. If a source is restricted, blocked, or JavaScript-rendered, say so transparently rather than guessing the contents. Quote in the original language and add a short translation if it isn't the user's working language. Aim for ~2000–2500 words of structured output.
>
> CRITICAL — Reddit access rule: research Reddit ONLY through the web browser via the Claude in Chrome extension (the `mcp__Claude_in_Chrome__*` tool family — `navigate`, `get_page_text`, `find`, `read_page`). Do NOT use `WebFetch` / `mcp__workspace__web_fetch`, `curl`, `wget`, Python `requests`, or any other HTTP client for `reddit.com` or `old.reddit.com` URLs. Reddit blocks non-browser user-agents and returns empty/403/placeholder responses, which silently corrupts research with "no data" gaps that look like missing themes.

## Stream A — Competitors + reviews

Prompt template:

```
You are doing qualitative research on the {NICHE} market in {GEO}.
Buyer profile: {BUYER}. Segment: {SEGMENT}. Categories: {CATEGORIES}.

Tasks:
1) Identify the top 8–10 brands/apps operating in this segment. For each: name,
   URL, 1-sentence positioning, price tier, signature product or feature.
2) Collect real customer reviews about these brands from any source you can
   access — Google Maps reviews, Trustpilot, Reviews.io, ProvenExpert, local
   aggregators (search "{NICHE} відгуки" or "{NICHE} отзывы" or "{NICHE} reviews"
   depending on geo), brand-owned review pages, Rozetka/Amazon/equivalent
   product pages, YouTube comments under brand-review videos.
3) For each review, extract: exact phrase (original language) + source URL +
   emotional tone tag + topic tag (quality / service / price / trust / gifting /
   self-purchase / etc.).
4) Pay special attention to: complaints (fake stones, plating failures, refund
   fights, sizing, delivery), emotional moments (proposal, gift reveal, milestone
   purchase), trust signals people care about (certificates, hallmarks, warranty,
   country of origin), and status signals.

Deliverable (≤2500 words):
A) Competitor table (8–10 rows)
B) 20+ real review quotes with attribution and URLs
C) 4–6 recurring emotional/behavioral themes
D) Source Directory: every URL you actually visited

CRITICAL: Do not invent quotes or URLs. Today is {TODAY}.
```

## Stream B — Reddit (or functional equivalents)

Reddit blocks non-browser user-agents at the HTTP layer. The subagent **must** access Reddit through the Claude in Chrome browser extension (`mcp__Claude_in_Chrome__*` tools), not through `WebFetch` / `curl` / Python. If Claude in Chrome is unavailable in this environment, the subagent should pivot to functionally equivalent forums and say so transparently. The key word is *psychographic*: we want candid, emotional, peer-to-peer talk — not influencer posts.

Prompt template:

```
You are doing qualitative research for User Personas in the {NICHE} market.
Buyer: {BUYER}. Segment: {SEGMENT}. Categories: {CATEGORIES}.

Mine REDDIT for real candid emotional discussions. Geographic restriction does
not apply — global English-language Reddit is fair game because psychographic
themes (anxiety, self-reward, gifting failure, scam fear, post-loss buying) are
universal.

ACCESS RULE — read carefully:
Reddit ONLY through the Claude in Chrome browser extension. Use:
  - mcp__Claude_in_Chrome__navigate         to open the URL in the real browser
  - mcp__Claude_in_Chrome__get_page_text    to extract thread + comment text
  - mcp__Claude_in_Chrome__find             to locate specific phrases / comments
  - mcp__Claude_in_Chrome__read_page        for fuller page reads with structure
Do NOT use WebFetch / mcp__workspace__web_fetch / curl / wget / Python requests
for any reddit.com or old.reddit.com URL. Reddit blocks restricted user-agents
and returns empty/403/placeholder responses, which corrupts the research with
silent gaps. Tip: old.reddit.com renders cleaner in get_page_text than the
new design, but both work via the browser.

If Claude in Chrome is not available in this environment, do NOT silently fall
back to WebFetch. Skip Reddit and pivot to the functional equivalents below,
calling that out explicitly in your Limitations section.

Suggested subreddits — adapt to niche:
{LIST OF 8–12 SUBREDDITS — see "Subreddit catalog" below}

Search queries to seed your navigation:
- "site:reddit.com {NICHE} regret"
- "site:reddit.com bought myself {CATEGORY}"
- "site:reddit.com {NICHE} scam" / "{NICHE} fake"
- "site:reddit.com {CATEGORY} disappointed"
Use Google (via WebFetch is fine) to find thread URLs, then open each thread in
Claude in Chrome to actually read it.

Functional equivalents if Claude in Chrome is unavailable:
- For weddings/engagements: PriceScope, Weddingbee Boards, WomanGettingMarried, Mumsnet
- For relationships/breakups: WomanGettingMarried, Divorced Girl Smiling
- For finance/budgeting: Bogleheads
- For travel: TripAdvisor / FlyerTalk forums
- For software/SaaS: HackerNews, IndieHackers, Lobsters
- For health: HealthUnlocked, Patient.info forums
…and say so in the deliverable. Do not invent Reddit threads.

Extract from each thread: 2–5 verbatim quotes + username if visible + thread URL
+ emotion tag + buyer-type tag (self-purchase / gifter / shared / post-event).

Deliverable (≤2500 words):
A) 25+ real quotes with URLs
B) 6–8 recurring psychographic themes
C) Language-bank starter — phrases people actually use
D) Source Directory of every thread URL pulled
E) Limitations — if any subreddits / threads couldn't be opened in the browser,
   list them and explain why

CRITICAL: Do not invent. Today is {TODAY}.
```

### Subreddit catalog (starter — adapt per niche)

| Niche | Likely subreddits |
|---|---|
| Jewelry / weddings | r/EngagementRings, r/jewelry, r/labgrowndiamonds, r/weddingplanning, r/Diamonds, r/Weddingsunder10k |
| Dating / relationships | r/dating, r/datingoverthirty, r/relationships, r/AskMen, r/AskWomen |
| Fitness / weight loss | r/loseit, r/Fitness, r/xxfitness, r/intuitiveeating |
| Skincare / beauty | r/SkincareAddiction, r/30PlusSkinCare, r/AsianBeauty, r/MakeupAddiction |
| Parenting | r/Parenting, r/beyondthebump, r/toddlers, r/breastfeeding |
| Travel | r/travel, r/solotravel, r/digitalnomad, r/onebag |
| SaaS / B2B | r/SaaS, r/sales, r/startups, r/marketing |
| Fertility / family planning | r/InfertilityBabies, r/IVF, r/TryingForABaby |
| Mental health / therapy | r/therapy, r/CPTSD, r/anxiety |
| Finance / investing | r/personalfinance, r/Bogleheads, r/investing, r/Frugal |

## Stream C — Quora + industry blogs + media

Prompt template:

```
You are doing qualitative research for User Personas in the {NICHE} market.
Buyer: {BUYER}. Segment: {SEGMENT}. Categories: {CATEGORIES}.

Mine QUORA, industry trade blogs, mainstream lifestyle media, and category-
specific publications for candid discussions and expert observations about
buyer behavior.

Sources to target:
1) Quora — search "why do {BUYER} buy {NICHE}", "{NICHE} regret", "{CATEGORY}
   gift gone wrong", "how to choose {CATEGORY}"
2) Industry expert blogs — research the top 3–5 for the niche (e.g. for jewelry:
   Diamonds.Pro, Brilliant Earth blog, PriceScope; for dating apps: Match's
   blog, Hinge's "no ordinary love"; for travel: Skift, Thrifty Traveler)
3) Mainstream lifestyle press — Vogue, Marie Claire, Elle, GQ, Refinery29,
   The Cut, Bustle plus local-language equivalents
4) Forums specific to the niche — PriceScope for jewelry, Pricescope-equivalents
   for other categories (e.g. Watchuseek for watches, RPF for relationships)

Extract:
- Real quotes from Quora answers and forum posts (with URLs)
- Expert observations from industry blogs about buyer segments
- Generational shifts (Gen-Z vs. millennial vs. Gen-X attitudes)
- Cultural/regional nuances if you find any

Deliverable (≤2500 words):
A) 20+ quotes/insights with URLs
B) 5–7 emerging psychographic patterns
C) Cultural / generational notes
D) Source Directory

CRITICAL: Do not invent. Today is {TODAY}.
```

## Stream D — Local-language forums + cultural context

This stream localizes the research. Adapt the source list to the geography. Below is a starter catalog.

| Geo | Local sources |
|---|---|
| Ukraine | Sovetchitsa Kidstaff (`sovet.kidstaff.com.ua`), Wedding.ua, Vesilya.com.ua, Vidhuk.ua, Hotline.ua reviews, Vogue.ua, The Village UA, Liga.life, Forbes.ua, Modista.ua, Telegram via Google search |
| Russia | Pikabu, Otzovik.com, Irecommend.ru, Forum.materinstvo.ru, Cosmopolitan.ru, The Village RU |
| Poland | Wizaz.pl, Kobieta.pl, Wykop.pl, Pudelek, Wirtualna Polska forum |
| Germany | Gutefrage.net, Stern Mom-Forum, urbia.de, urbanite.de |
| France | Doctissimo forum, aufeminin.com, Madmoizelle |
| Spain | Enfemenino.com, Forocoches, Bebés y más |
| US/UK English | already covered by Stream B; add Mumsnet (UK), The Knot Community, WeddingWire forum |
| India | Quora India answers, BabyCenter India, MeritShine forum |
| Brazil | Reclame Aqui (reviews), Tudogostoso forum, BabyCenter Brasil |
| MENA | Reddit MENA subs (via Claude in Chrome — see Stream B rule), Bayut forums, Cocomac Egypt forums |

Prompt template:

```
You are doing qualitative research for User Personas in the {NICHE} market
in {GEO}. Buyer: {BUYER}. Segment: {SEGMENT}.

Find local-language (and culturally local) discussions about buying {NICHE}.
Do NOT limit to global English forums — go native:

{LIST 6–10 SPECIFIC FORUMS/SITES FOR THIS GEO from table above}

Use search queries in the LOCAL language. For each thread/source pulled:
- 2–5 verbatim quotes in the original language
- Short translation if the source language isn't the user's working language
- Emotion tag + buyer-type tag

Pay special attention to culturally specific themes — religious, generational,
regional, historical, political (e.g. wartime context in Ukraine, dowry
tradition, inheritance customs, language politics, climate-driven shifts).

If any geo-local subreddits are in scope (e.g. r/ukraine, r/poland, r/india),
access them via Claude in Chrome browser tools only — never WebFetch — same
rule as Stream B.

Deliverable (≤2500 words):
A) 20+ real quotes with URLs and translations
B) 5–7 culturally specific psychographic themes
C) Cultural context notes the international reader needs to interpret the data
D) Source Directory

CRITICAL: Do not invent. Today is {TODAY}.
```

## After all four streams return

You should have ~80–120 real quotes spread across 4 source families, with overlapping but distinct themes. Look for:

- **Quotes that show up in multiple streams** — these point to universal themes, persona spines.
- **Quotes that show up in only one stream** — these point to culturally or platform-specific personas (e.g. wartime amulet buyers, only visible in Stream D).
- **Themes that contradict each other** — these usually become two separate personas, not one averaged one (e.g. "lab-grown evangelist" vs. "natural-stone romantic").

Then move to synthesis. See `document-format.md` for what the output looks like.
