# What makes a dashboard honest

A dashboard is a persuasion device by default. It compresses thousands of rows into
five numbers and three pictures, and the reader has no way to audit the compression.
Everything below exists to give the compression back to them.

## Contents

- [The four questions a reader cannot ask you](#the-four-questions-a-reader-cannot-ask-you) — what the file must answer on its own face
- [Placement is an argument](#placement-is-an-argument) — position, order and size as claims you did not write
- [The five ways a well-built dashboard still lies](#the-five-ways-a-well-built-dashboard-still-lies) — truncated axis, partial period, percentage with no base, chosen window, folded tail
- [Charts that inform a decision, versus charts that fill a page](#charts-that-inform-a-decision-versus-charts-that-fill-a-page) — the test each chart has to pass
- [The line between reading and asserting](#the-line-between-reading-and-asserting) — what you may write under a chart and what belongs to the user
- [Before you send it](#before-you-send-it) — the handover, and the one figure to check first
- [Making it recur](#making-it-recur) — what changes when the same file arrives every month

## The four questions a reader cannot ask you

Once a file has been forwarded twice, the person reading it cannot ask the person who
built it anything. So the file has to answer these on its own face:

1. **When is this from?** The as-of date, in the header and in the footer. Not the
   build date, which is a different thing and is printed separately. A dashboard
   built today from an export taken six weeks ago is six weeks old, and only the
   as-of date says so.
2. **How much is this?** Rows read and rows used. The difference between the two is
   where the argument usually lives, so where there is one, the banner opens with it and
   every headline figure says on its own face that it is not the whole file.
3. **What is wrong with it?** The banner. Named problems with counts, in sentences,
   above the numbers rather than in a footnote below them.
4. **Where did this figure come from?** File, column, aggregation, row count. In the
   footer, one line per figure, so a reader can go back to the export and reproduce
   it.

## Placement is an argument

Putting the data-quality banner at the top and the caveats under each chart is not a
formatting choice. A caveat below the fold is a caveat that has been read by nobody,
and a footnote is where a claim goes to avoid being checked. If a problem is real
enough to mention, it is real enough to sit above the number it affects.

The corollary: do not soften the banner. "Some values may be missing" is not a
finding. "Revenue is empty on 31 of 650 rows, so totals are over a smaller base than
the row count" is.

## The five ways a well-built dashboard still lies

**The truncated axis.** Starting a y-axis at 90 instead of 0 turns a 2% move into a
cliff. Legitimate when the reader has to see small movements; dishonest when it is
not labelled. This builder labels it on the chart.

**The partial period.** The last bar or point in almost every monthly export is a
part-month, and it always looks like a fall. This is the most common false alarm in
recurring reporting. Say it in the caveat every time, or set `as_of` to the last
complete period and filter to it.

**The percentage without a base.** "Satisfaction is up to 80%" over five responses.
The rule in this skill is mechanical: any share prints the rows behind it, and any
base under 30 is named in the subtitle. A base you cannot see is a base someone
chose not to show you.

**The chosen window.** Any range that starts at a trough shows growth; any range
that starts at a peak shows decline. If the user picks a start date, ask why that
one, and put the answer in the caveat. The window is a claim.

**The folded tail.** "Other" is a real category on the chart and a fiction in the
business. When it is large, look before you write: the first suspect is the chart's own
category cap folding a well-coded column, the second is a genuinely long tail, and only
the third is a column nobody maintains. They call for different sentences and the wrong
one is a false statement about someone's data. Check the category count in the subtitle
against the column's unique count in `--profile`, and raise `max_categories` or filter
rather than explaining a cap as a defect.

**The stamp the numbers do not support.** "Data as of 30 June" over a file where half
the value was last updated in March, or last reviewed three years ago, is the same lie as
a truncated axis and it is harder to see. Age is a property of each row, not of the
export, and it has to be weighted by size: two rows out of thirty-four can carry a
quarter of the total - the one pallet nobody recounted, the one project whose budget is
three years old, the one freezer box that was never re-weighed. This builder measures it
and leads the banner with it; your job is to not talk over it in the handover.

## Charts that inform a decision, versus charts that fill a page

The test is simple and worth asking out loud: **if this chart came out the opposite
way, what would you do differently?** If the answer is nothing, the chart is
decoration and it costs the reader attention that the other two charts needed.

This is why the builder caps charts at four and refuses to run without a stated
decision. The cap is not an aesthetic preference. Twelve charts is what a dashboard
becomes when nobody was willing to say what it was for, and it is exactly the wall of
rows the user was trying to escape, in a nicer typeface.

## The line between reading and asserting

Everything the script computes is a reading of the file. Everything a person writes
into the config is an assertion about the world. The footer says which is which,
and the discipline is worth keeping when you talk about the dashboard too:

- Reading: "Paid search is 19.8% of leads over 118 rows."
- Assertion: "Paid search is working."

The second may be true. It is not in the file, and a dashboard that presents it as
if it were is the reason people stop trusting dashboards. Put the reading on the
page. Let the person who owns the decision make the assertion, out loud, where it
can be argued with.

## Before you send it

- Open the file. Look at it. A reader decides whether to trust it long before they read it.
- Check one figure against something the user already knows. If the total does not
  match their expectation, the filter is wrong, not their memory.
- When they have no expectation - a first quarterly export, an inherited file, a
  manager three weeks into the job - total the hero column yourself in one line of pandas
  and compare it to the tile. "Rows read 34, rows used 30" is honest and nobody reads it
  as a warning. Your own arithmetic is the check that does not depend on them noticing.
- Confirm the as-of date with whoever produced the export. It is the field most often
  wrong, because the export tool stamps the download time rather than the data date.
- Check for identifiers. Customer, patient, participant or employee names, account
  numbers, email addresses and anything that resolves to one person. A dashboard is
  built to be forwarded, and it will
  be, to people who were never on the original distribution list.
- If the file is going anywhere you will not be in the room - a client, a leadership
  meeting, an all-hands, a regulator - read the banner aloud to whoever owns the number
  before it goes. They should hear the problems from you rather than find them in the
  room.

## Making it recur

The point of a config file is that next month is a re-run, not a rebuild. Keep the
config next to the export, change nothing but the input file, and the dashboard is
one command. Comparability across months is worth more than a better chart this
month: when the shape stays identical, the reader spends their attention on what
changed rather than on relearning the page.

If the layout has to change, change it deliberately and say so on the page, in
`notes`. A silent redesign between two monthly packs destroys the comparison the
reader was making without telling them it happened.
