# Catalogue reconstruction review — 27 October 2026

The later [complete frieze proposal](FRIEZE-RESTORATION.md) now supplies the
normal view's continuous narrative sculpture. This document records the earlier
fragment-based pass, which remains available with `-LaginaFriezeEvidence`.

The subsequent [entrance, altar and stoa pass](CIRCULATION-REVIEW.md) develops the
circulation and surrounding architecture described below. Its evidence table
supersedes the earlier gateway/altar/stoa limitations where features have now
been added; detailed restoration dimensions remain provisional.

The supplied `Lagina_Hekate_Visual_Research_Catalogue.md` contains 87 image entries.
The reference manifest indexes all 87; 37 public images were cached, with the
museum groups reviewed alongside the excavation elevations, Reinach's published drawings, the
Herring study and the sculpture-finds paper. The visitor's photographs remain
the main source for the previously modelled coffer and palmette ornaments.

## Changes to the sanctuary

| Area | Evidence and implemented change | Remaining uncertainty |
| --- | --- | --- |
| Temple exterior | Retains the documented 8 × 11 Corinthian arrangement and five steps. Three projecting architrave fasciae now support the figure frieze. | Detailed moulding dimensions are reconstructed rather than surveyed. |
| Figure frieze | 24 distinct museum-photo groups become actual shallow 3D marble reliefs, distributed among four sides. No repeated narrative panels. | Photo groupings do not establish ancient joins, order or absolute placement. Missing lengths remain dressed stone. |
| Pediments | Plain tympana with genuine central openings and stone jambs, following the published reconstruction. | Exact opening dimensions and roof interior are provisional. No speculative pedimental statues. |
| Inner architrave | Anthemion ornament moved to the inward-facing upper fascia. | Surviving ornament includes unfinished work; the model's regular completion is interpretive. |
| Roof | Tiled roof retained, with palmette antefixes and lion-head sima spouts. | Motifs follow the elevation; carving, spacing and colour are artistic restorations. |
| Pronaos | Ionic bases revised to an Ephesus-type profile with paired scotiae. | No claim of a measured replica. |
| Rounded propylon | Corrected the accidental Doric mesh selection to Ionic columns. | Overall gateway remains approximate; the distinct south pylon is not substituted for it. |
| Altar | Two additional procession relief groups placed on the exterior back parapet. | Relief attribution follows the historical catalogue; precise position and scale on the altar are interpretive. |
| Stoas and court | Existing Doric colonnades, western seating and accessible routes retained. | Stoa foot profiles, paving, planting and construction phases still need a measured architectural study. |
| Cella sculpture | Empty cult-image plinth retained. | The cult statue is lost/unidentified; comparative triple Hecate statues are not evidence for a statue here. The separate cella wall frieze is not duplicated from the outer frieze. |

## What the reliefs represent

These are **single-view inferred bas-reliefs**, not photogrammetry. A local
Depth Anything V2 Small model estimated relative depth from cropped museum
photographs; a bounded shallow displacement creates real mesh geometry with a
closed marble backing. A very small surface-detail term retains drapery detail.
No museum image is pasted onto the building. Original source photographs are
unchanged and are not bundled in the game.

The process preserves recognizable surviving compositions, including the torch
figure in the Gigantomachy. It does not recover exact carving depth, undercuts,
lost heads, hands or original paint. Lighting in the source photographs can
affect the estimate. This is an evidence-based first relief pass; a specialist
sculpting pass can improve anatomy and undercuts after an explicit restoration
study. Plain stretches avoid presenting invented scenes as recovered evidence.

Four separate visual programs are retained. The west Gigantomachy is secure;
the commonly proposed birth of Zeus on the east, political-alliance readings on
the north and identifications of southern divine assemblies remain debated.
The digital building uses a local coordinate system: east program on +X, west
on −X, north on −Y and south on +Y. This is a provisional display convention,
not a georeferenced archaeological placement. The guide's knowledge reflects
these distinctions and does not identify every damaged figure with certainty.

## Sources and reproducibility

- [Excavation team: temple description and elevations](https://www.pau.edu.tr/lagina/tr/sayfa/hekate-tapinagi).
- [Excavation team: sanctuary plan](https://www.pau.edu.tr/lagina/tr/sayfa/lagina-hekate-kutsal-alani-plani).
- [Amanda Herring, 2022, *Hekate of Lagina: a goddess performing her civic duty*](https://doi.org/10.1017/S0066154622000072). Consulted as research; its restricted illustrations were not used to generate assets.
- Salomon Reinach, *Répertoire de reliefs grecs et romains*, 1909, pp. 171–175: 35 historical drawings, consulted as public-domain composition references.
- [Lagina sculpture finds, 2016](https://dergipark.org.tr/tr/download/article-file/222204): actual fragments distinguished from comparative statues.
- [Museum photographs and individual attribution](FRIEZE-CREDITS.md). Derived relief art retains its own CC BY-SA 4.0 notice; the application's code licence does not replace it.

`Config/LaginaFriezes.json` controls placement. `ArtSource/LaginaResearch/`
records source URLs, crops, hashes, model revision and cached depth arrays.
`Scripts/lagina_reliefs.py` builds the editable meshes. Both FBX and Unreal
assets retain the source identifiers through the manifest. Press **C** to reach
the added close inspection views; the normal experience keeps the UI hidden.

## Validation

- Native Apple Silicon `PipecatRoomEditor` Development build succeeded.
- All 216 Python checks passed; the 64 tour/language checks passed again after
  updating both the English and Italian temple introductions.
- Native `Lagina.Controls.CameraAndMovement`, `Lagina.Controls.VoiceParsing`
  and `Lagina.Tour.CompleteRoute` passed. Guide and visitor reached all eight
  stops, including interrupted walking and narration cases.
- Runtime loaded all 26 distinct relief meshes; navigation reported 8/8
  reachable destinations. Decorative meshes have no navigation collision.
- All 26 generated groups were reviewed in a studio render. Unreal inspection
  exposed the FBX axis conversion; placement rotations were corrected to keep
  figures upright and preserve their left-to-right composition.
- The four corrected frieze inspection views, complete temple silhouette,
  pediment opening and roof ornaments were visually checked in Unreal. The
  asset import completed successfully, including four levels of detail per mesh.
