# Disconfirming Search Pack - four-day week (unpaired fixture)

This file exists so `--verify` can prove the checker reads the pairs, not the counts. B1 below has three affirmative rows and three negative ones, three A letters and three B letters, and a Pair label on every row - it balances on every number the checker can count. No row actually mirrors the row it is paired with: each pair asks about a different thing, so both queries could come back full and nothing would have been tested. None of it is a real pack. Do not copy it.

## B0 Question

Whether to move a 40-person professional services firm to a four-day week at full pay, or to keep a five-day week and spend the same money on headcount and flexible hours.

Scope: decision horizon 12 months; UK and US professional services, 20–200 staff; if wrong, the cost is a reversal that damages retention more than the status quo would have.

## B1 Symmetry

| # | Pair | Dir | Query (paste as-is) | Where to run it | What a hit would mean |
|---|------|-----|---------------------|-----------------|-----------------------|
| 1 | P1 | A | benefits of a four-day week for graduate recruitment | Google | Something about hiring |
| 2 | P1 | B | drawbacks of a four-day week for payroll configuration | Google | Something about payroll, which row 1 never asked about |
| 3 | P2 | A | reasons to shorten the week for client retention | Google | Something about retention |
| 4 | P2 | B | problems with shift handover under compressed hours | Google | Something about handover, which row 3 never asked about |
| 5 | P3 | A | `"four-day week" case for adoption in professional services` | Google | Something about adoption |
| 6 | P3 | B | `"four-day week" criticism of the pilot methodology` | Google Scholar | Something about method, which row 5 never asked about |

## B2 Opponent vocabulary

| Your term | Their term | Variants to spell out | Why the term differs |
|-----------|-----------|-----------------------|----------------------|
| four-day week | compressed hours | four day week, 4-day week, four-day working week, compressed hours working | Payroll and HR systems have no field called "four-day week" |
| four-day week | reduced-hours working | reduced hours working, reduced-hours worker, reduction in hours | The term used in employment law and tribunal records |
| productivity gain | work intensification | work intensification, intensified work, work intensity | Occupational health frames the same hours as load, not gain |
| trial | unblinded self-selected pilot | self-selected, self selected, self-selection | Methodologists name the design, not the intervention |
| wellbeing improvement | self-reported affect | wellbeing, well-being, well being, self-report, self-reported | Psychometrics distinguishes report from outcome |
| flexible working | schedule unpredictability | unpredictability, unpredictable scheduling, schedule instability | Labour scholarship treats employer-set flexibility as a cost |

Truncation (`intensif*`) does not work in general web search. Each variant above is written out because the engine will not expand it.

| # | Dir | Query (paste as-is) | Where to run it | What a hit would mean |
|---|-----|---------------------|-----------------|-----------------------|
| 7 | B | `"work intensification" "compressed hours" occupational health` | PubMed | The health literature's version of the same change |
| 8 | B | `"reduced-hours working" tribunal OR "employment appeal"` | [VERIFY] Employment tribunal decisions service at gov.uk | Where the arrangement created a legal obligation |
| 9 | B | `"unblinded" OR "self-selected" pilot "working time" methodology critique` | Google Scholar | Design criticism from people who do this for a living |

## B3 Hostile sources

| # | Dir | Query (paste as-is) | Where to run it | What a hit would mean |
|---|-----|---------------------|-----------------|-----------------------|
| 10 | B | `"four-day week" criticism cost employers` | [VERIFY] Confederation of British Industry | The employer-side argument at full strength |
| 11 | B | `"working time" reduction submission consultation` | regulations.gov | Adverse comments filed by regulated parties |
| 12 | B | `"four day week" workload culture review` | Glassdoor | What staff say once the announcement is old |
| 13 | B | `"four-day week" evidence session witness` | UK Parliament committee reports | Where the arrangement was examined under questioning |

## B4 Adjacent field

- Field: occupational and organisational psychology - calls this work-schedule redesign and has run controlled shift studies since the 1970s.
- Field: health services research - calls this compressed shift working and has measured error rates in nursing and aviation.

| # | Dir | Query (paste as-is) | Where to run it | What a hit would mean |
|---|-----|---------------------|-----------------|-----------------------|
| 14 | B | `"compressed work week" shift length error rate nursing` | PubMed | Error data from a field that measures errors |
| 15 | B | `"work schedule redesign" longitudinal field experiment` | Google Scholar | A design stronger than a self-selected pilot |
| 16 | A | `"shift compression" fatigue recovery within-subject` | PubMed | Whether recovery offsets the longer day |

## B5 Base rate

| # | Dir | Query (paste as-is) | Where to run it | What a hit would mean |
|---|-----|---------------------|-----------------|-----------------------|
| 17 | BASE | `"four-day week" how many organisations reverted percentage` | Google | The denominator, not the case studies |
| 18 | BASE | `working time reduction firm-level survey sample size response rate` | OECD iLibrary | A population estimate rather than volunteers |
| 19 | BASE | `"organisational change" initiative sustained after two years proportion` | Google Scholar | The generic survival rate of change programmes |

## B6 Embarrassment

**Who would be embarrassed if this were true, and what have they published?**

Parties with a filed record: staffing and recruitment firms whose billable model assumes five days; the consultancies that sold flexible-working programmes instead; the researchers whose earlier compressed-shift findings were negative.

| # | Dir | Query (paste as-is) | Where to run it | What a hit would mean |
|---|-----|---------------------|-----------------|-----------------------|
| 20 | B | `recruitment industry "four-day week" impact billing model` | [VERIFY] Recruiter magazine | The displaced incumbent's own analysis |
| 21 | B | `"compressed work week" author earlier negative finding retraction OR correction` | PubPeer | A contradicted prior result, dated |
| 22 | B | `staffing firm annual report risk factors working time` | SEC EDGAR | What they tell investors, not customers |

## B7 Stop conditions

| What I would have to find | Where it would have to come from | What I would then do |
|---------------------------|----------------------------------|----------------------|
| A firm-level output measure falling in two or more non-self-selected samples | Google Scholar or OECD iLibrary, peer-reviewed or official statistics | Drop the four-day option and reopen the flexible-hours option |
| A documented reversal rate above one in four among firms like ours | A survey with a stated sampling frame and response rate | Run a reversible three-month pilot with a pre-set exit test rather than a policy change |
