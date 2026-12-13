# A complete proposed frieze — 27 October 2026

The normal sanctuary view now uses a **conjectural complete restoration** of the
temple's outer narrative frieze. It replaces the previous fragment-based display
for that view: heads, hands, clothing and connecting groups are complete, and
sculpture extends around all four faces. This is one plausible artistic proposal,
not a prediction with a known probability or a recovery of the exact lost work.

## Narrative choices

| Traditional side label | Proposed treatment | Basis and confidence |
| --- | --- | --- |
| West | Six sections of divine combat against Giants, including a single-bodied, torch-bearing Hekate beside Poseidon and a kneeling giant. | The Gigantomachy and the central Hekate identification are secure. Completed anatomy, additional duels, weapons and joins are artistic. |
| East | Five sections: reclining mother and infant, protective shield bearers, Hekate carrying a bundle, an enthroned recipient and divine witnesses. | Follows the debated birth-of-Zeus reading. The bundle-as-stone, named participants and reconstructed sequence are interpretive. |
| North | Seven sections of peaceful soldiers, Amazons, seated witnesses, a handclasp and ritual activity. | Surviving groups support these motifs; a specific Rome–Karia treaty, identities and block order are disputed. |
| South | Eight sections of seated and standing divine assemblies, draped attendants and offering gestures. | The assembly reading informs the proposal; individual identities and added attributes, including the lyre and vessels, are conjectural. |

The sides retain the project's local coordinate convention. They are not a
georeferenced reconstruction of the ancient slab positions. The separate cella
wall frieze, lost cult statue and pedimental sculpture have not been inferred
from this exterior program. The two altar relief groups remain fragment-based.

## From evidence to the visible sculpture

The selected source photographs are Francesco Bini's museum photographs indexed
as IMG-043, 044, 047, 049, 058, 059, 062 and 064 in the supplied catalogue. They
inform composition and carving style. They are not modified or overwritten.

The built-in **image_gen** tool produced seven selected design atlases. The
result is a new visual interpretation, including changes to surviving poses;
it is not conservation inpainting that guarantees every surviving contour.
The exact prompts, reference URLs, credits, source hashes and selected row
boundaries are retained in
`ArtSource/LaginaRestoration/restoration-sources.json`. Each referenced prompt
is saved beside its atlas. Unselected draft prompts are not build inputs.

The cached Depth Anything V2 Small model estimates a shallow surface from each
selected row. Twenty-six closed, distinct mesh sections use the temple's stone
material, with no baked photograph or painted shadow on their faces. Source
illumination can still influence inferred shape; these are relief studies, not
scans or fully sculpted undercuts. Projection is capped at 22.5 cm before the
0.86 scale used in the world. The uniform ivory finish does not establish the
ancient colour scheme.

Sections fill 24.67 m on each long face and 17.78 m on each short face, with
4 mm joints. Horizontal fitting changes the natural image proportions by less
than 7%; height stays uniform. No scene mesh is tiled or repeated. Edge depth
blends into the backing to avoid extruded image borders. All sections are
decorative, with collision and navigation influence disabled.

## Compare with surviving evidence

The original museum-derived meshes, depths and placement manifest are retained.
Launch the previous evidence display with:

```sh
bash run-lagina.sh -LaginaFriezeEvidence -LaginaNoVoice
```

Normal launch selects the completed proposal. There is no new instruction
overlay. Inspection views 5–8 show the four frieze faces. Thaleia's shared
multilingual knowledge distinguishes the visible completion from established
identifications when answering questions.

## Rebuild and licensing

1. Run `Scripts/prepare_lagina_restoration.py` in the research Python environment
   with torch, transformers, scipy, pillow and numpy. The pinned depth model must
   already be cached; the script does not regenerate or edit the design images.
2. Run `bash build-lagina-art.sh`. Use `LAGINA_ART_ONLY` to limit exports/imports
   to the `SM_FriezeRestored_*` asset names in the new placement manifest.
3. Build `PipecatRoomEditor` for Mac arm64 and launch normally.

The atlas designs, inferred depth fields and derived meshes carry the same
CC BY-SA 4.0 attribution/share-alike treatment as their photographic references.
See [credits](FRIEZE-CREDITS.md) and
`ArtSource/LaginaRestoration/LICENSE.txt`. The application code licence does
not replace the artwork licence.

[Studio render of six exported relief meshes](frieze-restoration-meshes.png).
This shows the actual geometry under neutral lighting, without the source
atlas's colour or painted shadows.

## Sources

- [Excavation team: temple description and elevations](https://www.pau.edu.tr/lagina/tr/sayfa/hekate-tapinagi).
- [Amanda Herring, 2022, *Hekate of Lagina: a goddess performing her civic duty*](https://doi.org/10.1017/S0066154622000072), especially pp.148–153, for the four programs and disputed interpretations. The text informed the narrative brief; its restricted illustrations were not supplied to image generation.
- [Museum photograph collection](https://commons.wikimedia.org/wiki/Category:Friezes_from_the_Temple_of_Hecate_in_Lagina_(Istanbul)); individual file URLs and credits are in the source manifest.

## Validation

- Native Mac arm64 build completed successfully.
- All 26 restored meshes exported and imported successfully, each with four
  levels of detail. The two original altar relief groups remain in use.
- All 26 meshes were reviewed in a studio render. Source hashes, selected prompt
  records, finite bounded depths and flat perimeter joins were also checked.
- The 93 Python tour/language/response tests passed, with two existing dependency
  deprecation warnings.

- All five native checks passed: physical circulation, restored-frieze coverage,
  camera/movement, voice parsing and the complete eight-stop guided route.
  Startup navigation reached 8/8 destinations.
- The frieze check verified 26 distinct temple sections, two retained altar
  panels, full coverage to each corner, sub-centimetre joints without overlaps,
  outward relief projection, uniform 86 cm height and disabled collision.
- A separate evidence-mode launch passed its native frieze check and loaded all
  26 original photograph-derived panels, with no restoration sections mixed in.
- The four restored faces were visually inspected in the live Mac Metal renderer:
  upright figures, continuous sections, readable carving under different light,
  and hidden instruction overlay. The sanctuary was left running on a frieze
  inspection view with the refreshed voice service connected.

Fine facial carving and undercuts remain approximate; a future manual sculpting
pass can improve these without changing the documented narrative proposal.

## Later surface refinement

The [sculpture refinement pass](SCULPTURE-AND-SOUTH-GATE.md) preserves all 26
scene compositions and placements. It adds bounded surface refinement and
adaptive triangulation; `restoration-depths.npz` remains the original source,
with `restoration-depths-refined.npz` tracked separately by hashes. The selected
mesh preview above now shows this refinement. Fine anatomy remains interpretive.
