---
name: fdm-design
description: Design and evaluate functional FDM prints. Use for parametric CAD, printable surfaces, binding assemblies, mechanisms, nesting, flex, cracking, FEA and reducing supports, time or filament through geometry. Route P2S operation to bambu-p2s.
---

# Functional FDM design

## 1. Define the decision

Identify what changes the choice and what must stay fixed. For an existing design preserve the original. Record only the relevant dimensions, quantities, interfaces, visual constraints, load cases and process settings. Distinguish measurements from assumptions. For advice, answer from the available evidence. For a redesign, keep uncertain dimensions editable.

## 2. Choose the smallest decisive check

When files are available, run the checks and keep reproducible evidence. For a revised assembly combine geometry, interfaces and slice comparison. Add structural assessment when stiffness or strength matters.

- **Shape, load path or printability** — [Geometry](references/geometry.md) covers parametric families, shell details, reinforcement, overhangs and mesh exports.
- **Fit or motion** — [Interfaces](references/interfaces.md) covers binding, slides, fasteners, snaps and flexures. Check a changed fit on a representative joint before a full reprint. The [XY gauge](assets/slide-fit.scad) samples straight planar gaps.
- **Flex, cracking, sustained loads or FEA** — [Structural assessment](references/structure.md) distinguishes hand estimates, comparative simulation and prototype tests.
- **Print time, material or support** — [Slice comparison](references/compare.md) checks equivalent complete sets and separates geometry changes from process changes.
- **Sources or worked CAD examples** — [Library](references/library.md) locates offline texts, models and original sources.

## 3. Verify and deliver

For a model, return the editable source and requested exports. Account for each protected constraint on the exported revision. For comparisons, identify the exact body, mating revision, material and plate behind each result. Report full sets and remaining work separately. Preserve successful interfaces until evidence locates a problem.

Lead with the decision. Label CAD measurements, slicer estimates, simulation predictions and physical observations separately. Where evidence stops, name the smallest test that would settle the question. Hand off an explicitly authorized P2S print to `bambu-p2s` for current preflight and dispatch.
