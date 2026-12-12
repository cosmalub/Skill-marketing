# Source Catalog

This file is a living reference of where to look for real customer voice. Use it as a starter — every new niche will reveal a few category-specific gems that should be added back here over time.

## Access rules to keep in mind

Some sources block non-browser user-agents and will silently return empty or 403 responses if accessed via `WebFetch` / `curl` / Python. The most important one in this skill's workflow:

- **Reddit (`reddit.com`, `old.reddit.com`)** — research ONLY through the Claude in Chrome extension (`mcp__Claude_in_Chrome__navigate` + `get_page_text` / `find` / `read_page`). Do NOT use `WebFetch` / `mcp__workspace__web_fetch` / `curl` / `wget` / Python `requests` for any Reddit URL. Reddit blocks restricted user-agents and the response will look like a page exists when it doesn't — corrupting research with silent gaps. If the browser tools aren't available, skip Reddit and pivot to functional equivalents (see Stream B in `workflow.md`), and call that out in the Limitations section.

- **PriceScope, Mumsnet, some Cloudflare-protected forums** — often return 403 to HTTP clients but work in a real browser. If WebFetch gives a 403, try Claude in Chrome before declaring the source unreachable.

- **Quora, Telegram public channels** — JS-rendered shells via WebFetch; Claude in Chrome handles them correctly.

## Universal sources (work for almost any niche)

| Source | What it gives you | URL pattern | Access |
|---|---|---|---|
| Trustpilot | Aggregated multi-brand reviews | `trustpilot.com/review/<brand>` | WebFetch OK |
| ProvenExpert | DACH-region review aggregator | `provenexpert.com/<brand>` | WebFetch OK |
| Reviews.io | UK-leaning aggregator | `reviews.io/company-reviews/store/<brand>` | WebFetch OK |
| Sitejabber | US-leaning aggregator | `sitejabber.com/reviews/<brand>` | WebFetch OK |
| Google Maps | Local business reviews | `google.com/maps/place/<brand>` | WebFetch OK |
| YouTube comments | Long-tail emotional reactions under brand or review videos | `youtube.com/...` (search "<brand> review") | WebFetch OK |
| Quora | Q&A psychology threads | `quora.com/...` | Claude in Chrome (JS-rendered) |
| **Reddit** | **Candid peer discussion — but blocks restricted user-agents** | `reddit.com/r/<sub>` | **Claude in Chrome ONLY — never WebFetch/curl/requests** |

## Geography-specific source catalogs

### Ukraine
- `sovet.kidstaff.com.ua` — largest UA women's advice forum
- `wedding.ua/forum/` — wedding-specific
- `vesilya.com.ua` — wedding alternative
- `vidhuk.ua` — UA review aggregator
- `otzyvua.net` — UA review aggregator (RU/UA mixed)
- `hotline.ua/reviews/` — price-comparison + reviews
- `rozetka.com.ua` — product reviews on the marketplace
- `vogue.ua`, `marie-claire.ua`, `elle.ua` — lifestyle press
- `the-village.com.ua`, `village.com.ua/village` — long-form journalism
- `forbes.ua`, `mc.today`, `epravda.com.ua` — business press
- `liga.life`, `liga.net` — news (note: `life.liga.net` paths often 404'd — try `liga.life/article/...`)
- `jetsetter.ua`, `modistaua.com` — fashion + jewelry editorial
- Telegram via `site:t.me <niche>` Google search

### Russia / Russian-speaking
- `pikabu.ru` — Reddit-like, candid
- `otzovik.com`, `irecommend.ru` — review aggregators
- `forum.materinstvo.ru`, `forum.cosmo.ru` — women's forums
- `cosmopolitan.ru`, `the-village.ru`, `wonderzine.com`
- `vc.ru` — startup/marketing trade press

### Poland
- `wizaz.pl` — beauty + lifestyle forum
- `kobieta.pl`, `kobieta.gazeta.pl` — women's portals
- `wykop.pl` — Reddit-like
- `pudelek.pl` — celebrity / lifestyle
- `forum.gazeta.pl`, `wp.pl` forum

### Germany / DACH
- `gutefrage.net` — Q&A
- `urbia.de`, `eltern.de` — parenting
- `stern.de/familie/forum` — women/family
- `forum.kleinezeitung.at` (Austria)
- `bunte.de`, `gala.de`, `vogue.de`

### France
- `doctissimo.fr/forum/` — health + lifestyle
- `aufeminin.com/forum/`
- `madmoizelle.com`, `slate.fr`, `marieclaire.fr`

### Spain / LATAM
- `enfemenino.com/forum/`
- `forocoches.com`
- `mibebeyyo.com`
- `vogue.es`, `vogue.mx`

### UK
- `mumsnet.com/talk/` — candid mums' discussions, gold for any female-led category
- `moneysavingexpert.com/forum/`
- `theknotuk.com` — weddings
- `guardian.co.uk`, `vogue.co.uk`, `stylist.co.uk`

### USA
- `weddingbee.com/boards/`, `theknot.com/community`, `weddingwire.com/wedding-forums`
- `womangettingmarried.com` — has rich comments
- `divorcedgirlsmiling.com`, `worthy.com/blog`
- `refinery29.com`, `thecut.com`, `bustle.com`, `glamour.com`
- Vox, NYT Wirecutter (product reviews + lifestyle)

### India
- `quora.com/+India answers` — search Quora with India + niche
- `babycenter.in`
- `merishaadi.com`
- `MissMalini`

### MENA / Gulf
- `bayut.com/forums` (real estate)
- `sayidaty.net` — Arabic women's portal
- `cocomac` Egypt forums
- `expatwoman.com` (Dubai/Middle East)

## Niche-specific catalogs

### Jewelry / weddings / engagement
- `pricescope.com/community/` — gold-mine diamond + ring forum (Cloudflare; may 403 via WebFetch — use Claude in Chrome if so)
- `diamonds.pro/education/` — buyer-education blog
- `brilliantearth.com/blog/` — industry blog
- `langantiques.com/blog/`
- `jewelryconnoisseur.net`
- For Ukraine specifically: Zbird reviews, Guzema reviews via gowrite.info, OBERIG, Kochut, SOVA, Kimberli

### Dating / relationships
- `pewresearch.org` — quantitative backing for psychographic claims
- `psychologytoday.com` blogs
- Hinge's "No Ordinary Love" research reports
- Match.com Singles in America data
- App reviews on App Store + Google Play (often missed but rich)

### Fitness / weight loss
- `myfitnesspal.com/community/`
- `nerdfitness.com/blog/`
- `Healthline.com` long-form
- App reviews

### Skincare / beauty
- `beautypedia.com/` (Paula's Choice)
- `incidecoder.com` (ingredient deep-dives + comments)
- `makeupalley.com/product/` reviews — old but rich
- Beauty Brains podcast notes

### Parenting / kids' products
- `babycenter.com/community/`
- `commonsensemedia.org` reviews
- `whattoexpect.com/forums/`

### Travel
- `tripadvisor.com/ShowForum-` city forums
- `flyertalk.com` — frequent-flyer culture
- `nomadlist.com` (digital nomad)
- Substack travel writers

### SaaS / B2B
- `g2.com`, `capterra.com`, `softwareadvice.com` — review aggregators
- `producthunt.com` comment threads
- `hackernews` ("show HN: ...")
- LinkedIn Pulse posts
- `ycombinator.com/launches/`

### Healthcare / pharma
- `patient.info/forums/`
- `healthunlocked.com`
- `dailystrength.org`
- `prevention.com`, `everydayhealth.com`
- Country-specific patient associations

### Fertility / family planning
- `fertility-iq.com`
- `theivfwarrior.com`
- IVF subreddits + r/InfertilityBabies — **access via Claude in Chrome only**
- `babycenter.com/forums/trying-to-conceive`

### Mental health / therapy
- `psychcentral.com/forums/`
- `7cups.com` listener notes
- `therapy.com` blog
- Trauma-informed substacks

### Finance / investing
- `bogleheads.org/forum/`
- `fool.com` editorial comments
- `mrmoneymustache.com/forum/`
- Personal-finance subreddits — **access via Claude in Chrome only**

### Beauty + cosmetic procedures
- `realself.com` — patient reviews of cosmetic procedures
- `nip-tuck-talk.com`

## How to extend this catalog

When you finish a research project, add 2–3 newly discovered sources to the right section above. Sources that earned their keep across multiple briefs (e.g. PriceScope for jewelry, Mumsnet for any female-led UK topic) deserve a sentence of context next to them. If you discover a new source with an access quirk (CAPTCHA wall, user-agent block, geo-fence), document the workaround next to the entry — future runs save hours when access traps are pre-documented.
