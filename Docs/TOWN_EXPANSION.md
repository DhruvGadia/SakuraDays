# Walking beyond Sakura Street

**Build the residential lane first.** A short walk behind the Main Street façades can give the existing houses front doors, gardens and neighbors, and close the exposed sightlines in the café errand. The house, roof, fence, drain, bicycle and sakura kits already exist. One junction is enough to test whether the town feels connected before investing in a school, moving trains or water rendering.

## Where the paths lead

HANA is a home base on the current 60 m shopping street. The long-term plan is a lower loop along the river and an optional uphill walk. The residential lane starts the lower loop. The diagram shows proposed walking connections. It is schematic rather than to scale.

```mermaid
flowchart LR
    H[HANA Café] --- M[Sakura Main Street]
    M --- R[Residential neighborhood]
    R --- S[School campus]
    S --- W[Riverside walking path]
    W --- T[Local train station]
    T --- M
    R --- O[Hilltop overlook]
    O --- V[Sunset viewpoint]
    V --- W
    M --- F[Festival area at the shrine]
    F --- W
```

| Place | What draws the player there | How the transition should feel |
| --- | --- | --- |
| Sakura Main Street | Find HANA by its pink awning and the ramen shop by its red lanterns. | A patch of asphalt lettering and a narrower opening announce the turn toward homes. Keep the existing reference camera as the visual baseline. |
| HANA Café | Meet Aoi for the playable tea errand. Later, let the player bring back a photograph for the café wall. | Keep conversation on the public frontage. The table, awning and window light distinguish the meeting spot without a quest marker over every door. |
| Residential neighborhood | Walk past private gardens and bicycle parking on the future school route. | Carry drainage and utility lines around the corner. A change in paving, smaller setbacks and staggered rooflines signal quieter surroundings. |
| Japanese school campus | Visit a gate and courtyard, then help the photography club choose its spring exhibition picture. | A boundary wall follows the approach. Reveal the clock and flowering courtyard through the gate. A second public exit leads downhill toward the river. |
| Riverside walking path | Photograph blossoms reflected beside a bridge. | Let an embankment ramp open the view after the enclosed school lane. A railing and a separate lower bank define the playable edge. |
| Local train station | Meet a commuter at the timetable and follow up on a forgotten item. | Approach along the river beneath the bridge. The platform canopy and bilingual nameboard provide a landmark. The forecourt returns walkers to Main Street. |
| Hilltop overlook | Recognize the school roof, station and river from a bench. | A switchback leaves the residential lane. Frame the first panorama between trees so landmarks appear as the player climbs. |
| Sunset viewpoint | Return at dusk to photograph the same town in warmer light. | A short ridge walk leads from the overlook to a west-facing clearing. A descending path can rejoin the river once both ends exist. |
| Japanese festival area | Help a stallholder near the existing shrine entrance during a seasonal evening event. | Continue through the torii into a compact forecourt. Lanterns and stalls occupy its edges, leaving a public path back to the river. |

Use Style A and Style B for the scale of houses, street paint, overhead wires, blossom shapes and daylight shadows. Use the approved first-street image to keep the café-side composition. The riverside, station and festival images guide the later landmarks. Reserve evening lighting for the sunset and festival stages.

## First playable addition

Scope a short exterior residential lane, one walkable connection from Sakura Street and a recognizable end or bend. Allow the player to turn around and find HANA unaided. Reuse the existing spring light and character camera. Alternate house setbacks, roof heights and garden walls so the houses read as individual addresses. Aim for at least 1.5 m of continuous clear walking width, including bends beside poles and planters. Existing street travel, camera collision and the noticeboard pickup must still work.

Use white **歩行者優先** (“pedestrians have priority”) on asphalt, aligned with the approaching driver on the left side of the road. Give the characters enough length to read in perspective. Keep the paint clear of the centerline, and give it no collision. From a normal player's eye level, check the fixed street composition, the view across the road in the supplied gameplay screenshot, and the reverse view from inside the lane.

Fill openings in three depths. Low walls and garden planting cover the near ground. Overlapping façades and roof ridges give the next block a street pattern. A quieter wooded ridge closes the horizon. Keep real sky visible above the ridge. Check turnarounds and the view through side yards as carefully as the forward camera. The far houses and hills can be scenery with simple silhouettes and no ticking gameplay components.

## In the current build

The residential lane opens at the HANA end of Main Street. Its 4.4 m shared carriageway leads into a paved courtyard with a bench, a weeping cherry and private garden entrances. Mailboxes and a parked bicycle sit outside the walking line. From the original street, gaps between houses now reveal a second row of gardens, back lanes, homes and distant hills. The outer skyline uses one vertex-colored mesh with a single material and collision disabled.

| Entering the residential lane | Looking across the original street |
| --- | --- |
| ![Third-person view into the shared lane](Images/TownExpansion/ResidentialEntrance.png) | ![Backstreet houses and hills between the original buildings](Images/TownExpansion/AcrossStreet.png) |

![Two rows of pedestrian-priority lettering on the café approach](Images/TownExpansion/RoadPaint.png)

The two rows read **歩行者** then **優先** from the approaching lane. Together they mean “pedestrians have priority.” The paint spans 2.05 m across and 3.90 m along the asphalt.

On 2 December 2026 the possessed anime player walked from spawn past the end of the centerline, crossed the ramp, reached the courtyard and returned to the original sidewalk. The 14 grounded waypoint readings cover about 79 m. The fixed street, road lettering, side gap, entrance and courtyard each produced a 1920×1080 PIE capture. [View from the courtyard](Images/TownExpansion/ResidentialGameplay.png)

The first café regression completed the errand and passed 60 of 62 checks. The held-E test sampled an empty dialogue line, and the Shift test missed the switch to running. On 3 December the same 62 checks passed with a fixed 30 Hz simulation step, including both input checks and restored movement after hand-in. Physical-key timing at variable frame rates remains a playtest item. The packaged build also recorded the quest advancing through acceptance, collection and delivery. [Watch the café playthrough](Images/SliceOfLife/CafePlaythrough.mp4)

To repeat the walk and captures on Windows, run `Tools/Unreal/Prompt15/Test-TownExpansion.ps1`. Results go under `Saved/TownExpansion`. The level is already authored. The two Unreal Editor Python scripts in the same folder reproduce the named residential placements and road marking. The skyline and lettering sources live in `SourceArt/Environment/TownHorizon` and `SourceArt/Environment/RoadPaint`.

## Expansion phases

| Phase | Deliverable and future play | Before expanding again |
| --- | --- | --- |
| 1 · Residential lane | Build only the lane, street paint and surrounding backdrop. Use the existing Aoi conversation and parcel as the regression route. | Walk in and back with the actual player, inspect the road text in both directions, complete the café errand and compare eye-level captures at the old gaps. |
| 2 · Riverside path | Continue the residential footpath along the future school's outer wall to an embankment and bridge view. Keep this public path open when the school gate arrives. Prototype a photo objective using a named subject and framing check. | Complete the photo on foot, return it to Aoi, and test the bank edges, water cost and camera against the railing. |
| 3 · School campus | Connect the residential approach to one gate and courtyard. Introduce one photography-club NPC who walks between two places at a scheduled time. | Speak to the NPC before and after the move, interrupt the walk for dialogue and resume the routine. Walk out to the river. |
| 4 · Local station | Open the forecourt and platform overlook, closing the lower loop. Give a commuter a short errand with a different line after completion. | Walk the complete loop both ways in a packaged build. Confirm the player can leave and return mid-errand with the correct objective and one copy of the NPC. |
| 5 · Hilltop and sunset | Deliver the hilltop path first. Add the connected sunset clearing after the climb reads well from below. Introduce afternoon and dusk presets, then a request to photograph the ridge at dusk. | Confirm both landmarks remain recognizable at dusk and that changing time mid-route leaves the quest and input intact. |
| 6 · Shrine festival | Dress the forecourt for one seasonal night. Aoi lends a tea urn to a stallholder, who remembers the player's earlier delivery. | Toggle the event twice, complete the errand once and return to the everyday town with consistent dialogue and clear exits. |

Extend the current character, conversation widget and objective display. Give future errands a stable ID and explicit offered, accepted, collected and delivered states. Move persistent progress into a Blueprint SaveGame before the first errand that crosses an unloaded district. A small table of NPC ID, time block and waypoint can drive routines. Pause the active routine during dialogue. Store a completed favor and a remembered conversation per character for the first friendship follow-up. This gives the story continuity without requiring a large relationship simulation.

## Level structure and performance

For the first lane, keep the addition resident with Sakura Street. The map already owns its player start, camera, sky, café actor and parcel references. Introducing a loading boundary during a ten-to-thirty-second walk would add a failure case before it solves a measured problem.

At the riverside stage, prototype a separately authored district in a copy of the integration map. Compare a resident district with one loaded ahead of a bend using a streaming volume or Blueprint. Keep the sky, player, clock and quest state in the persistent world. Give each district local collision and use IDs to find its NPCs when loaded. Provide enough approach distance for a sprinting player, maintain collision across the seam, and unload only after passing the return approach. Verify packaged load times on the laptop. [Epic level streaming overview](https://dev.epicgames.com/documentation/unreal-engine/level-streaming-overview-in-unreal-engine)

World Partition becomes attractive if several districts must stay independently editable and players can approach cells from many directions. Its distance-based grid and HLODs can retain a distant skyline while unloading detailed actors. Before adopting it, convert a disposable copy and compare references, café state, cook size, handoff time, memory and the horizon against the simpler district setup. Choose it only if the measured gain justifies conversion and HLOD maintenance. [Epic World Partition HLODs](https://dev.epicgames.com/documentation/unreal-engine/world-partition-hierarchical-level-of-detail-in-unreal-engine)

The previous Windows build measured 11.04 ms mean and 12.61 ms at the 95th percentile from the stationary spawn at native 1920×1080 on the RTX 4050 laptop. For each district, target a 95th-percentile frame time of 16.7 ms on a warm packaged run. Record cold entry and the slowest frame separately. Run the café round trip plus the new district both ways under the same D3D12, screen-percentage and VSync settings. Log frame time, GPU memory and texture pool warnings. Reuse materials and instance repeated noninteractive props. If the route misses budget, compare foliage overdraw, dynamic shadows, far-house materials and transition loads before cutting playable space. [Recorded baseline and settings](SLICE_OF_LIFE.md)

The new residential lane met that target over a measured 9.56 m walk out and 9.52 m return. On the RTX 4050 Laptop GPU, the offscreen D3D12 Windows Development build averaged 9.67 ms per frame (103.4 FPS) across 1,072 moving frames. The 95th percentile was 11.34 ms and the slowest frame was 17.25 ms at native 1920×1080, shadow quality 3, VSync off and dynamic resolution off. The full café loop and cold district entry remain to be profiled. Repeat the warm lane test with [Measure-ResidentialLane.ps1](../Tools/Unreal/Prompt15/Measure-ResidentialLane.ps1).
