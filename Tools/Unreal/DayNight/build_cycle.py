"""Author the looping Sakura Street lighting sequence in the loaded UE project."""
import json
import math
import sys
from pathlib import Path

import unreal as u

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
MAP = "/Game/SakuraDays/Maps/L_SakuraStreet"
DEST = "/Game/SakuraDays/Environment/DayNight"
FPS = 24
SECONDS_PER_HOUR = 30
# Hours count from midnight, continuing past 24 to the next afternoon.
# hour, sun pitch, yaw, lux, sunlight (linear RGB), sky gain, moon lux, window glow
KEYS = [
    (15,-36,-28,5.5,(1,.965,.90),1.65,0,0),
    (17,-17,-12,3.4,(1,.76,.51),1.26,0,0),
    (18,-5,-4,1.75,(1,.46,.25),.94,.02,.22),
    (19,4,2,.16,(1,.36,.37),.72,.18,.82),
    (20,15,10,0,(.65,.62,.83),.55,.52,1),
    (24,50,80,0,(.6,.65,.88),.50,.60,1),
    (28.5,14,147,0,(.76,.60,.73),.58,.48,1),
    (29.5,3,157,.18,(1,.55,.47),.76,.22,.78),
    (30.5,-6,163,1.8,(1,.74,.56),1.12,.04,.26),
    (32,-25,177,4.5,(1,.91,.77),1.52,0,0),
    (36,-66,249,6.0,(1,.99,.94),1.69,0,0),
    (39,-36,332,5.5,(1,.965,.90),1.65,0,0),
]
END = 24 * SECONDS_PER_HOUR * FPS
EAL = u.EditorAssetLibrary


def towards_light(pitch, yaw):
    p, y = math.radians(pitch), math.radians(yaw)
    return [-math.cos(p)*math.cos(y), -math.cos(p)*math.sin(y), -math.sin(p)]


def asset(name, cls, factory):
    path = DEST + "/" + name
    return EAL.load_asset(path) if EAL.does_asset_exist(path) else u.AssetToolsHelpers.get_asset_tools().create_asset(name, DEST, cls, factory)


def collection():
    mpc = asset("MPC_StreetTime", u.MaterialParameterCollection, u.MaterialParameterCollectionFactoryNew())
    for prop, cls, name, default in [
        ("scalar_parameters", u.CollectionScalarParameter, "NightGlow", 0.),
        ("vector_parameters", u.CollectionVectorParameter, "KeyDirection", u.LinearColor(*towards_light(-36,-28),1)),
    ]:
        params = list(mpc.get_editor_property(prop))
        if name not in [str(p.get_editor_property("parameter_name")) for p in params]:
            p = cls()
            p.set_editor_property("parameter_name", name)
            p.set_editor_property("default_value", default)
            mpc.set_editor_property(prop, params+[p])
    if not EAL.save_loaded_asset(mpc):
        raise RuntimeError("Could not save street time parameters")
    return mpc


def actor(name, cls):
    system = u.get_editor_subsystem(u.EditorActorSubsystem)
    a = next((a for a in system.get_all_level_actors() if a.get_actor_label() == name), None)
    if a:
        if not isinstance(a, cls):
            raise RuntimeError("Actor label conflict: " + name)
        return a
    a = system.spawn_actor_from_class(cls, u.Vector(0,0,500))
    a.set_actor_label(name)
    a.set_folder_path("SakuraDays/DayNight")
    return a


def frame(hours):
    return round((hours - 15) * SECONDS_PER_HOUR * FPS)


def channels(binding, cls, prop=None):
    track = binding.add_track(cls)
    if prop:
        track.set_property_name_and_path(prop, prop)
    section = track.add_section()
    section.set_range(0, END+1)
    return section.get_all_channels()


def key(channel, hours, val):
    channel.add_key(u.FrameNumber(frame(hours)), val, interpolation=u.MovieSceneKeyInterpolation.LINEAR)


def build(mpc, lamps, lumens):
    system = u.get_editor_subsystem(u.EditorActorSubsystem)
    actors = list(system.get_all_level_actors())
    sun, = [a for a in actors if isinstance(a,u.DirectionalLight) and a.get_actor_label()=="DirectionalLight"]
    sky, = [a for a in actors if isinstance(a,u.SkyLight)]
    moon = actor("Sakura_Moon", u.DirectionalLight)
    for light in [sun,sky,moon]:
        light.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    moon.set_actor_rotation(u.Rotator(pitch=-38,yaw=147),False)
    mc = moon.light_component
    mc.set_editor_property("atmosphere_sun_light_index",1)
    mc.set_editor_property("atmosphere_sun_light",True)
    mc.set_editor_property("light_source_angle",1.6)
    mc.set_cast_shadows(False)
    mc.set_light_color(u.LinearColor(.36,.51,1,1))
    mc.set_intensity(0)
    seq = asset("LS_SakuraStreet_DayNight",u.LevelSequence,u.LevelSequenceFactoryNew())
    # Rebuild only this authored sequence's channels. Object references to the asset persist.
    for b in seq.get_bindings():
        b.remove()
    for t in seq.get_tracks():
        seq.remove_track(t)
    seq.set_display_rate(u.FrameRate(FPS,1))
    seq.set_playback_start(0)
    seq.set_playback_end(END)
    spin = channels(seq.add_possessable(sun),u.MovieScene3DTransformTrack)
    pos = sun.get_actor_location()
    for c,v in zip(spin[:3],(pos.x,pos.y,pos.z)):
        c.set_default(v)
    spin[3].set_default(0.)
    for c in spin[6:9]:
        c.set_default(1.)
    sb = seq.add_possessable(sun.light_component)
    si, = channels(sb,u.MovieSceneFloatTrack,"Intensity")
    sc = channels(sb,u.MovieSceneColorTrack,"LightColor")
    sky_i, = channels(seq.add_possessable(sky.light_component),u.MovieSceneFloatTrack,"Intensity")
    moon_i, = channels(seq.add_possessable(mc),u.MovieSceneFloatTrack,"Intensity")
    bulbs = [channels(seq.add_possessable(a.light_component),u.MovieSceneFloatTrack,"Intensity")[0] for a in lamps]
    track = seq.add_track(u.MovieSceneMaterialParameterCollectionTrack)
    track.set_editor_property("mpc",mpc)
    section = track.add_section()
    section.set_range(0, END+1)
    rate = seq.get_tick_resolution()
    for hour,pitch,yaw,solar,rgb,sky_gain,lunar,glow in KEYS:
        for ch,v in [(spin[4],pitch),(spin[5],yaw),(si,solar),(sky_i,sky_gain),(moon_i,lunar)]:
            key(ch,hour,v)
        for ch,v in zip(sc,(*rgb,1)):
            key(ch,hour,v)
        for ch in bulbs:
            key(ch,hour,glow*lumens)
        tick = u.FrameNumber(round(frame(hour)*rate.numerator/(FPS*rate.denominator)))
        section.add_scalar_parameter_key("NightGlow",tick,glow,u.MovieSceneKeyInterpolation.LINEAR)
        sun_dir, moon_dir = towards_light(pitch,yaw), towards_light(-38,147)
        # The shader follows the stronger light through twilight instead of the sun underground.
        weight = min(1.,lunar/max(.001,lunar+solar))
        direction = [a*(1-weight)+b*weight for a,b in zip(sun_dir,moon_dir)]
        section.add_color_parameter_key("KeyDirection",tick,u.LinearColor(*direction,1),u.MovieSceneKeyInterpolation.LINEAR)
    clock = actor("Sakura_StreetClock",u.LevelSequenceActor)
    clock.set_sequence(seq)
    playback = clock.get_editor_property("playback_settings")
    playback.set_editor_property("auto_play",True)
    loops = playback.get_editor_property("loop_count")
    loops.set_editor_property("value",-1)
    playback.set_editor_property("loop_count",loops)
    clock.set_editor_property("playback_settings",playback)
    if not EAL.save_loaded_asset(seq,only_if_is_dirty=False):
        raise RuntimeError("Could not save cycle sequence")


def run():
    level = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world() or u.EditorLoadingAndSavingUtils.get_dirty_map_packages():
        raise RuntimeError("Run from a saved editor session with PIE stopped")
    if not level.load_level(MAP):
        raise RuntimeError("Cannot open Sakura Street")
    mpc = collection()
    import environment_art, night_lights, character_art
    report = {"garden":environment_art.apply()}
    lamps, report["night_lights"] = night_lights.install(mpc)
    report["characters"] = character_art.apply(mpc)
    build(mpc,lamps,night_lights.POOL_LUMENS)
    if not level.save_current_level():
        raise RuntimeError("Could not save Sakura Street")
    out = HERE.parents[2]/"Saved/DayNight"
    out.mkdir(parents=True,exist_ok=True)
    (out/"authoring.json").write_text(json.dumps(report,indent=2),encoding="utf-8")


if __name__ == "__main__":
    run()
