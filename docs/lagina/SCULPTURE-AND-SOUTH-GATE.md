# Sculpture refinement and the south gateway

This pass develops the approved early Imperial sanctuary. It adds an accessible
south propylon and a ninth guided stop, and refines the existing sculptural art.
It does not complete the remaining landscape, character or atmosphere roadmap.

## South gateway: evidence and interpretation

The source is Aytekin Büyüközer, *The South Propylon to the Sanctuary of Hecate at
Lagina*, Cedrus III (2015), 67–87, DOI 10.13113/CEDRUS.2015011396.
[Published study](https://dergipark.org.tr/en/download/article-file/929075).
Relevant pages were read and rendered for visual review: PDF pages 2–3 and 6–7
(printed pp. 68–69 and 72–73), including the sanctuary plan, porch plan and front
and side reconstruction drawings. Dimensions were checked against pp. 70, 75–77.

| Feature | Implementation and status |
| --- | --- |
| Location and date | A distinct Augustan gateway through the rear of the south stoa. Its local placement at [92.8, -25] is an approximate plan alignment, not survey coordinates. |
| Stylobate | Published 6.14 × 3.47 m footprint. |
| Columns | Three Doric columns directly on the stylobate; no bases. Lower diameter 71.5 cm, 2.60 m axial spacing. Smooth lower shaft to approximately 1.73 m, Ionic-style fluting above. |
| Proposed height | The study reconstructs 5.23 m including the capital and 1.275 m entablature. These are scholarly proposals: the capital and upper drum were not recovered. |
| Upper work | Two architrave fasciae, 41 cm architrave, 44 cm triglyph/metope course, Ionic dentils and lion-head sima spouts. Plain pediment and tiled roof follow the illustrated proposal; fine profiles are artistic. |
| Entry | Two actual openings through the stoa wall and two steps at the threshold. Three western and seven eastern side steps; no front staircase. |
| Terrain | Porch at -0.26 m relative to the existing court and threshold at +0.30 m. Risers of 28 cm, treads of 42 cm and a graded exterior are working choices, not measured levels. The original flat ground is cut here, so it cannot bury the stairs. |

The stoa colonnade continues behind the gateway. The two openings are removed
from the wall collision, and the carved columns use separate simple collision.
The ninth destination lies on the porch behind the middle column. Press **9** or
say **“Take me to the south gateway.”** In Italian: **“Portami alla porta sud.”**
The additional **C** inspection view shows the facade and lateral stairs.

Thaleia visits this stop before the east and north stoas. Both English and Italian
introductions describe its architecture and arrivals. Shared source notes support
the other configured languages. A question remains a question; it does not
change the pending destination or complete an interrupted introduction.

## Sculpture

- Corinthian capitals have closed, deeply lobed acanthus leaves with central
  ribs, secondary channels, recurved tips, cauliculi and supporting calyx leaves.
  These are editable sculptural interpretations rather than recovered profiles.
- The lion-head spout uses a newly generated classical carving design, converted
  to a shallow closed mesh with a real drain aperture. Its selected reference,
  exact prompt, model revision, hashes and depth field are in
  `ArtSource/LaginaOrnament`. The built-in image generation tool was used, with
  no museum image supplied as an input. The documented architectural motif
  supports a lion spout; this particular face and mane are conjectural.
- All 26 restored outer frieze sections retain their approved composition and
  placement. A bounded multiscale pass refines folds and contour sampling.
  Adaptive triangulation retains curvature while removing excess flat-surface
  geometry, producing fewer triangles than the earlier regular grid. Original
  depths remain available. This is a modest surface improvement;
  it does not replace specialist anatomical sculpting of faces and hands.
- All ornaments render with the world's marble shader and dynamic lighting.
  The reference images are not pasted onto the architecture.
- The earlier fragment-based frieze remains accessible with
  `-LaginaFriezeEvidence`; the two altar reliefs remain unchanged.

Reproduction: run `Scripts/refine_lagina_reliefs.py` in the existing research
environment to refresh the refined frieze depths; run
`Scripts/prepare_lagina_ornament.py` for the selected lion design; then rebuild
and import with `build-lagina-art.sh`. Both recipes use local data and the
previously cached depth model. Provenance hashes detect stale depth inputs.
`Scripts/render_lagina_sculpture.py` and `Scripts/render_lagina_restoration.py`
render the actual meshes for review.

## Validation

- Native Apple Silicon Development build: passed, including the wider south
  gateway inspection camera.
- Python tour, language and response tests: **94 passed**. This includes the new
  English/Italian destination and retaining the pending stop during questions.
- Five native automation checks passed in the final restored sanctuary:
  architecture circulation, friezes, camera/movement, voice parsing and the
  complete nine-stop tour. The earlier evidence-mode run also passed.
  Circulation includes 17 checkpoints through both gateway doors and up/down
  both side stairways. All nine destinations are reachable by the navigation
  system; the guide and visitor completed the full route.
- Mesh audit: all 26 revised relief surfaces contain finite coordinates. Their
  base triangle count fell from 9,796,784 to 7,477,290 (**23.7% fewer**).
- All 29 selected assets imported successfully, including four distance levels
  of detail. The final frieze check confirms 26 distinct restored scenes,
  continuous coverage around all four temple faces, and the two retained altar
  panels. Tiny-UV tangent warnings appeared during import; the world-space
  marble material does not use the mesh tangent basis.
- Visual review of the native gateway, capitals and the actual rendered lion
  and frieze meshes is complete. Review images are
  `sculpture-refined-capital.png`, `sculpture-refined-lion.png`,
  `frieze-restoration-meshes.png` and `frieze-restoration-all.png` in this folder.
- Final Mac viewport review confirmed the whole south gateway and continuous
  restored temple frieze. The voice server was restarted with the nine-stop
  catalogue; Unreal connected, AssemblyAI opened its session, and Apple's
  microphone voice processing reported echo cancellation enabled.

Validation logs for this pass are in `/tmp/lagina-south-final-build.log`,
`/tmp/lagina-south-final-tests.log`, `/tmp/lagina-south-python.log`, and
`/tmp/lagina-sculpture-import-ue_2.log`. These are local transient logs;
the results above are the durable record.
