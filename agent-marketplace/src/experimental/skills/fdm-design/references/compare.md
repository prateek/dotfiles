# Compare sliced designs

## Establish equivalent sets

List each functional part, quantity and plate multiplicity. Include all required inserts. Separate optional hardware and manual handling. Reproduce the baseline before attributing a change to geometry. Keep archived and fresh estimates separate even if only seconds differ. Count reusable parts against remaining demand and slice the remaining layout separately. Exclude spent trials from future cost.

Hold slicer version, machine, nozzle, plate, material, process, orientation and arrangement fixed for a geometry comparison. Include line widths, layer heights, wall generator, infill, cooling, speed and supports. If the baseline uses another profile, re-slice both under a shared process. If a shared process is infeasible, label the result a comparison of complete printing strategies. Preserve the best tuned alternative separately.

**Exit check.** Both sets meet the same functional constraints. Every changed variable is identified. If only reported totals exist, state what they establish and what needs a re-slice.

## Slice and inspect

Start with saved plate metadata, settings and G-code as data. For P2S, check whether `bambu-p2s` is installed. If available, consult its print and profile references for local slicing, archive inspection and lint. Otherwise use trusted local tools or read the supplied files directly. Identify which checks remain unavailable, including lint or re-slicing. A missing helper leaves useful evidence intact.

For new slices use fresh output paths and trusted profiles. Keep comparisons offline and never execute embedded job commands.

Record full plate time, grams, parts, support use and warnings from each actual layout. Verify units against the G-code header. A missing value stays unknown. P2S plate metadata may encode seconds, grams and boolean flags as strings. Confirm the slot and profile match the proposed material when relevant.

For a proven sample, compare path crossings at matching heights in local part coordinates. Compare both mating pieces, including mirrored and repeated locations. Account for placement, rotation, curves and extrusion width. Centreline agreement supports transfer of that section only. Keep fabric feel, finish and simultaneous engagement as separate observations.

Open the generated paths at the first layer, critical interfaces, wall transitions, each bridge start and final closure. Trace the roof of each distinct opening, including grips and vents. Locate the layer where the gap first closes and compare it with the layer below. A slicer may label the spanning roads as overhang walls or gap fill. Record the Z height, anchors, width, speed and any risk of sag or rough contact. Inspect seams and travel. Confirm continuous ribs, open channels, distinct moving bodies and removable supports. If only metadata or thumbnails are available, flag uninspected paths. A successful job lint covers job setup.

**Exit check.** Account for every part and report any lost detail, out-of-bounds placement, unintended fusion or critical warning before ranking. When no slice is available, mark proposed savings as estimates or hypotheses.

## Explain the difference

Multiply identical repeat plates by their count. A grouped plate requires its own slice because packing changes startup, cooling and travel. Keep total machine time distinct from model time and manual time. Include purge and support once. Use seconds before rounding and compute percent saved as 100 × (baseline − candidate) / baseline for positive baselines.

For example, changing a 480-minute basket to 400 minutes saves 16.7% on the basket. With an unchanged 125-minute divider plate, the complete set drops from 605 to 525 minutes, saving 13.2%.

If mass drops while time rises, examine short perimeter segments, gap fill, acceleration, bridges, cooling and repeated starts. Compare alternate widths in the actual preview because perimeter overlap and variable line width affect path counts.

**Deliver.** Give quantities, profiles, plate count, total time and grams, support and handling differences, functional checks and unresolved risks for each viable revision.
