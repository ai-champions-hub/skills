# HANDOFF - custody platform migration plan - 2026-08-07 - hop 2

## 1. THE JOB
A migration plan moving four custody accounts to the new platform without breaking the quarterly reporting cycle, written for the operations committee and the incumbent custodian's transition desk.

## 2. CONSTRAINTS (VERBATIM)
- "nothing moves in the two weeks either side of a quarter end, that is not negotiable" - stated early
- "I want the plan in one document, not a deck and a document and a spreadsheet" - stated early
- "the transition desk gets the version with dates, the committee gets the version with money" - stated mid
- "we are not renegotiating the fee schedule as part of this, that is a separate conversation" - stated mid
- "if the tax lot history does not come across cleanly the whole thing stops" - stated late

## 3. DECISIONS MADE
| Decision | Basis | Tag |
|---|---|---|
| Four accounts move, the two trust accounts stay where they are | user listed the four by name in the third message | VERIFIED |
| Move happens in two waves, not one | user said "I am not doing all four in one weekend" | VERIFIED |
| Wave one is the two smallest accounts | inferred from the risk discussion, never confirmed | ASSUMED |
| Cutover weekend is 14-15 November, outside the quarter-end window | derived from the stated blackout rule and the 2026 calendar | VERIFIED |
| Tax lot history is the gating item for both waves | user statement in the last message, quoted in section 2 | VERIFIED |
| Reporting continuity is measured against the September pack | carried from the earlier block, unchanged (carried, hop 2) | VERIFIED |
| The incumbent will supply a full position file rather than a delta file | nobody has asked them | ASSUMED |

## 4. CORRECTIONS ALREADY MADE - DO NOT REGRESS
| I did this | You corrected it to | Still binding |
|---|---|---|
| Proposed a single-weekend cutover for all four accounts | "two waves, and put a full reporting cycle between them" | yes |
| Wrote the plan as a slide outline | "one document, prose and tables, no slides" | yes |
| Included a fee comparison table | "take the fees out entirely, that is a separate conversation" | yes |
| Gave the committee the dated task list | "the committee gets money and risk, the desk gets dates" | yes |
| Assumed the tax lot history would reconcile | "treat that as the thing that stops the project, not a detail" | yes |

## 5. TRIED AND REJECTED
| Approach | Why it was rejected | Reopen only if |
|---|---|---|
| One-weekend cutover for all four accounts | operational risk concentrated in 48 hours with no fallback | the incumbent offers a parallel-run window |
| Moving in January instead of November | January is inside the blackout window on the stated rule | the blackout rule is relaxed in writing |
| Running the two platforms in parallel for a full quarter | double custody fees and duplicate reporting for three months | the incumbent waives the parallel-period fee |
| Handling the tax lot history as a post-migration clean-up | user made it the gating item, not a clean-up task | the new platform accepts a restated cost basis |

## 6. CURRENT STATE
- Draft plan at ./migration-plan-v4.md, sections 1 to 5 written, the rollback section is an empty heading - VERIFIED
- Account inventory with balances at ./accounts-inventory.xlsx, reconciled to the July statements - VERIFIED
- Blackout calendar for 2026 and 2027 at ./blackout-dates.md - VERIFIED
- The incumbent's transition desk has not yet been contacted about the November weekend - VERIFIED
- Tax lot history is believed to be exportable in the format the new platform ingests - ASSUMED
- The September pack is the continuity baseline, established in the earlier block - VERIFIED (carried, hop 2)
- The two trust accounts are believed to be out of scope for the whole programme - ASSUMED

## 7. OPEN AND CONTRADICTORY
| Item | Status |
|---|---|
| Whether the new platform accepts a restated cost basis, asked twice, never answered | OPEN |
| Who signs the transition instruction, the principal or the operations committee | OPEN |
| "two waves with a full reporting cycle between them" vs "I would like this finished in the calendar year" | CONFLICT - the year-end wish came later; the two-wave rule was never withdrawn |

## 8. NEXT STEP
Write the rollback section of ./migration-plan-v4.md, stating what happens if the
tax lot history fails to reconcile on the wave-one cutover weekend.

## 9. DELIBERATELY DROPPED
- The whole platform-selection discussion, the three vendor demos and their notes, the earlier fee comparison, and every draft of the plan before v4. All are in the custody-migration project folder and none of them change what happens next.

## 10. RE-SUPPLY IN THE NEW CONVERSATION
- ./migration-plan-v4.md, ./accounts-inventory.xlsx and ./blackout-dates.md
- The new platform's onboarding pack and the incumbent's transition checklist
- First move: run the visibility test before asking for any number back.
