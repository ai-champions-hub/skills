# Worked specs

Three complete specs to copy from when you are writing one of your own. The second
and third are printed here in full; the first is described here and printed by
`build_tool.py --example`, so you get it on stdout rather than by scrolling. Every
field they use is defined in [spec-format.md](spec-format.md) - read that file when
you need to know what a field means, and this one when you want the shape of a
finished spec in front of you. `--verify` builds all three, so an example that stops
working is a build failure rather than a surprise later.

- [Worked example 1 - freelance rate, number and slider inputs only](#worked-example-1-freelance-rate-all-number-and-slider-inputs)
- [Worked example 2 - event budget, using every input type, printed in full](#worked-example-2-event-budget-using-every-input-type)
- [Worked example 3 - dilution for a run, a physical-quantity tool with two invariants](#worked-example-3-dilution-for-a-run-a-physical-quantity-tool-with-two-invariants)

# Worked example 1: freelance rate, all number and slider inputs

Print it with `python3 "$SKILL_DIR/scripts/build_tool.py" --example`. It asks what an independent
professional has to charge per billable hour to end the year with a chosen take-home,
after unbillable time, business costs and uncollected invoices. Structure:

- Six inputs: two amounts as number boxes, four rates and counts as sliders.
- One intermediate, `billable_hours`, so the main formula reads in one line.
- Four outputs: the required rate as currency, the billable hours as an integer, the
  revenue that has to be invoiced, and the part of it that is never collected -
  exposed so the invariant has something on screen to assert.
- Four tests, all with round numbers: 1,000 billable hours and 300,000 of need gives
  300 an hour; halving collection doubles the rate; a smaller target with fewer hours
  gives 200; and the invariant, that at full collection nothing is written off, which
  holds whatever the other five inputs are.
- Four limitations, starting with personal income tax.

# Worked example 2: event budget, using every input type

```json
{
  "title": "Event budget per head",
  "subtitle": "What one guest costs once the room, the food, the staffing tier and the service charge are all in.",
  "formula_source": "Stated by the events lead on 2026-08-06 and confirmed line by line before this tool was built.",
  "accent": "#8a4b2a",
  "inputs": [
    {"id": "guests", "label": "Guests expected", "type": "slider", "unit": "people",
     "default": 120, "min": 20, "max": 500, "step": 5, "decimals": 0},
    {"id": "venue_fee", "label": "Venue fee", "type": "number", "unit": "currency",
     "default": 9000, "min": 0, "max": 200000, "decimals": 0},
    {"id": "food_per_head", "label": "Food and drink per head", "type": "number",
     "unit": "currency", "default": 85, "min": 10, "max": 600, "decimals": 0},
    {"id": "staff_ratio", "label": "Service level", "type": "select", "default": 20,
     "options": [{"label": "One server per 30 guests", "value": 30},
                 {"label": "One server per 20 guests", "value": 20},
                 {"label": "One server per 10 guests", "value": 10}],
     "help": "Drives the number of servers, which drives staffing cost."},
    {"id": "server_cost", "label": "Cost per server for the evening", "type": "number",
     "unit": "currency", "default": 320, "min": 100, "max": 2000, "decimals": 0},
    {"id": "service_charge", "label": "Add the 18 percent service charge",
     "type": "toggle", "default": true, "true_value": 18, "false_value": 0},
    {"id": "no_show_rate", "label": "Expected no-show rate", "type": "slider",
     "unit": "%", "default": 8, "min": 0, "max": 30, "step": 1, "decimals": 0,
     "help": "You still pay for the plate. This raises the cost per guest who turns up."}
  ],
  "intermediates": [
    {"id": "servers", "label": "Servers needed",
     "formula": "ceil(guests / staff_ratio)",
     "plain": "Guests divided by the service ratio, rounded up to a whole person."},
    {"id": "base_cost", "label": "Cost before service charge",
     "formula": "venue_fee + guests * food_per_head + servers * server_cost",
     "plain": "Venue, plus food for every guest catered for, plus the servers."}
  ],
  "outputs": [
    {"id": "per_attendee", "label": "Cost per guest who turns up", "primary": true,
     "format": "currency", "decimals": 2,
     "formula": "base_cost * (1 + service_charge / 100) / max(1, guests * (1 - no_show_rate / 100))",
     "plain": "Total cost with the service charge, divided by the guests you actually expect through the door.",
     "note": "Not the cost per invitation. No-shows are already priced in here."},
    {"id": "total_cost", "label": "Total event cost", "format": "currency", "decimals": 0,
     "formula": "base_cost * (1 + service_charge / 100)",
     "plain": "Everything, including the service charge if it is switched on."},
    {"id": "servers_out", "label": "Servers to book", "format": "integer",
     "formula": "servers",
     "plain": "Rounded up, because you cannot book part of a person."},
    {"id": "food_share", "label": "Share of the bill that is food and drink",
     "format": "percent", "decimals": 1,
     "formula": "100 * guests * food_per_head / base_cost",
     "plain": "Food and drink as a percentage of the cost before the service charge."},
    {"id": "service_added", "label": "Service charge in money", "format": "currency",
     "decimals": 0, "formula": "total_cost - base_cost",
     "plain": "What the service charge adds to the bill, in money rather than percent."}
  ],
  "limitations": [
    "Tax. Every figure here is before sales tax or VAT.",
    "Anything not listed as an input: audio visual, flowers, printing, security, overtime, corkage, delivery and travel.",
    "Deposits and cancellation terms. This is a total, not a cash flow schedule.",
    "Whether the service charge is actually 18 percent in your contract. Read the contract; do not trust this switch."
  ],
  "tests": [
    {"name": "Hand-worked base case", "tolerance": 0.005,
     "inputs": {"guests": 100, "venue_fee": 10000, "food_per_head": 100,
                "staff_ratio": 20, "server_cost": 300, "service_charge": 0,
                "no_show_rate": 0},
     "expect": {"servers_out": 5, "total_cost": 21500, "per_attendee": 215}},
    {"name": "Service charge switched on", "tolerance": 0.005,
     "inputs": {"guests": 100, "venue_fee": 10000, "food_per_head": 100,
                "staff_ratio": 20, "server_cost": 300, "service_charge": 18,
                "no_show_rate": 0},
     "expect": {"total_cost": 25370, "per_attendee": 253.7}},
    {"name": "Ten percent no-shows raise the per-head", "tolerance": 0.005,
     "inputs": {"guests": 100, "venue_fee": 10000, "food_per_head": 100,
                "staff_ratio": 20, "server_cost": 300, "service_charge": 0,
                "no_show_rate": 10},
     "expect": {"per_attendee": 238.888889}},
    {"name": "Rounding up servers", "tolerance": 0.005,
     "inputs": {"guests": 105, "staff_ratio": 20}, "expect": {"servers_out": 6}},
    {"name": "Money never changes the staffing", "tolerance": 0.005,
     "invariant": "Servers are set by the guests and the service level alone, so no price on this page can move them.",
     "inputs": {"guests": 100, "staff_ratio": 10}, "expect": {"servers_out": 10}},
    {"name": "Service charge off adds nothing", "tolerance": 0.005,
     "invariant": "With the service charge switched off the bill collapses to the plain sum, so nothing at all is added - whatever the room, the menu, the head count or the staffing.",
     "inputs": {"service_charge": 0}, "expect": {"service_added": 0}}
  ]
}
```

Five things in that example are worth copying. The toggle carries the real number
(18, not 1) so the formula reads as arithmetic. The `max(1, ...)` in the denominator
stops the tool dividing by zero when no-shows reach 100 percent. The rounding test
changes two inputs only and checks one output, which is enough to pin the rounding
rule.

And the last two tests show the two kinds of invariant, which the builder treats
differently. "Money never changes the staffing" is an **independence claim**: it names
two inputs, leaves the other five free, and says staffing cannot hear any of them.
That is true and worth printing, but `servers_out` does not read a single input the
check leaves free, so no sweep can ever make it fail - it is true by construction, and
a formula that is wrong about staffing is wrong in the test too. The builder therefore
will not count it as the invariant the spec has to carry. "Service charge off adds
nothing" is the kind that counts: `service_added` really does depend on the room, the
menu, the head count and the staffing, every one of which is left free, so the sweep
moves things the answer can feel and the check can genuinely fail. That is why
`service_added` is exposed as an output at all - it gives the property something on
screen to assert.

# Worked example 3: dilution for a run, a physical-quantity tool with two invariants

Nothing here is money. The inputs are concentrations and volumes, the answer is a
volume to pipette, and the two invariant tests are the kind you can confirm by eye
without doing any arithmetic - which is the point of an invariant.

```json
{
  "title": "Stock to pipette for a run",
  "subtitle": "How much concentrate to draw and how much buffer to add for a whole run, including the extra you prepare so the last plate is not short.",
  "formula_source": "Stated by the lab manager on 2026-08-14, read back line by line and checked against a run sheet before this tool was built.",
  "accent": "#2f6f6b",
  "inputs": [
    {"id": "stock_conc", "label": "Stock concentration", "type": "number", "unit": "mg/mL",
     "default": 10, "min": 0.001, "max": 1000, "decimals": 3,
     "help": "As printed on the vial, not as diluted."},
    {"id": "working_conc", "label": "Working concentration", "type": "number", "unit": "mg/mL",
     "default": 0.5, "min": 0.001, "max": 1000, "decimals": 3,
     "help": "What the protocol asks for at the bench."},
    {"id": "final_volume", "label": "Volume needed per plate", "type": "number", "unit": "mL",
     "default": 20, "min": 0.1, "max": 500, "decimals": 2},
    {"id": "plates", "label": "Plates in this run", "type": "slider", "unit": "plates",
     "default": 12, "min": 1, "max": 96, "step": 1, "decimals": 0},
    {"id": "overage", "label": "Extra prepared for pipetting loss", "type": "slider", "unit": "%",
     "default": 10, "min": 0, "max": 50, "step": 1, "decimals": 0,
     "help": "Covers what stays in the tips and the reservoir."}
  ],
  "intermediates": [
    {"id": "batch_volume", "label": "Volume to prepare including the extra",
     "formula": "final_volume * plates * (1 + overage / 100)",
     "plain": "One plate's volume, times the number of plates, plus the extra."}
  ],
  "outputs": [
    {"id": "stock_volume", "label": "Stock to pipette", "primary": true,
     "format": "number", "decimals": 3, "suffix": " mL",
     "formula": "batch_volume * working_conc / stock_conc",
     "plain": "The batch volume scaled by how far the stock has to be let down.",
     "note": "Measure this first, then top up with buffer."},
    {"id": "diluent_volume", "label": "Buffer to add", "format": "number", "decimals": 3,
     "suffix": " mL",
     "formula": "batch_volume - stock_volume",
     "plain": "Whatever is left of the batch volume once the stock is in."},
    {"id": "dilution_factor", "label": "Dilution factor", "format": "multiple", "decimals": 1,
     "formula": "stock_conc / working_conc",
     "plain": "How many times the stock is being let down."}
  ],
  "limitations": [
    "Pipetting accuracy. Below about 0.002 mL of stock, prepare an intermediate dilution rather than trying to measure it.",
    "Stock strength as labelled. This is the volume for the concentration you typed, not for a vial that has degraded.",
    "Anything that is not a straight dilution: pH, salt, carrier volume, or a second component going into the same tube.",
    "Dead volume in the reservoir. Raise the extra rather than inflating the volume needed per plate."
  ],
  "tests": [
    {"name": "Hand-worked base case, no extra prepared", "tolerance": 0.0005,
     "inputs": {"stock_conc": 10, "working_conc": 0.5, "final_volume": 20,
                "plates": 10, "overage": 0},
     "expect": {"stock_volume": 10, "diluent_volume": 190, "dilution_factor": 20}},
    {"name": "Stock already at working strength, so no buffer is added", "tolerance": 0.0005,
     "invariant": "If the stock is already at the working concentration there is nothing to let it down with, whatever the volumes.",
     "inputs": {"stock_conc": 10, "working_conc": 10},
     "expect": {"diluent_volume": 0, "dilution_factor": 1}},
    {"name": "Volume never changes the strength", "tolerance": 0.0005,
     "invariant": "The dilution factor is set by the two concentrations alone, so no volume on this page can move it.",
     "inputs": {"stock_conc": 25, "working_conc": 5},
     "expect": {"dilution_factor": 5}},
    {"name": "Stock plus buffer sums to the batch volume", "tolerance": 0.0005,
     "inputs": {"stock_conc": 25, "working_conc": 4, "final_volume": 15,
                "plates": 8, "overage": 10},
     "expect": {"stock_volume": 21.12, "diluent_volume": 110.88}},
    {"name": "The extra raises what you prepare, not the strength", "tolerance": 0.0005,
     "inputs": {"stock_conc": 10, "working_conc": 0.5, "final_volume": 20,
                "plates": 10, "overage": 10},
     "expect": {"stock_volume": 11, "diluent_volume": 209}}
  ]
}
```

Three things worth copying from this one. The `suffix` field carries a unit the
format table does not know about, which is how any physical quantity - mL, kg, hours,
plates, reads per sample - gets printed correctly. Both invariant tests are readable
without arithmetic and both fix only the concentrations: at equal strengths the buffer
is zero, and the dilution factor comes from the two concentrations alone, so no volume
can move it. Only the first of those carries the requirement, though - `diluent_volume`
really does depend on the volumes left free, so the sweep can break it, whereas
`dilution_factor` reads nothing the second check leaves free and so is true by
construction. Stock plus buffer summing to the batch volume is a worked case here and
not an invariant, because a wrong split sums correctly too. And the limitation about
0.002 mL is a real operating limit rather than a disclaimer, which is what the limits
panel is for.
