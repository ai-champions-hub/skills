# Where contrary evidence lives

## Contents

- [The five places to look](#the-five-places-to-look) - filings, the complaint layer, the losing side's trade press, the adjacent field, the failure literature.
- [Query patterns that reach them](#query-patterns-that-reach-them) - ten pasteable `TOPIC`/`CLAIM` templates, plus which operators survive which engine.
- [Allowlist](#allowlist) - the canonical venue names `scripts/check_query_pack.py` accepts without `[VERIFY]`. The first block is general: search, scholarly, registry and public-record venues that serve every field. Under it are per-field groups - marketing, design, life sciences, vendor reviews, employment, safety and enforcement. Read your own group, grep the rest.
- [Generic venue categories](#generic-venue-categories) - the category nouns the checker rejects as venue cells.

Contrary evidence is rarely in the same place as supporting evidence. Supporting evidence is published by people with a reason to publish it. Contrary evidence sits in filings, dockets, registries, complaint databases, dissertations, employee reviews and the trade press of the losing industry.

Use this file two ways: as the catalogue when writing B3, and as the checker's allowlist. Any venue named in a pack that does not appear in `## Allowlist` must carry `[VERIFY] ` followed by the candidate name, so the user knows what to confirm. A bare `[VERIFY]` with nothing after it fails the check, and no block may have more than a third of its venues unconfirmed: a pack whose venue column is all `[VERIFY]` names no findable source.

The strings under `## Generic venue categories` are the names of *kinds* of venue. They are useful for thinking and are rejected by the checker as venue cells. "Trade press" is not a venue; *Recruiter* is.

## The five places to look

**1. Filings, not publications.** Anyone under a filing obligation has already written down the bad news in a place with a deadline. Regulatory dockets, trial registries, annual report risk factors, audit reports, inspector general findings, court exhibits. This is where the 43-percentage-point gap between what regulators saw (51% positive) and what journals printed (94% positive) lived in Turner et al. 2008.

**2. The complaint layer.** Consumer complaint databases, employee reviews, enforcement actions, class action filings, professional disciplinary records. People complain in specific, dated, searchable language that vendors never use.

**3. The losing side's trade press.** Every displaced incumbent has an industry association with a newsletter, a lobbying position and commissioned research. It is biased, it is also the only place the counter-argument is made at full strength by people who know the details. Every field has one: the agency trade weekly when a channel budget moves, the vendor whose component the new design system replaces, the contract lab whose assay is being dropped, the integrator that loses the build. Name the outlet, not the category - *Marketing Week*, *Nielsen Norman Group*, *Recruiter* - and if it is not in the allowlist, mark it `[VERIFY]` rather than retreating to something vaguer.

**4. The adjacent field.** The same mechanism under a different name. Occupational and health-services research have measured compressed shift working since the 1970s; management literature usually rediscovers it without citing them. The pattern repeats in every field: what product calls a navigation redesign, HCI has measured as information scent; what marketing calls brand equity, accounting has already written down as an intangible; what a lab calls a validation run, metrology calls an interlaboratory comparison; what procurement calls a phased rollout, project studies call a staged commitment.

**5. The failure literature.** Post-mortems, retracted work, failed replications, discontinued trials, abandoned programmes, "lessons learned" reviews. Almost never indexed under the topic - indexed under the failure.

## Query patterns that reach them

Substitute the topic for `TOPIC` and the claim for `CLAIM`.

| Pattern | Reaches |
|---|---|
| `"TOPIC" (failed OR abandoned OR discontinued OR "did not replicate" OR retracted)` | Failure literature |
| `"TOPIC" site:regulations.gov comment` | Adverse comments from regulated parties |
| `"TOPIC" ("risk factors" OR "we may not") site:sec.gov` | What the vendor tells investors, versus customers |
| `"TOPIC" filetype:pdf (evaluation OR audit OR "post-implementation review")` | Commissioned evaluations, usually unindexed |
| `"TOPIC" -site:VENDORDOMAIN.com (criticism OR overstated OR "no evidence")` | Removes the vendor's own corpus |
| `"CLAIM" "no significant difference" OR "null result" OR "failed to find"` | Null findings phrased as authors phrase them |
| `intitle:"TOPIC" (limitations OR caveats OR "boundary conditions")` | The methods sections nobody reads |
| `"TOPIC" (lawsuit OR settlement OR "consent order" OR "cease and desist")` | Enforcement and litigation |
| `"TOPIC" base rate OR "success rate" OR "how often" -"case study"` | Denominators, with anecdotes stripped |
| `"TOPIC" ("we were wrong" OR "what we got wrong" OR postmortem OR "lessons learned")` | Practitioner reversals |

Operator notes: quoted phrases, `-exclusion`, `site:`, `filetype:`, `intitle:` and uppercase `OR` are supported by the major general engines. Scholarly databases use different syntax; do not carry web operators into them unchecked. Truncation (`epidemiolog*`) works in library databases, not in general web search - write out the variants instead.

## Allowlist

Canonical venue names recognised by `scripts/check_query_pack.py`, matched on whole words - `Bing` does not match `Bingham Institute Review`, and `Bing Institute Review of Working Time` does not match `Bing` either: a name that merely contains a catalogued one is treated as uncatalogued. Anything not matched here needs `[VERIFY] Name of the venue` in the pack.

You may add what you will read once you are there - `Glassdoor reviews`, `SEC EDGAR risk factors`, `CourtListener dockets`, `arXiv preprints`, `National Audit Office value for money reports`, `the Moz blog` all pass, because those words name the material rather than another outlet. Write them in lower case, as you would in a sentence.

What does not pass is a word that builds a different institution around the catalogued name: `Glassdoor Salary Reports` and `Bing Institute Review of Working Time` are inventions, and an invented outlet that happens to contain a real name is still invented. Two things mark a leftover word as another outlet rather than as the material: a word that names a body or a publication on its own (`Institute`, `Journal`, `Quarterly`, `Bulletin`, `Centre`, `Association`), read whatever its capitalisation; or a **capital letter mid-cell**, which is what nobody puts on `preprints` and everybody puts on `Salary Reports`. So `Nielsen Norman Group articles` passes and `the Nielsen Norman Group Review of Enterprise Navigation` does not.

This list is a starting catalogue, not a census. It is weighted to English-language US and UK sources, and a real venue outside it is still the right venue to name. Mark it `[VERIFY] Name` - or, where a block would then go over the one-third limit, name a general engine in the venue column and pin the outlet inside the query with `site:` (`site:legifrance.gouv.fr`, `site:dares.travail-emploi.gouv.fr`), which keeps the specific source named and findable.

- Google
- Google Scholar
- Google Books
- Bing
- DuckDuckGo
- PubMed
- Cochrane Library
- Campbell Collaboration
- Semantic Scholar
- OpenAlex
- Connected Papers
- Lens.org
- Scopus
- Web of Science
- ProQuest Dissertations and Theses
- HathiTrust
- Internet Archive
- Wayback Machine
- arXiv
- bioRxiv
- medRxiv
- PsyArXiv
- SSRN
- OSF Preprints
- RePEc
- NBER working papers
- IMF working papers
- Bank for International Settlements
- OECD iLibrary
- World Bank Open Knowledge Repository
- ClinicalTrials.gov
- WHO ICTRP
- EU Clinical Trials Register
- Clinical Trials Information System
- CTIS
- ISRCTN registry
- PubPeer
- Retraction Watch Database
- regulations.gov
- Federal Register
- SEC EDGAR
- sec.gov
- FTC cases and proceedings
- CFPB Consumer Complaint Database
- CourtListener
- RECAP
- Government Accountability Office
- Congressional Research Service
- oversight.gov
- Inspector General reports
- National Audit Office
- UK Parliament committee reports
- legislation.gov.uk
- Companies House
- EUR-Lex
- European Court of Auditors
- OSHA
- EPA ECHO
- state attorney general press releases
- Hacker News
- Reddit
- Stack Exchange
- LinkedIn
- Glassdoor

### Marketing, advertising and brand

- Search Engine Land
- Search Engine Roundtable
- Google Search Central
- Moz
- Ahrefs
- Semrush
- Marketing Week
- Campaign magazine
- Ad Age
- Digiday
- The Drum
- WARC
- Advertising Standards Authority
- USPTO TTABVUE
- USPTO TSDR
- EUIPO eSearch
- ICO enforcement action

### Design, UX research and accessibility

- Nielsen Norman Group
- Baymard Institute
- Smashing Magazine
- Interaction Design Foundation
- ACM Digital Library
- WebAIM
- WebAIM Million
- W3C Web Accessibility Initiative
- GOV.UK Design System

### Life sciences, lab and clinical practice

- FDA Warning Letters
- FDA 483 inspection observations
- openFDA
- FAERS
- MHRA
- European Medicines Agency
- protocols.io
- Addgene
- Antibodypedia
- CiteAb

### Vendors, software and buyer reviews

- Gartner Peer Insights
- G2
- Capterra
- TrustRadius
- Trustpilot
- GitHub
- Stack Overflow
- Better Business Bureau

### Workplace, people and employment

- Recruiter
- SHRM
- Acas
- Employment tribunal decisions

### Safety, consumer and competition records

- NIOSH
- Health and Safety Executive
- Consumer Product Safety Commission
- SaferProducts.gov
- Competition and Markets Authority

## Generic venue categories

These are categories, not venues. The checker rejects them in a `Where to run it` cell with `GENERIC_VENUE`. Use them to decide *what kind* of source you are hunting, then name the actual outlet, association, forum or docket - and mark it `[VERIFY] Name` if you are not certain it exists under that name.

- conference proceedings
- trade press
- industry association publications
- practitioner forum
- competitor website
- vendor documentation
- union or works council publications
- professional disciplinary register
- textbook
- review sites
- analyst reports
- marketing press
- design blogs
- social media
