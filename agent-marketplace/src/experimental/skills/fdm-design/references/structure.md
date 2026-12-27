# Structural assessment

## Pick the evidence

| Decision | Start with | Escalate when |
| --- | --- | --- |
| Does a panel feel too flexible? | Compare span, bending depth and supports. Define a measurable deflection against a reference part. | Interacting walls, cutouts or several load paths could reverse the ranking. |
| Could a grip or clip crack? | Inspect root radii, seam, layer direction, net section and imposed travel. | A localized stress or strain comparison would change the geometry. |
| Will a stack settle or a latch last? | Identify bearing areas, duration, temperature and cycles. Plan a representative hold or cycle test. | Measured time-dependent or cyclic data exist for the intended conditions. |

For a simple fit issue, check the printed interface first. For a costly structural choice, use finite element analysis (FEA) to rank alternatives if its outcome could change the next prototype. If a solver or inputs are missing, give a bounded estimate or a test plan and identify the missing evidence.

## Set up a comparison

1. **Quantity.** Choose one observable per decision, such as centre sag relative to supports, change in distance between two wall marks, or strain near a grip root. Record the measurement locations, units, load and acceptance criterion before comparing. If payload is unknown, compare displacement per unit force within a linear regime and state the missing payload.
2. **Loads.** Draw the force path for each use. For carrying, distribute contents over their actual contact area and support through the grip patches. For floor bending, reproduce the actual bearing surfaces. For stacking, transfer upper mass through the seat. Model squeeze separately. Use symmetry only when geometry, material directions, loads, supports and likely contact state share every symmetry plane. For a symmetry model, reconstruct each real contact from its contributing patches. Report force per side and the relative movement between sides. Opposing forces cancel in the net balance. Include self-weight if masses differ. Check reaction forces and moments against applied loads and verify the deformed shape moves plausibly.
3. **Printed section.** Read a slice at the section of interest. Record skin thickness, perimeter paths, infill topology and layer direction. Model a sparse panel with skins and a justified effective core or bound its stiffness. Infill percentage alone gives neither a modulus nor a solid thickness. Use directional printed data where available. Name the source and direction of each modulus. Flag assumed values and transfers between materials in the result, then vary them.
4. **Resolution.** For thin walls start with shells where they represent bending and thickness adequately. Use a local solid model for thick transitions or contact near a grip. Start with linear statics for small displacements and stable contacts. If deflection changes the load path, contact opens, or a wall buckles, restrict the conclusion and consider nonlinear analysis or a prototype.
5. **Verification.** Compare a simple case with a hand calculation. Refine the mesh around features that control the decision. Record the chosen quantity for each mesh, its change, and the difference between designs. A stable displacement can coexist with a rising peak at a point load, sharp corner or restraint. Check load patches and actual radii, then compare a resolved region at a fixed physical location. A single peak cannot establish crack initiation.
6. **Sensitivity.** Vary credible grip locations, support compliance, effective properties and load distribution consistently across designs. If the ranking changes or the numerical uncertainty could erase the benefit, report an unresolved choice. Select a measurement that distinguishes the alternatives.

## Check contact before accepting equilibrium

An unbonded seat can push but cannot pull. With compression positive, check each bearing for nonnegative normal reaction, no penetration beyond numerical tolerance and zero reaction across an open gap. Check that tangential reactions respect the assumed friction and allow slip. A tied edge can hide lift-off even when forces and moments balance.

Release tensile restraints, restore contact where surfaces would penetrate and solve again with unilateral contact until active patches and gaps agree. If no admissible support set balances the load, investigate tipping or a missing restraint. With uncertain contact, bound plausible cases or leave the ranking open.

## Compare crack risk at the failure site

Name the mechanism, local axes relative to layers and roads, surface and component first. For layer separation examine tensile traction normal to the interface and relevant interlayer shear. For a road breaking at a notch examine tensile stress or strain along it. A shell face bending stress does not measure through-thickness traction. Use a resolved local model or representative test if the needed component is missing.

Compare the same physical patch on the same face under matched loads. Sample at fixed locations or weight by physical area so local refinement cannot dominate an element-count percentile. Refine both designs and compare the local difference with mesh and material sensitivity. Report opposing local and global trends separately. Lower deflection or a converged global von Mises peak cannot establish a crack ranking.

Label indirect metrics as proxies. An allowable requires evidence for the relevant failure mode from printed specimens matching material, orientation, process, conditioning and service conditions. Without it, report relative demand and a validation test, leaving strength unqualified.

## Challenge a reinforcement

Compare actual perimeter counts and core paths across the changed section. A wider rib can move the same walls apart and add mostly sparse fill. Check the mass increment against the added CAD volume at solid density. For bending along the rib, compare the solid-web prediction with one that credits only the continuous walls and skins. State the bending axis. Wall spacing itself can matter about the other axis. If the apparent gain disappears, try shortening the unsupported span and repeat the slice and analysis.

Compare the change between designs at each mesh size with the change under alternate supports and material assumptions. A uniform modulus change in a force-controlled linear model with unchanged contacts rescales displacement. Vary upright sections relative to bed-parallel sections to probe print direction. This proxy leaves interlayer failure unresolved.

## Validate the decision

Record a prediction before testing. Under separate print authorization, use representative filament, print direction and settings. A small sample can expose a weak root, rough seam or binding joint. Validate global flex on the full span. Compare prediction and observation at the same marks under the same support conditions. If a result was used to fit the model, reserve a second load or geometry for validation.

For a container, record unloaded dimensions, loaded sag and width, then inspect grip roots and openings after repeated handling. For stacking, track seat contact and corner heights under sustained load and after unloading. Record duration, temperature, residual change and any cracking, whitening, binding or permanent set. Distinguish immediate stiffness, fracture, creep, impact and fatigue. A short elastic study supports only the quantities and load cases it represents.

Report the ranking, measured or assumed inputs, checks that could overturn it and next physical test. Use project-specific feel targets. Reserve load ratings and compliance claims for evidence covering those claims.

## References by question

- **Model credibility** — [ASME V&V 10](https://www.asme.org/codes-standards/find-codes-standards/standard-for-verification-and-validation-in-computational-solid-mechanics/2019), [mesh convergence](https://doc.comsol.com/6.3/doc/com.comsol.help.comsol/comsol_ref_modeling.19.043.html) and [stress singularities](https://www.comsol.com/blogs/singularities-in-finite-element-models-dealing-with-red-spots).
- **Material inputs** — [Bambu PETG Basic data](https://store.bblcdn.com/s7/default/696ec1d873084d049c735f3defc4610c/Bambu_PETG_Basic_Technical_Data_Sheet.pdf) distinguish in-plane and through-layer behavior. Check the actual grade, conditioning and test method before transferring values.
- **Test design** — [ASTM D790](https://store.astm.org/d0790-25.html) covers flexure, [ASTM D2990](https://store.astm.org/standards/d2990) covers creep, and [ISO 18616-2](https://www.iso.org/standard/63025.html) concerns reusable distribution boxes. Their scopes inform test selection. A household prototype check has its own criteria.
