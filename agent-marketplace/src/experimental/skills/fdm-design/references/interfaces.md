# Fits and mechanisms

## Define the fit explicitly

State the motion, insertion direction, retention, play, contact length, service cycles, removal access and whether either part must deform. Draw the closed state and the worst section along the entire insertion or swept path. Use an independent datum for location so that the fastener carries only its intended load.

For a symmetrical slot and tongue, slot width = tongue width + 2 × per-side clearance. Diametral gap similarly equals twice radial clearance. A gap on a single face is applied once. A bilateral manufacturing tolerance is variation about the nominal dimension. Keep these quantities distinct.

Example in mm. A 3.00 tongue and 3.40 slot have a nominal 0.20 gap per side. If the printed tongue can grow by 0.12 and the slot can shrink by 0.15, the minimum total gap is 3.40 − 0.15 − 3.00 − 0.12 = 0.13 before bow or tilt. This assumes those bounds cover the whole width of each part. With two rails also check their relative spacing and parallelism. For dovetails, an offset normal to the sloping face differs from an equal horizontal offset.

## Check an assembly

Separate clearance across each tongue from clearance between opposing stops. Subtract inward bow on **both** sides from the available span. A loose tongue can still jam between stops.

For straight insertion, sweep the moving solid from entry to seat at every allowed position. A conservative prism enclosing its projection over the stroke can prove clearance. If the prism collides, check the actual sweep. Record the limits of discrete samples. Verify adjacent parts together. For nesting, seat the next body with inserts installed, then move it slightly past the seat to confirm which surface stops it. Check protected surfaces by section or geometric difference, since equal bounding boxes can hide changes.

## Pick the smallest representative test

For a binding part, locate the contact on the existing print first. Compare the first layers to higher sections. Bed-edge flare points to a local lead-in or first-layer compensation. Increasing resistance along the stroke suggests taper, bow or misalignment. Verify the local fix on a cropped pair at production orientation and settings, then check full travel because a short sample misses cumulative error.

For an ordinary XY sliding fit, [slide-fit.scad](../assets/slide-fit.scad) makes a comb and loose key. From the skill directory, render into a new scratch folder. The example uses OpenSCAD.

```sh
outdir=$(mktemp -d)
openscad --hardwarnings -o "$outdir/fit.stl" 'assets/slide-fit.scad'
openscad --hardwarnings -D 'key=1.6' -D 'clearances=[0.10,0.15,0.20]' -o "$outdir/thin.stl" 'assets/slide-fit.scad'
```

One, two and three through-holes mark the slots in array order. Keep both bottom faces on a flat surface. From the exported layout, turn the loose key 180° in the plane of the bed and slide the narrow end into the open edge of the comb. Default 3.00 mm stem and 3.20, 3.40, 3.60 mm slots test 0.10, 0.20 and 0.30 mm per side. These are experiments. Choose values around the specific process's expected fit. The 1.6 mm example produces 1.80, 1.90 and 2.00 mm slots. Set `part="comb"` or `part="key"` to export separately for different materials. Verify the sliced key and all three slot mouths remain intact.

For a Z gap, long rail, dovetail or curved track, crop or regenerate the **actual** mating section. Preserve wall stiffness, bottom layers, lead-ins, surface orientation, seams and supporting geometry. A bridged ceiling needs a representative bridge.

After cooling, measure at several heights. Record travel, wobble, insertion effort, release and repeated-cycle behavior. Retain the measured window by printer, nozzle, process, material and orientation. Check a full-length interface at every intended position before committing a batch.

## Flexible and moving features

- **Snap hook.** Identify the deflection necessary to clear the ramp and the relief available behind the arm. For a long uniform rectangular cantilever at small tip displacement δ, root surface strain is roughly 1.5·t·δ/L². Double the free length at the same thickness and deflection to quarter this ideal strain. Short arms, fillets, taper, large rotations and anisotropic printing need separate checks. Smooth the root, consider a longer or tapered arm and a positive travel stop. Put sustained shear on a seat or lug and allow the arm to relax after engagement.
- **Flexure.** Work backward from the required trajectory, elastic range and cycle count. Check both directions of travel, strain at roots, creep at rest and clearance at full stroke. Compare a replaceable hinge when fatigue or failure matters. Use molded-plastic manuals for geometry and equations only. Test printed material in the actual orientation.
- **Pins and screws.** Use a shoulder, boss or captured nut so clamp forces enter a broad region. Check tool access, radial wall material after slicing, drill allowance and pull-out direction. Size inserts from the chosen manufacturer's drawing and test a printed boss. Check that the screw cannot bottom out prematurely.
- **Print-in-place joints.** Separate radial clearance, axial end play and the gap under bridges. Step through layers for shared extrusion, accidental supports, trapped material, seam blobs and sag. Test one joint through its full sweep before replicating it in a chain. For a multi-part assembly, include pin insertion and service access in the swept volume.
