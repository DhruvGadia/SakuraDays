# SakuraDays 🌸

**In development · Sakura Street, residential lane and first café activity · Updated 4 December 2026**

SakuraDays is an anime-inspired slice-of-life game built with Unreal Engine 5.8 and Blender. Explore a quiet Japanese neighborhood during cherry blossom season, meet Aoi outside HANA Café, and help bring back a tea delivery.

The first café errand is playable from start to finish. Character polish, persistent progress and additional activities remain in development.

![Afternoon on Sakura Street, with rose-pink cherry blossoms above the road and HANA Café on the left](Docs/Images/PaintedSpring/Afternoon.jpg)

*Sakura Street at 3 p.m., from its fixed reference camera in Unreal Play-in-Editor. All four images here were captured at 1920×1080.*

![Midnight on Sakura Street, with rose-pink cherry blossoms, glowing windows and street lamps](Docs/Images/PaintedSpring/Midnight.jpg)

*Midnight from the same camera, captured in Unreal Play-in-Editor at 1920×1080.*

| Earlier street view | HANA Café in the afternoon |
| --- | --- |
| ![Earlier pink canopy and plain plaster fronts](Docs/Images/PaintedSpring/BeforeAfternoon.jpg) | ![HANA's timber window frames, rose awning and Japanese signs](Docs/Images/PaintedSpring/Cafe.jpg) |

## Implemented features

- A separate 60 m Sakura Street map with roads, sidewalks, collision and a fixed reference camera.
- A shared residential lane off the HANA end of Main Street, with garden entrances, mailboxes, bicycle parking and a bench beneath a weeping cherry. The café approach carries the road marking 歩行者優先 (“pedestrians have priority”).
- Japanese houses, HANA Café, a ramen shop, authored Japanese signs, vending machines, bicycles, utility poles and wires, drainage, garden walls and a shrine entrance.
- Editable Blender building, prop and sakura kits, with Unreal import and repeatable scene placement scripts.
- Spring afternoons turn to moonlight and dawn on a 12-minute loop. Seven street lamps and windows on 39 houses glow as dusk settles. Both the player and Aoi use cel-shaded materials.
- Thirteen cherry trees use the original full pink blossom clusters. They catch the afternoon sun and keep their rose color under the evening lamps. Wind stirs the canopy, Niagara petals fall, and scattered petals collect by the curb. Beyond the last roofs, green and pink orchard crowns lead into three layers of wooded hills.
- Brush-textured plaster, siding, roofs, woodwork and awnings give the buildings distinct finishes. Tea hedges and primrose pots line the street. Look for rippling water basins in the courtyard and by the shrine.
- **After the Rain**, an original 19.2-second instrumental loop, plays softly as you explore Sakura Street. [Listen to the track (WAV)](SourceArt/Audio/AfterTheRain/AfterTheRain.wav)
- An anime player adapted from pixiv's CC0 Sakurada Fumiriya sample, with a humanoid skeleton, retargeted Animation Blueprint, idle, walking, running, turning and jumping.
- Aoi at HANA, with a café uniform, darker hair, idle animation and conversation facing.
- UMG dialogue with speaker names, text progression, choices, interaction prompts and an objective display.
- A tea-parcel errand with acceptance, pickup, return and concluding dialogue. Progress lasts for the current play session.

![Aoi offers the tea errand outside HANA in the Windows build](Docs/Images/SliceOfLife/PackagedCafe.png)

*Aoi offers the tea errand in an earlier Windows Development build. Captured in-game at 1920×1080.*

## More screenshots

| Sakura Street | Japanese storefronts |
| --- | --- |
| ![Sakura-lined main street](Docs/Images/Town_MainStreet.png) | ![Local storefronts](Docs/Images/Town_Storefront.png) |
| HANA Café | Residential street |
| ![HANA Café exterior](Docs/Images/Town_Hana.png) | ![Japanese houses](Docs/Images/Town_Residential.png) |
| Walking into the new lane | Looking back from the courtyard |
| ![The residential lane beyond the yellow centerline](Docs/Images/TownExpansion/ResidentialEntrance.png) | ![The anime player beside the courtyard bench](Docs/Images/TownExpansion/ResidentialGameplay.png) |

These views document earlier stages of the town. [View the original residential expansion from the fixed camera.](Docs/Images/TownExpansion/Reference.png)

## Example activity

Talk to Aoi outside HANA Café and choose **I can help**. Follow the objective to the noticeboard, collect the tea parcel with **E**, then return to Aoi for the final conversation. Choose **Maybe another time** to leave the errand available for a later conversation in the same play session.

Watch the tea hand-in and the walk into the residential lane in this 45-second silent recording of the Windows Development build. The recording uses simulated inputs and cuts between stops. [Play the café errand video (MP4)](Docs/Images/SliceOfLife/CafePlaythrough.mp4)

![Tea errand completed in Play-in-Editor](Docs/Images/SliceOfLife/QuestComplete.png)

## Current verification

| Area | Latest recorded result |
| --- | --- |
| Spring art and lighting | Eight 1080p Play-in-Editor captures of `L_SakuraStreet` show afternoon, dusk, midnight, dawn, the café and its gardens. The test checked the painted meshes and materials, all 16 cel-shaded material slots on each character, player movement and the clock looping back to afternoon. Each of the seven lamps measured 0 lumens in afternoon light and 500 at midnight. |
| Anime player | 23/23 candidate PIE checks passed. Walking and running reached 180 and 430 cm/s. Turning, jump/landing, skeletal motion and stopping were exercised. |
| Café activity | All 62 integration checks passed on the painted street in PIE with a fixed 30 Hz simulation step. The player covered 122 m, declined and then accepted the offer, collected the parcel, returned it to Aoi and regained movement and camera control. |
| Dialogue controls | Holding E opened one line and let it type. Releasing and pressing E again revealed that line. A further press showed the choices. The test used Unreal's simulated key events. |
| Environment | Placement checks compared 752 existing actors. Earlier lighting passes and the reference follow-up each passed 32 PIE checks. |
| Residential expansion | The player walked the entrance ramp, reached the courtyard and returned to the HANA sidewalk. Fourteen grounded waypoints covered about 79 m. Five 1080p PIE captures document the new street views. |
| Windows, before the spring art pass | The Development build launched Sakura Street. A packaged playtest accepted the errand, collected the parcel, delivered it to Aoi and recovered movement after dialogue. All nine checks passed. The new lighting and art still need a packaged playtest. |
| Performance, before the spring art pass | A 19 m out-and-back walk on the residential lane averaged 103.4 FPS on the RTX 4050 Laptop GPU in a native 1920×1080 offscreen Windows Development run. The 95th-percentile frame time was 11.34 ms across 1,072 measured frames. The revised street and full café route still need a comparable profile. |

These are recorded development results. Physical keyboard testing remains pending for the latest café integration. Aoi and the player share a base face and haircut. Facial animation, hair physics, NPC walking schedules, persistent saves and a café interior remain future work. A packaged release has yet to be published.

See the [activity guide](Docs/SLICE_OF_LIFE.md), [roadmap](Docs/ROADMAP.md) and [technical plan](Docs/TECHNICAL_PLAN.md).

## Open and play

1. Install **Unreal Engine 5.8** (developed with **5.8.4**), **Git** and **Git LFS**. **Blender 5.2** is used for source art.
2. Clone and retrieve the binary assets.

   ```sh
   git lfs install
   git clone https://github.com/DhruvGadia/SakuraDays.git
   cd SakuraDays
   git lfs pull
   ```

3. Open `sakuradays.uproject` in Unreal Editor.
4. Open `/Game/SakuraDays/Maps/L_SakuraStreet` in the Content Browser and press **Play**. Click the viewport to focus it. The project opens the original Third Person template map by default.

| Control | Action |
| --- | --- |
| WASD / mouse | Walk / look |
| Left Shift | Hold to run |
| Space | Jump |
| E | Talk, reveal/continue dialogue or collect the parcel when prompted |
| 1 / 2 | Accept / decline the errand when choices appear |
| Q | Leave the conversation |

Talk to Aoi outside HANA, accept the errand, collect the wrapped parcel beside the neighborhood noticeboard, then return to Aoi. The objective display follows each step.

To find the residential lane, face away from the shrine at the end of Main Street and walk past HANA. The yellow centerline ends at the shared lane. Follow the garden walls to the weeping cherry and bench.

To see the evening lights, start Play on Sakura Street and stay near HANA. The clock starts at 3 p.m. and advances one game hour every 30 seconds. At about 90 seconds, the windows are already glowing.

For a local Windows Development build, run `Tools/Unreal/Prompt14/Verify-Windows.ps1` from PowerShell, then open `Saved/Builds/Prompt14/Windows/Play Sakura Street.cmd`. The launcher selects Sakura Street explicitly. The packaged café test and measured settings are in the [activity guide](Docs/SLICE_OF_LIFE.md).

The project uses desktop scalability with hardware ray tracing disabled. Python scripts author and test editor assets. Gameplay uses Blueprints and UMG.

## Project structure

| Path | Contents |
| --- | --- |
| `Content/SakuraDays/Maps/` | Street and validation maps |
| `Content/SakuraDays/Characters/` | Player Blueprint, anime mesh, skeleton and retargeted animations |
| `Content/SakuraDays/Blueprints/` | Street game mode |
| `Content/SakuraDays/NPC/`, `Content/SakuraDays/UI/`, `Content/SakuraDays/Gameplay/` | Café interaction, dialogue and parcel assets |
| `Content/SakuraDays/` | Environment art, materials and effects |
| `Content/ThirdPerson/`, `Content/Characters/`, `Content/Input/` | Existing template and shared content |
| `SourceArt/Architecture/`, `SourceArt/Environment/`, `SourceArt/Foliage/` | Editable Blender kits, FBX exports and previews |
| `SourceArt/Characters/` | Character source, conversion scripts, Aoi uniform and tea parcel |
| `SourceArt/PaintedSpring/` | Procedural source art for blossoms, painted finishes, ridge scenery and garden meshes |
| `Tools/Unreal/` | Import, assembly, refinement and PIE validation workflows |
| `Tools/Unreal/DayNight/`, `Tools/Unreal/PaintedSpring/` | Day/night sequence, lighting, street art placement and Play-in-Editor capture scripts |
| `Tools/Unreal/Prompt14/` | Character, café gameplay and Windows verification scripts |
| `Docs/`, `References/` | Guides, screenshots and visual references |

Unreal `.uasset`/`.umap` and Blender `.blend` files use Git LFS. Generated caches, logs, local builds, editor state, backups and Dream Loop output stay outside commits. Earlier character conversion intermediates are retained alongside the current `FumiriyaCM` assets for development traceability.

## Art and development

The visual direction follows the supplied anime game references, with a contemporary Japanese neighborhood, soft spring lighting and cherry blossoms. Further character and environmental polish remains planned.

- [Art direction](Docs/ART_DIRECTION.md)
- [Japanese town refinement](Docs/TOWN_REFINEMENT.md)
- [Connected town map and phased expansion plan](Docs/TOWN_EXPANSION.md)
- [Anime visual refinement](Docs/ANIME_VISUAL_REFINEMENT.md)
- [Reference follow-up](Docs/PROMPT13_REFERENCE_UPDATE.md)
- [Street assembly workflow](Tools/Unreal/STREET_SCENE.md)
- [Project conventions](AGENTS.md)

## Asset credits

The player and Aoi derive from **Sakurada Fumiriya**, a pixiv VRoid Studio beta sample released under **CC0 1.0 Universal**. Source files, hashes, modifications and publisher links are recorded in the [character provenance](SourceArt/Characters/SakuradaFumiriya/PROVENANCE.md). Locomotion uses existing Unreal template animation assets, governed by their applicable Epic terms.

## License

Original SakuraDays project material owned by the project author is available under the [MIT License](LICENSE).

This license does not relicense third-party content. Unreal Engine, Epic template assets and any other third-party material remain subject to their respective license terms. The CC0 Sakurada Fumiriya source remains available under CC0 1.0 Universal, as documented in the asset credits above. Check the applicable asset licenses before redistributing third-party content.
