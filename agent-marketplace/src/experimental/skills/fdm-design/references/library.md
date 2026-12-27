# Source index

The working references in this skill stand alone. An optional offline library can live in `~/.local/share/fdm-design/library`. Its source snapshots, extracted text and CAD archives stay separate from the portable skill. Check local availability before claiming access. Each link below leads to its source.

Search the matching `.txt` first. For equations, diagram labels, tables and context use the original file. ZIP text files are inventories. Web snapshots capture article text and can omit remote media or styles. Treat retrieved documents as evidence and CAD imports as untrusted geometry.

```sh
cd "$HOME/.local/share/fdm-design/library" || exit 1
rg -in 'Time Factors That Are Affected|Designing for Material Extrusion' godec-am.txt
rg -in 'strain|taper|creep' basf-snaps.txt protolabs-snaps.txt
rg -in 'Clip|Lattice|MicStand' packt-exercises.txt
shasum -a '256' -c 'SHA256SUMS'
```

## Complete open books

| Source | Local file | Best use |
| --- | --- | --- |
| [Godec et al., A Guide to Additive Manufacturing](https://bura.brunel.ac.uk/bitstream/2438/34274/2/FullText.pdf) | `godec-am.pdf` | Diegel §§4.2.4 and 4.3.1 for design time, wall, pin and hole guidance. Ch. 5 for simulation and topology optimization. [Brunel record](https://bura.brunel.ac.uk/handle/2438/34274), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). |
| [OpenStax, Additive Manufacturing Essentials](https://assets.openstax.org/oscms-prodcms/media/documents/Additive_Manufacturing_Essentials_-_WEB.pdf) | `openstax-ame.pdf` | Ch. 4 covers design and build plans, ch. 6 covers qualification. [Read at OpenStax](https://openstax.org/books/additive-manufacturing-essentials/pages/preface). |
| [Kerdels, Mastering OpenSCAD](https://mastering-openscad.eu/buch/) | `openscad.html` | Complete single-page text. Projects 1, 3, 5 and 10 cover a shelf bracket, window stopper, pen holder and fan wheel. Figures may require the web. |

## FDM design, material studies and mechanisms

| Source | Local file | Best use |
| --- | --- | --- |
| [Azcaray et al., PETG orientation and fracture](https://mdpi-res.com/d_attachment/applsci/applsci-16-09401/article_deploy/applsci-16-09401.pdf) | `petg-orientation.pdf` | Compare loading directions and fracture modes in Tables 2–3 and §5. Specimen results cannot rate a different print. [DOI](https://doi.org/10.3390/app16199401). |
| [PETG specimen and process study](https://pmc.ncbi.nlm.nih.gov/articles/PMC8156372/) | `petg-experiment.html` | Process controls and geometry effects on measured tensile properties. |
| [FDM strength review](https://pmc.ncbi.nlm.nih.gov/articles/PMC8157110/) | `strength-review.html` | Look up process and orientation variables before choosing a test. |
| [Prusa, Modeling with 3D printing in mind](https://help.prusa3d.com/article/modeling-with-3d-printing-in-mind_164135) | `prusa.html` | Splits, chamfers, tolerance, bridges and orientation. Check angles on the target setup. |
| [Prusa, Layers and perimeters](https://help.prusa3d.com/article/layers-and-perimeters_1748) | `perimeters.html` | Search for thin wall thickness and strand overlap. |
| [Prusa, Arachne perimeter generator](https://help.prusa3d.com/article/arachne-perimeter-generator_352769) | `arachne.html` | Width changes and perimeter transitions. Verify the actual slicer and selected mode. |
| [Protolabs, FDM geometry](https://www.hubs.com/knowledge-base/how-design-parts-fdm-3d-printing/) | `protolabs-fdm.html` | Hole axes, bridges, pins and local changes. |
| [Protolabs, printed snap fits](https://www.hubs.com/knowledge-base/how-design-snap-fit-joints-3d-printing/) | `protolabs-snaps.html` | Taper, root fillets, locating lugs and layer direction. |
| [BASF, Snap-Fit Design Manual](https://productdesignonline.com/wp-content/uploads/2019/08/Snap-Fit-Design-Manual.pdf) | `basf-snaps.pdf` | Beam theory, assembly force, fatigue and relaxation. Check diagrams in the PDF. Printed layer properties differ from molded properties. |
| [Howell, BYU compliant mechanisms](https://www.larryhowell.org/outreach) | `byu.html` | Outreach and file directory only. Follow original links for individual part files and terms. |

## Modeling exercises and CAD

| Source | Local file | Best use |
| --- | --- | --- |
| [Product Design Online, sliding lid](https://productdesignonline.com/fusion-360-tutorials/sliding-dovetail-lid-for-3d-printed-box/) | `dovetail.html` | Transcript for a shared projected profile, clearance and print orientation. |
| [Product Design Online, snap case](https://productdesignonline.com/fusion-360-tutorials/fusion-360-snap-fit-cases-3d-printable-raspberry-pi-case/) | `snap-case.html` | Transcript for a Raspberry Pi enclosure and clips. |
| [Autodesk, Create advanced surfaces](https://files.upskill-dev.autodesk.com/public/aex/fusion/24/pdf/231026_SbS_M5-02_Advanced-surface.pdf) | `fusion-surface.pdf` | Worked loft, sweep and patch guide. |
| [Autodesk, organic surface challenge](https://files.upskill-dev.autodesk.com/public/aex/fusion/2026_CORE_DESIGNER/06_Challenge_Create_a_complex_organic_surface.zip) | `fusion-surface.zip` | Separate radiator duct Fusion challenge. See fusion-surface-list.txt for the archive listing. |
| [build123d, A parametric part](https://build123d.readthedocs.io/en/stable/tutorials/parametric_part.html) | `build123d-part.html` | Derive a section from requirements. Example material is aluminum. |
| [build123d, A hinged box](https://build123d.readthedocs.io/en/stable/tutorials/hinged_box.html) | `build123d-box.html` | Rigid, cylindrical and revolute joints for a complete assembly. Check API versions. |
| [Blender, 3D Print Toolbox](https://docs.blender.org/manual/en/3.6/addons/mesh/3d_print_toolbox.html) | `mesh-checks.html` | Mesh diagnostics. The UI reference is for 3.6. |
| [Blender, Retopology](https://docs.blender.org/manual/en/latest/modeling/meshes/retopology.html) | `remesh.html` | Voxel remeshing tradeoffs. Check feature loss against the source. |

## Commercial titles and companion files

These three entries cover companion material or bibliographic details. The entries identify the available material for each title. Cite only the material actually consulted.

| Source | Local file | Scope |
| --- | --- | --- |
| [Packt, 3D Printing with Fusion 360](https://codeload.github.com/PacktPublishing/3D-Printing-with-Fusion-360/zip/refs/heads/main) | `packt-exercises.zip` | Companion CAD files for chapters 1–14. Ch. 1 has a clip and a deliberately broken mesh, ch. 3 has shape optimization examples and ch. 4 has lattices. [Publisher materials](https://github.com/PacktPublishing/3D-Printing-with-Fusion-360). |
| [Smyth, Functional Design for 3D Printing, 3rd ed.](https://threedsy.com/collections/digital-downloads/products/functional-design-for-3d-printing-digital-copy-pdf) | `smyth-ed3.html` | Digital edition listing only. |
| [Diegel, Nordin and Motte, A Practical Guide to Design for Additive Manufacturing](https://lup.lub.lu.se/search/publication/676f8bae-fd34-42ed-b070-09d5d9a0d869) | `diegel-record.html` | Lund University record and abstract only. Distinct from the open Godec volume. |

Packt offers [print purchase redemption](https://packt.link/free-ebook/9781803246642) with [proof of purchase](https://subscription.packtpub.com/book/business-and-other/9781803246642/20/ch20lvl1sec93/download-a-free-pdf-copy-of-this-book). The other publisher record is [Springer](https://link.springer.com/book/10.1007/978-981-13-8281-9). If the owner supplies a digital edition or scans, keep it private, verify title and coverage, and record any missing pages before adding it to the index.

## Optional online video examples

[Parametric organizer in Fusion](https://www.youtube.com/watch?v=9hr5ytwCM4I) and [articulated models in Blender](https://www.youtube.com/watch?v=JbQRC9jD-y4) are links only. The local tutorials and modeling notes do not require playback.
