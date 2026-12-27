# Geometry and loads

## Keep the design editable

Start from the user's native model or generator. Give each physical dimension one owner. Use a fixed origin, a mating plane and symmetry axes as datums. Derive mating geometry from a common profile with a named offset. In history-based CAD keep sketches constrained and reference stable planes. In build123d select features by geometry and location, verify the count, then apply finishing operations. In OpenSCAD construct the cross-section first and extrude it where possible. Extend cutting tools beyond the stock to avoid coincident surfaces. Keep that numerical overlap separate from fit clearance.

Test minimum, nominal and maximum sizes. Exercise special counts such as zero or one divider if allowed. Check remaining material at the smallest section, collisions after patterns, fillet failures, end clearances and shell offsets. A changed dimension should propagate to all interfaces without rescaling intentional gaps.

For an organizer of clear inside width W, n equal dividers of thickness t give (W − n·t)/(n + 1) clear width per bay **only** when nothing else intrudes. Subtract actual projections first, or measure usable sections directly at the floor, mid-height and rim. Draft, corner radii, rail protrusions and the insertion path may govern.

## Design around the force path

1. Sketch what carries the load and where the reaction enters. A carried basket loads the bottom, transfers shear through the walls and concentrates tension near the handle ends. A hand squeezing a wall tests panel stiffness. Treat these as separate cases.
2. Mark likely failure modes. Consider rim spread, wall bowing, bottom sag, interlayer peeling, crack initiation at internal corners, and creep under sustained load. Keep continuous load paths around openings. A stiff panel can still fail abruptly at a notch.
3. Compare a targeted change against uniform thickening. A return lip can stiffen a free edge, a bead or rib can shorten a flexible span, a tapered gusset can spread a concentrated load. Round the root and ease out the reinforcement. Avoid an abrupt termination next to a hole. Check that a lip can print from below and does not block nesting.
4. Orient the principal tensile path in continuous deposited roads where practical. Check secondary load cases and seams. A flat printed clip may have favorable root orientation but lose hole accuracy or require support. Re-evaluate both.
5. For structural screening, a solid, rectangular, slender cantilever in small-deflection elastic bending has I = b·h³/12 and tip deflection F·L³/(3·E·I). Here h is depth along bending displacement. At equal width and span a 20% depth increase gives about 1.73× section inertia at 1.20× area. Treat this as a direction for design. Sparse interiors, curved shells, layer interfaces, joints and creep change the result. Use section cuts, actual paths, appropriate test data and representative load tests before making claims.

For topology or shape optimization, preserve load introduction regions, fastener seats, keep-outs and interfaces. Model plausible constraints and load cases. Rebuild noisy results using printable features, then re-evaluate the reconstructed part. A lighter shape with many small islands may take longer to print.

## Connect shape to toolpaths

| Observation in the slice | Change to try | Check before accepting |
| --- | --- | --- |
| Thin web disappears or flips between wall counts | Sweep thickness around the observed transition, inspect variable-width paths separately | Continuous paths through roots, corners and changes in section |
| Rails repeat short starts on most layers | Merge a rail into the wall profile, try an open groove or short locating pads | Engagement at both ends, bowing, rattle, anti-lift, access, and unsupported starts of upper pads |
| Large horizontal shelf needs support | Change the underside to a rising chamfer or arch, split at an existing seam, or reorient | Contact surface, bridging direction, assembly cost and visible seam |
| Many decorative perforations | Compare a plain wall, fewer larger openings or shallow flutes | Added perimeter length, closed tops, seam count, crack paths and visual fidelity |
| Floor dominates the estimate | Compare underside ribs or a shallow profile where allowed | First-layer contact, exposed bridges, warping, flat underside and interior cleaning |

Angle conventions differ. For a straight overhang at angle θ **above horizontal**, horizontal step per layer is layer height / tan(θ). Compare that step with the previous path's actual support. Cooling, speed and local curvature change success. For a bridge check both anchors and strand direction. Avoid inaccessible supports in enclosed channels.

## Curved bodies and meshes

Use matched section landmarks and intersecting guide rails for lofts. Check for twist, pinching and reflections along joins. Choose tangent continuity for a smooth join and curvature continuity where highlight flow matters. Patch and stitch, confirm closure, then check the offset shell at tight radii. On a sculpted mesh preserve mating surfaces separately through remeshing. Recut precision bores and slides after shaping.

Compare exported dimensions to the source. Inspect non-manifold edges, intersections, inverted normals, zero-thickness contacts, stray shells and unexpected repairs. Verify that intentionally separate moving parts remain separate. Select mesh chord error comfortably below the smallest relevant clearance and inspect round holes for faceting. Check section cuts around load-bearing blends and the leading edges of channels.

## Example of an exterior constraint

For a vented container with a fixed silhouette, section the grip ends, guides and base. Compare an internal rim return and tapered webs against a thicker wall. Verify the original exterior, usable volume, guide travel and stack seating on each exported revision. Reject a stiffener that obstructs a mating part.
