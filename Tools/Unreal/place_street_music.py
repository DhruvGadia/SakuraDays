"""Import the original ambient loop and place it once on Sakura Street."""
from pathlib import Path
import unreal as u

MAP = "/Game/SakuraDays/Maps/L_SakuraStreet"
FOLDER = "/Game/SakuraDays/Audio/Music"
NAME = "AfterTheRain"
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
assert not u.EditorLoadingAndSavingUtils.get_dirty_map_packages()
assert levels.load_level(MAP)
sound = u.EditorAssetLibrary.load_asset(FOLDER+"/"+NAME) if u.EditorAssetLibrary.does_asset_exist(FOLDER+"/"+NAME) else None
if not sound:
    task = u.AssetImportTask()
    task.filename = str(Path(__file__).resolve().parents[2]/"SourceArt/Audio/AfterTheRain/AfterTheRain.wav")
    task.destination_path = FOLDER
    task.automated = True
    task.save = True
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    sound = u.load_asset(FOLDER+"/"+NAME)
assert isinstance(sound,u.SoundWave)
sound.set_editor_property("looping",True)
assert u.EditorAssetLibrary.save_loaded_asset(sound)
label = "HANA_StreetMusic_AfterTheRain"
actor = next((a for a in actors.get_all_level_actors() if a.get_actor_label()==label),None)
if actor is None:
    actor = actors.spawn_actor_from_class(u.AmbientSound,u.Vector(0,-320,150))
    actor.set_actor_label(label)
assert isinstance(actor,u.AmbientSound)
actor.modify()
component = actor.audio_component
component.set_sound(sound)
component.set_editor_property("allow_spatialization",False)
component.set_volume_multiplier(.25)
assert component.get_editor_property("auto_activate")
assert levels.save_current_level()
assert levels.load_level(MAP)
placed = [a for a in actors.get_all_level_actors() if a.get_actor_label()==label]
assert len(placed)==1 and placed[0].audio_component.sound == sound
u.log("STREET_MUSIC_SAVED")
