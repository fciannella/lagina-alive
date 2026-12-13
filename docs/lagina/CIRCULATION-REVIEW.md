# Entrance, altar and stoas — October 2026

This pass develops the route through the sanctuary: the rounded outer entrance,
the high gateway floor, the side door into the spectator stoa, the descent into
the courtyard and the paved approach to the altar. The Early Imperial working
phase and the eight-stop tour remain in use.

## Evidence and interpretation

| Element | Evidence used | Restoration choices that remain provisional |
| --- | --- | --- |
| Main propylon | [Excavation description](https://www.pau.edu.tr/lagina/tr/sayfa/propylonlar): three western steps; ten eastern steps; four outer and two inner Ionic columns with Ephesus-type bases; side doorway into the stoa. Newton's engraving, linked on that page, informs the central door frame. | Floor at 2.75 m, step dimensions, anta/wall heights, portal mouldings, half-conical porch roof and the exterior earth embankment. The separate south pylon has not been substituted for this gateway. No invented inscription text. |
| Processional connection | The same excavation account describes a paved way from the descending steps toward the altar, distinguished from the spectators' route into the stoa. | Straight alignment, 4 m width, stone sizes and joints. This is an internal sanctuary connection, not a reconstruction of the entire sacred road to Stratonikeia. |
| Altar | [Excavation description](https://www.pau.edu.tr/lagina/tr/sayfa/altar): enclosing columns, an outer parapet, small altars beyond it and a northwestern stair. Footprint and approach side follow the published plan in local coordinates. | Podium/elevation dimensions, 15-column spacing, scaled Corinthian capital profiles, entablature, four small altar positions and restored offering table. These are not measured replicas of the altar blocks. The centre remains open to the sky. |
| Stoa shafts and entablature | [Excavation description and Gider 2012 fig. 19](https://www.pau.edu.tr/lagina/tr/sayfa/stoalar): smooth lower shafts, fluted upper shafts, Doric upper work; the elevation shows plain metopes, triglyphs, dentils and tiled eaves. | Transition height and moulding dimensions are scaled interpretations. North-stoa details are provisionally extended to the other sides; differences and rebuilding phases require further study. |
| Stoa floors and walls | The excavation account describes marble rear walls, column foundations, marble chips and compacted earth; chips also indicate stone finishing. | Wall bond, chip distribution, exposed timber and roof heights. |
| Spectator seating | Seating in front of the western stoa and access through the propylon's side door are documented. | Five seating tiers with intermediate stair aisles restore usable access; tier count, aisle positions and heights are not a measured survey. |

The sanctuary is restored as a functioning ancient place, not as a modern ruin.
The later church, modern shelter and scattered storage of architectural fragments
remain excluded. The lost cult statue remains unresolved. Sculpture and smaller
shrines are separate research tasks, not inserted to fill empty space.

## Implementation

- `Source/PipecatRoom/LaginaArchitecture.cpp` builds the new architecture. Repeated
  masonry, paving and Doric ornament use instanced meshes. Decorative relief and
  small details do not obstruct navigation.
- Curved stairs and the approach embankment have convex collision matching their
  visible surfaces. Seating uses real stair aisles, not invisible ramps.
- `Config/LaginaLayout.json` records revised levels, the doorway connection,
  processional path, source URLs and uncertainty notes. The entrance stop is now
  inside the upper gateway. The start is outside the rounded porch.
- `Scripts/build_lagina_art.py` restores the smooth lower part of `SM_StoaColumn`.
  The FBX and Unreal mesh were regenerated; existing figure reliefs are retained.
- The two altar reliefs remain on the outer back parapet, repositioned to its
  revised face. Their exact ancient placement remains interpretive.
- `Config/LaginaTour.json` updates the English and Italian introductions and the
  shared multilingual knowledge. The guide can describe the added features
  without treating every restoration detail as established fact.
- The guide routes the entrance/altar leg through short, navigable waypoints
  along the paved way's centre line.
  Questions retain that pending route; the guide does not cut across the bare
  courtyard to save a few metres. Other legs still use ordinary obstacle-aware
  navigation.
- **C** now cycles through twelve inspection views, including the outer gateway,
  its descending stair and the interior of the west stoa. The usual interface
  remains hidden, and **V** still switches between eye and shoulder views.

## Validation

The native `Lagina.Architecture.Circulation` check walks the physical character
through the approach, curved steps, side doorway in both directions, ten-step
descent, altar stair and a spectator aisle. `Lagina.Tour.CompleteRoute` checks the
guide and visitor through all eight tour stops, including interruption behavior.

Validated on the native Apple Silicon build:

- Unreal Editor target compiled successfully for Mac arm64.
- All ten physical circulation checkpoints passed, including the configured
  starting elevation and the raised entrance/stoa connection.
- Camera/movement, voice-command parsing and the complete eight-stop tour passed.
  All eight destinations were also reachable in the startup navigation check.
- After adding the processional waypoints, the complete tour passed again;
  the guide's largest measured deviation from the paved centre line was 19.3 cm
  on the 4 m-wide approach. Interrupted introductions and pending destinations
  remain covered by that test.
- The 93 Python tour, language and response tests passed. Two existing dependency
  deprecation warnings remain.
- Visual inspection in the Metal renderer confirmed the closed gateway gable,
  seated stoa roof, exposed interior timbers and smooth lower column shafts.
  All 26 existing catalogue relief panels loaded in the running sanctuary.
- The refreshed voice service connected successfully. Thaleia appeared in the
  entrance, streamed the Italian greeting (first audio at 1.123 seconds), and
  accepted a spoken request to resume the pending entrance visit.

The route checks establish usable geometry and tour behavior. They do not make
the provisional elevations, roof profiles or altar ornament archaeologically
exact.
