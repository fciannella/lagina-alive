# Carved architecture and materials

The initial blockout used spherical capital ornaments, almost unmodulated shafts
and one flat material. This art pass replaces them with imported static meshes,
properly exported surface normals, fine-grained stone and dedicated inspection views.
It also switches the sanctuary to SDR rendering to keep the lighting and interface
consistent on the current Mac display. The original house retains its HDR setting.
The roof slopes, pediment faces and cornice seat are corrected, with tile courses
and dressed stone joints added to the surrounding architecture.

## Model studies

These are studio renders of the actual editable models, not game screenshots:

![Carved Corinthian capital study](capital-study.png)

![Eight restored coffer motifs](coffer-studies.png)

![Six photograph-derived figure relief groups, rendered from the actual marble meshes](frieze-studies.png)

The relief study shows, from top left: two west-side groups, a north-side group,
an east-side group, a south-side group and an altar procession. These retain
surviving damage; lost anatomy is not restored by the depth estimate.

## Assets and evidence

| Asset | What is modelled | Basis and limitation |
| --- | --- | --- |
| `SM_Corinthian` | 24 flutes, taper and slight entasis, moulded base, two rows of serrated acanthus leaves with veins, scrolls, concave abacus and flowers | The documented Corinthian peristyle and architectural photographs. A new model, not a scan or measured replica of a surviving capital. |
| `SM_Ionic` | Fluted shaft, Ephesus-type base with paired scotiae, paired volutes, egg moulding and abacus | The documented Ionic pronaos. Also used at the rounded propylon. Profiles and small details remain reconstructed. |
| `SM_StoaColumn` | Fluting, echinus, abacus and moulded foot | Replacement of the plain cylinders; exact profiles for each stoa require further evidence. |
| `SM_Coffer_0`, `_1`, `_7` | Layered flower rosettes and clusters within recessed, moulded frames | IMG_2794, 2797, 2800–2803. Motifs are modelled from visual reference, not traced metrically. |
| `SM_Coffer_2` | Lyre / kithara-like motif and strings | IMG_2799. Interpretive restoration of the worn carving. |
| `SM_Coffer_3` | Stemmed vessel with handles | IMG_2799. Interpretive restoration. |
| `SM_Coffer_4` | Three-arm spiral | IMG_2800–2801. Interpretive restoration. |
| `SM_Coffer_5` | Shallow mask with hair, eyes, nose and mouth | IMG_2799. General form only; not an identified portrait. |
| `SM_Coffer_6` | Circular ribbed vessel / shield-like motif | IMG_2800–2803. Identification and original detail remain uncertain. |
| `SM_Anthemion` | Repeated palmettes and scrolls in relief | IMG_2807 and the excavation account: now placed on inward-facing upper architrave fasciae. Exact repetition remains interpretive. |
| `SM_EggDart` | Repeated egg-and-dart moulding | Architectural ornament references in the photo collection; restored repetition. |
| `SM_Frieze_*` | 26 unique relief groups: 24 around the temple and two on the altar | Licensed museum photographs in the catalogue. Single-view inferred depth, original photograph aspect ratios, restored backing; not measured scans. See [the catalogue review](CATALOGUE-REVIEW.md) and [credits](FRIEZE-CREDITS.md). |
| `SM_Antefix`, `SM_LionSpout` | Ceramic palmette antefixes and marble lion-head spouts | Motifs in the published side elevation; newly modelled facial details, profiles and spacing are interpretive. |

All of these are actual 3D geometry. They are **photo-informed artistic restorations**,
not photogrammetry. Surviving narrative figure groups are now represented in relief;
missing lengths remain plain. Lost anatomy, the separate cella wall frieze and the
lost cult statue have not been invented. No generated figures are presented as archaeological evidence.
The original photos remain unchanged outside the repository. The olive-like trees
are also rebuilt with branches and individual leaves; their arrangement is scenery,
not a reconstruction of documented ancient planting.

The marble shader uses subtle world-space grain and faint veining, with nonmetallic
roughness and a restrained specular response. Earth and roof clay have separate
surface variation. The stone colour, weathering, roof colour and absence of ancient
paint remain artistic choices pending better evidence.

## Inspect in the game

Press **C** to cycle between the temple exterior, a Corinthian capital, ceiling
reliefs, the altar, the west colonnade, and four close views of the figure friezes. The interface starts hidden for an
unobstructed view of the world. **H** shows or hides the optional help overlay.
**WASD** returns from an inspection view to your avatar; numbered destinations and
voice navigation still work. **M** gives the sanctuary overview.
The avatar starts in first-person view; **V**, “Switch view”, “First person” and
“Third person” change perspective. See [the movement commands](RECONSTRUCTION.md#explore)
for hands-free walking, turning and looking up at the reliefs.

## Rebuild or edit

`ArtSource/Lagina/LaginaArchitecture.blend` contains the editable source meshes.
The FBX files beside it are the exchange assets. The Unreal meshes and materials
are in `Content/Lagina`, kept eligible for version control rather than treated as caches.

To regenerate from the modelling recipe:

```sh
bash build-lagina-art.sh
```

This uses the installed Blender and Unreal. Paths can be overridden with
`LAGINA_BLENDER` and `UE_ROOT`. Close the game before rebuilding its assets. The
scripts intentionally replace only the generated Lagina assets; edit
`Scripts/build_lagina_art.py` to preserve modelling changes across regeneration.
`Scripts/import_lagina_art.py` creates the materials, imports the FBX meshes and
builds four detail levels per mesh. Near views keep the carving; distant instances
use reduced geometry. Navigation uses separate simple collision, so tiny leaf and
scroll details do not obstruct the player.

The catalogue pass uses `Scripts/lagina_reliefs.py` and the committed
`ArtSource/LaginaResearch/relief-depths.npz`. Rebuilding the meshes does not need a
network connection or an inference model. To repeat the depth estimate itself,
use `Scripts/prepare_lagina_reliefs.py` in an isolated Python environment with
torch, transformers, pillow, numpy and scipy, after fetching the catalogue photos
with `Scripts/fetch_lagina_catalogue.py`. Model revision, input hashes, crop
rectangles and individual photograph credits are recorded in
`ArtSource/LaginaResearch/relief-sources.json`. Source photographs are cached
outside the repository and remain unchanged.

The native Apple Silicon build passes. In-game navigation validates all eight
destinations after the new bases and columns are placed. The exterior, capital
and ceiling views have also been inspected in Unreal. A soft light approximates
courtyard bounce under the portico; it is an artistic lighting aid.
