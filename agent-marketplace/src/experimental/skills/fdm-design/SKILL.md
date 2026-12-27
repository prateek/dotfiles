---
name: fdm-design
description: Designs and evaluates functional FDM 3D prints. Covers printable geometry, fit and motion, nesting, stress, deflection, cracking and finite element analysis of printed parts, plus geometry changes to cut supports, time or filament.
---

# Functional FDM design

## 1. Define the decision

Identify what changes the choice and what must stay fixed. For an existing design preserve the original. Record only the relevant dimensions, quantities, interfaces, visual constraints, load cases and process settings. Distinguish measurements from assumptions. For advice, use only the evidence needed to answer. An attachment alone calls for neither a full analysis nor a print. For a redesign, keep uncertain dimensions editable.

## 2. Choose the smallest decisive check

For requested verification, run the relevant offline checks and keep reproducible evidence. For a revised assembly combine geometry, interfaces and slice comparison. Add structural assessment when stiffness or strength matters.

- **Shape, load path or printability** — [Geometry](references/geometry.md) covers parametric families, shell details, reinforcement, overhangs and mesh exports.
- **Fit or motion** — [Interfaces](references/interfaces.md) covers binding, slides, fasteners, snaps and flexures. Recommend testing a changed fit on a representative joint before a full reprint. The [XY gauge](assets/slide-fit.scad) samples straight planar gaps.
- **Flex, cracking, sustained loads or FEA** — [Structural assessment](references/structure.md) checks contact, symmetry and failure-specific evidence before ranking designs.
- **Print time, material or support** — [Slice comparison](references/compare.md) checks equivalent complete sets and separates geometry changes from process changes.
- **Sources or worked CAD examples** — [Library](references/library.md) locates offline texts, models and original sources.

## 3. Verify and deliver

For a model, return the editable source and requested exports. Account for each protected constraint on the exported revision. For comparisons, identify the exact body, mating revision, material and plate behind each result. Report full sets and remaining work separately. Preserve successful interfaces until evidence locates a problem.

Lead with the decision. Label CAD measurements, slicer estimates, simulation predictions and physical observations separately. Where evidence stops, name the smallest test that would settle the question. Recommend physical tests separately. For explicitly authorized P2S operation, check whether `bambu-p2s` is available for current preflight and handoff. If absent, stop before device access and report the missing prerequisite. Offline comparisons can proceed.
