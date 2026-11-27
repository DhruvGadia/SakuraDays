# An afternoon at HANA

Aoi's tea delivery has arrived down the street just as the cherry trees are flowering. Walk over to HANA, hear what happened, and decide whether to pick it up. The activity takes place outside the café in the existing Sakura Street map.

## Play

Open `sakuradays.uproject` in Unreal Editor 5.8, open `/Game/SakuraDays/Maps/L_SakuraStreet`, and press **Play**. Click the viewport to focus it.

| Control | Action |
| --- | --- |
| WASD / mouse | Walk / look around |
| Left Shift | Hold to run |
| Space | Jump |
| E | Talk, reveal the current line, continue, or collect the parcel when prompted |
| 1 / 2 | Agree to help / leave the errand for another time |
| Q | Leave a conversation and resume exploring |

Aoi stands outside the entrance in a sage HANA vest. Accept the errand, walk to the neighborhood noticeboard, and pick up the ribbon-wrapped parcel. Talk to Aoi again to deliver it. The objective in the upper-left follows each step. Declining leaves the offer open. Progress lasts for the current play session.

## Characters

The player uses the chestnut-haired, navy-vested SakuraDays adaptation of pixiv's **Sakurada Fumiriya**. The mesh was prepared in Blender at 1.75 m, exported in centimeters, and retargeted to the existing unarmed Third Person animation set. Aoi shares the mesh and rig, with darker hair and an original café uniform and badge. Aoi idles at the door and turns toward the player during conversation. The sample character's CC0 license and original file hash are documented in the [character source notes](../SourceArt/Characters/SakuradaFumiriya/PROVENANCE.md).

Only Sakura Street uses the new game mode. The original template remains available in its own map. The two characters share a face and haircut. Hair physics, facial performances, NPC walking schedules, and saving errand progress between sessions remain future work.

## Blueprint and source assets

| Location | Contents |
| --- | --- |
| `Content/SakuraDays/Characters/BP_SakuraPlayer` | Player, walk/run selection, template input and camera |
| `Content/SakuraDays/Characters/FumiriyaCM/` | Playable mesh, skeleton, IK retargeter, Animation Blueprint and locomotion clips |
| `Content/SakuraDays/Blueprints/BP_SakuraGameMode` | Street-specific game mode |
| `Content/SakuraDays/NPC/BP_CafeInteraction` | Aoi and parcel references, interaction range, facing, dialogue and errand state |
| `Content/SakuraDays/UI/WBP_CafeDialogue` | Speaker, typewriter line, choices, interaction prompt and objective panel |
| `Content/SakuraDays/Gameplay/Cafe/` | Parcel and Aoi's uniform and hair materials |
| `SourceArt/Characters/` | Editable character, uniform, parcel, Blender scripts and model provenance |

The runtime uses Blueprints and UMG. The [Unreal editor scripts](../Tools/Unreal/Prompt14/) import the centimeter FBX, retarget animations, prepare the player, build the dialogue assets and place the three gameplay actors. The placement script verifies the player in a saved PIE test report before assigning the new mode. It also compares the original street actors' transforms, static meshes, materials and collision profiles before saving the map.

## Verification

The player passed 23 checks in a live PIE candidate session. Measured walking and running speeds reached 180 and 430 cm/s. The player turned 180°, sustained that heading for 1.54 seconds on the return leg, jumped and landed, then stopped at zero velocity. The camera retained its 90° field of view, 400 cm spring arm and collision test. The street placement comparison covered 752 existing actors.

## Latest integration status — 27 November 2026

The latest saved café PIE run passed 56 of 57 checks and traversed approximately 120 m using pawn movement and simulated engine key events. E opened dialogue, both choice branches were exercised, the parcel was collected and became hidden/noncolliding, the return conversation completed the objective, and movement/look controls were restored. Aoi's evaluated idle joints also changed over time.

The remaining failure is `dialogue_typewriter_progress`. The first line appeared completely revealed too early after a simulated held E. `repair_cafe_input.py` includes a version 2 press latch that waits for E release before another interaction. Its authoring code awaits execution and a new passing Unreal validation run. The successful hand-in does not resolve this text reveal issue.

The Win64 Development build/cook/stage/archive finished with exit code 0. The recorded run used `-BuildOnly`, so packaged launch, packaged interactions and runtime performance remain unverified. Full raw logs and build output are local under `Saved/Prompt14/` and `Saved/Builds/Prompt14/`.

![Dialogue choices outside HANA](Images/SliceOfLife/Dialogue.png)

![Completed tea errand](Images/SliceOfLife/QuestComplete.png)

Both images are unmodified Unreal PIE captures at 1920×1020 and include editor chrome. The separate [player capture](Images/SliceOfLife/Player.png) is a 1920×1080 Unreal capture from candidate validation. These are retained development evidence from the recorded runs.
