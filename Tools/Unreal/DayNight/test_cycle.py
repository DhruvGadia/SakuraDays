"""Sample the saved sequence in a real PIE world. Leave editor assets untouched."""
import json
import os
import struct
import time
import traceback
from pathlib import Path

import unreal as u

PAINT_REVIEW = os.environ.get("SAKURA_PAINT_REVIEW") == "1"
OUT = Path(__file__).resolve().parents[3] / ("Saved/PaintedSpring/PIE" if PAINT_REVIEW else "Saved/DayNight/PIE")
OUT.mkdir(parents=True, exist_ok=True)
LEVEL = u.get_editor_subsystem(u.LevelEditorSubsystem)
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
MPC = u.load_asset("/Game/SakuraDays/Environment/DayNight/MPC_StreetTime")
VIEWS = [
    ("Afternoon",0,0,5.5), ("Dusk",120,.82,.16), ("Midnight",270,1,0),
    ("Dawn",465,.26,1.8), ("Courtyard",40,0,None), ("NightWalk",270,1,0),
]
if PAINT_REVIEW:
    VIEWS += [("Cafe",35,0,None),("SpringGarden",25,0,None)]
state = {"phase":"start","index":0,"since":time.monotonic()}
report = {"samples":[]}
start = time.monotonic()


def seek(player, seconds):
    p = u.MovieSceneSequencePlaybackParams()
    p.set_editor_property("position_type",u.MovieScenePositionType.TIME)
    p.set_editor_property("time",float(seconds))
    p.set_editor_property("update_method",u.UpdatePositionMethod.JUMP)
    player.set_playback_position(p)


def goto(phase):
    state.update(phase=phase,since=time.monotonic())
    u.log("Street cycle review: %s (view %d)" % (phase,state["index"]))


def finish(error=None):
    if error:
        report["error"] = error
    report["passed"] = error is None
    (OUT/"validation.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    u.unregister_slate_post_tick_callback(handle)
    LEVEL.editor_request_end_play()
    def close(dt):
        if not LEVEL.is_in_play_in_editor():
            u.unregister_slate_post_tick_callback(close_handle)
            u.EditorPythonScripting.set_keep_python_script_alive(False)
    close_handle = u.register_slate_post_tick_callback(close)


def tick(dt):
    try:
        if time.monotonic()-start>240:
            raise RuntimeError("Timed out at "+state["phase"])
        w = EDITOR.get_game_world()
        if not w:
            return
        pc = u.GameplayStatics.get_player_controller(w,0)
        pawn = u.GameplayStatics.get_player_character(w,0)
        if not pawn or not pc:
            return
        phase = state["phase"]
        age = time.monotonic()-state["since"]
        if phase=="start":
            actors = {a.get_actor_label():a for a in u.GameplayStatics.get_all_actors_of_class(w,u.Actor)}
            player = actors["Sakura_StreetClock"].get_editor_property("sequence_player")
            if not player or not player.is_playing() or player.get_current_time().time.frame_number.value < 2:
                return
            state.update(actors=actors,player=player,origin=pawn.get_actor_location())
            for label,character in [("player",pawn),("aoi",actors["P14_Aoi_HanaCafe"])]:
                mats = [m.get_name() for m in character.mesh.get_materials()]
                assert mats and all(m.startswith("M_Cel_") for m in mats), (label,mats)
                report[label+"_cel_slots"] = len(mats)
            assert "SD_GardenArt_CourtyardWater" in actors and "SD_GardenArt_ShrineWater" in actors
            if PAINT_REVIEW:
                for label in ("Paint_Primrose_00","Paint_PetalDrift_00","SD_Shrub00_1"):
                    assert "/PaintedSpring/" in actors[label].static_mesh_component.static_mesh.get_path_name()
                assert actors["Residential_TownHorizon"].static_mesh_component.static_mesh.get_name()=="SM_SatoyamaVillage"
                crowns = [a.static_mesh_component for label,a in actors.items()
                          if label.startswith("SD_Sakura_") or label in
                          ("Residential_BackCherry","Residential_CourtyardBlossom","Residential_EntranceBlossom")]
                assert len(crowns) == 13 and all(
                    c.get_material(1).get_name() == "M_Anime_f5817154e756282d" for c in crowns)
                report["original_blossom_crowns"] = len(crowns)
                for label in ("SD_Cafe_HANA","PaintedSpring_ForestRidges","Residential_TownHorizon"):
                    assert any(m and "/PaintedSpring/" in m.get_path_name()
                               for m in actors[label].static_mesh_component.get_materials()), label
                report["painted_assets_loaded"] = True
            goto("walk")
            return
        player, actors = state["player"], state["actors"]
        if phase=="walk":
            pawn.add_movement_input(u.Vector(1,0,0),1)
            distance = u.MathLibrary.vector_distance(pawn.get_actor_location(),state["origin"])
            if distance>75:
                report["walk_cm"] = round(distance,1)
                goto("select")
            return
        if phase=="wrap":
            if player.is_playing() and player.get_current_time().time.frame_number.value<240:
                assert u.MaterialLibrary.get_scalar_parameter_value(w,MPC,"NightGlow")<.01
                report["loop_observed"] = True
                finish()
            return
        name,sec,expected_glow,expected_sun = VIEWS[state["index"]]
        path = OUT/(name+".png")
        if phase=="select":
            player.pause()
            seek(player,sec)
            camera = actors["JP_Camera_MainStreet"]
            if name=="Courtyard":
                camera.root_component.set_mobility(u.ComponentMobility.MOVABLE)
                pos,target = u.Vector(-3680,220,146),u.Vector(-3850,382,53)
                camera.set_actor_location(pos,False,False)
                camera.set_actor_rotation(u.MathLibrary.find_look_at_rotation(pos,target),False)
            elif name=="Cafe":
                camera = actors["JP_Camera_Hana"]
            elif name=="SpringGarden":
                pos,target = u.Vector(-293,-295,103),u.Vector(120,-605,95)
                camera.set_actor_location(pos,False,False)
                camera.set_actor_rotation(u.MathLibrary.find_look_at_rotation(pos,target),False)
            pc.set_view_target_with_blend(pawn if name=="NightWalk" else camera,0.)
            goto("settle")
        elif phase=="settle" and age>4:
            glow = u.MaterialLibrary.get_scalar_parameter_value(w,MPC,"NightGlow")
            lights = [a.light_component.intensity for k,a in actors.items() if k.startswith("NightPool_")]
            sun = actors["DirectionalLight"].light_component.intensity
            assert abs(glow-expected_glow)<.012 and lights and all(abs(v-500*glow)<1.5 for v in lights), (name,glow,lights)
            assert expected_sun is None or abs(sun-expected_sun)<.02, (name,sun)
            report["samples"].append(dict(view=name,night_glow=glow,sun_lux=sun,lamps=len(lights),lumens=lights[0]))
            state["mtime"] = path.stat().st_mtime_ns if path.exists() else 0
            u.SystemLibrary.execute_console_command(w,'HighResShot 1920x1080 filename="'+path.as_posix()+'"')
            goto("capture")
        elif phase=="capture" and path.exists() and path.stat().st_mtime_ns!=state["mtime"]:
            with path.open("rb") as f:
                header = f.read(24)
            if len(header)<24:
                return
            assert struct.unpack(">II",header[16:24])==(1920,1080)
            state["index"]+=1
            if state["index"]==len(VIEWS):
                seek(player,719.4)
                player.play()
                goto("wrap")
            else:
                goto("select")
    except Exception:
        finish(traceback.format_exc())


if EDITOR.get_editor_world().get_name() != "L_SakuraStreet":
    assert LEVEL.load_level("/Game/SakuraDays/Maps/L_SakuraStreet")
u.EditorPythonScripting.set_keep_python_script_alive(True)
handle = u.register_slate_post_tick_callback(tick)
LEVEL.editor_request_begin_play()
