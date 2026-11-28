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

The café playtest passed all 62 checks on `L_SakuraStreet`. In 122 seconds the player covered 121 m, declined the errand, reopened the conversation, accepted the delivery, collected the parcel beside the noticeboard and returned it to Aoi. The test confirmed the active gameplay camera could turn toward Aoi and the parcel, the collected parcel stopped drawing and blocking the player, and movement and look controls returned after the final conversation.

The repaired interaction Blueprint waits for E to be released before acting on a second press. Holding E opened a single line that was still typing. A second press revealed the rest of that line, and a third showed both choices. Q closed the conversation. The run used pawn movement and Unreal's simulated key events. A physical keyboard playthrough remains outstanding.

## Windows Development build — 28 November 2026

Unreal 5.8.4 built, cooked and archived Sakura Street for Win64 with the installed Windows SDK 10.0.26100.0. The packaged game opened the street and closed normally with exit code 0. Open `Saved/Builds/Prompt14/Windows/Play Sakura Street.cmd` to play the local build.

All nine packaged café checks passed. Development teleports placed the player beside Aoi and the parcel. Simulated keys opened the choices, accepted the errand, collected the parcel and delivered it. The test observed the four quest states in order and measured the player's response to W both during dialogue and after closing it. The PIE run above covered the journey on foot.

At the stationary spawn, the RTX 4050 Laptop GPU averaged **90.6 FPS** across 601 post-warmup frames, with an 11.04 ms mean and 12.61 ms 95th-percentile frame time. The native Unreal CSV and renderer log recorded D3D12, 1920×1080, 100% screen percentage, dynamic resolution off and VSync off. The sample covers the spawn view. A full-route performance measurement remains open.

Run [the Windows verifier](../Tools/Unreal/Prompt14/Verify-Windows.ps1) to rebuild, capture and profile the game. Use `-SkipBuild` to test the existing archive. Run [the packaged café test](../Tools/Unreal/Prompt14/Test-PackagedCafe.ps1) to repeat the interactions. Both tests use the single-threaded CSV recorder and close their own game window after capture. Earlier instrumented runs recorded exit code 777003 during shutdown. The passing reports, frame data and original captures are local under `Saved/Prompt14/Windows/` and `Saved/Prompt14/PackagedCafe/`.

![Aoi offers the tea errand in the Windows build at 1920×1080](Images/SliceOfLife/PackagedCafe.png)

## Editor captures

![Dialogue choices outside HANA](Images/SliceOfLife/Dialogue.png)

![Completed tea errand](Images/SliceOfLife/QuestComplete.png)

Both images come directly from the passing café playtest at 1920×1020 and include editor chrome. The 1920×1080 [player capture](Images/SliceOfLife/Player.png) comes from the separate character test.
