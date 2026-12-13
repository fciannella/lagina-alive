# Lagina reconstruction brief

Lagina Alive will be an explorable 3D reconstruction of the ancient Sanctuary of Hecate at Lagina, with the temple restored to its historical architectural form. The primary experience depicts the sanctuary in antiquity, rather than the modern archaeological site.

The initial development and runtime target is a native Apple Silicon macOS application. Unreal renders the world locally. The Python Pipecat bot can run on the same Mac and connect to hosted conversation services. Remote GPU streaming remains a possible later deployment option.

## Reconstruction principles

- Use measured plans, archaeological drawings, surviving architectural elements and photographs to establish scale and geometry.
- Use the Early Imperial period as the first working phase, with its standing late Hellenistic temple and developed sanctuary colonnades. An exact year and the chronological compatibility of every reconstructed detail remain open.
- Distinguish documented features, scholarly reconstructions and conjectural details. Modern photographs establish surviving evidence; they do not by themselves establish missing ancient roofs, decoration or furnishings.
- Build the temple within its sanctuary context, including the entrance, altar, paths and surrounding colonnades as the selected phase and evidence support them.
- Treat conversational inhabitants and their historical knowledge as a subsequent layer over a working, explorable environment.

## First milestones

1. Reclaim development disk space without removing unique project assets or personal files.
2. Install a compatible Unreal and Xcode toolchain, and prove a native Mac build of the existing scene and one live conversation.
3. Review the user's Lagina maps and photographs alongside archaeological sources, choose the historical phase, and establish a measured site layout.
4. Build a simple temple exterior, entrance and route toward the altar that the user can walk through at the correct scale.
5. Add detailed architectural assets, materials, lighting and historically grounded character interactions.

The native Apple Silicon build now includes a first walkable sanctuary through `run-lagina.sh`, with eight named destinations and direct avatar voice commands. The user's 41 site photographs have been reviewed alongside the excavation-team plan and reconstructed temple elevations. See the [reconstruction guide](docs/lagina/RECONSTRUCTION.md) for the working layout, evidence, limitations and controls. The original house remains a separate conversation demo. A packaged application remains future work; see [Mac setup](MAC-SETUP.md).

## Starting references

- [Sanctuary plan published by the Stratonikeia and Lagina excavation team](https://www.pau.edu.tr/lagina/tr/sayfa/lagina-hekate-kutsal-alani-plani).
- [TU Berlin architectural investigation and reconstruction project](https://www.tu.berlin/hbd/forschung/projekte/laufende-projekte/der-hekate-tempel-in-lagina).
- [Muğla Culture and Tourism Directorate description of Lagina](https://mugla.ktb.gov.tr/TR-177740/lagina.html).
- [Current software architecture](ARCHITECTURE.md).

These references are starting points for selecting and validating the reconstruction; they are not a substitute for detailed measurements or a settled historical phase.
