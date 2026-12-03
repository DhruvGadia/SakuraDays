"""Apply the painted spring assets to the saved street using Unreal Editor Python."""
import json
import sys
from pathlib import Path
import unreal as u

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(HERE.parent)]
MAP = "/Game/SakuraDays/Maps/L_SakuraStreet"
GARDEN = "/Game/SakuraDays/Environment/PaintedSpring/StreetGardens"
TAG = "SakuraDaysStreetGarden"


def street_gardens():
    from town_common import import_fbx
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    labels = {a.get_actor_label():a for a in actors.get_all_level_actors()}
    pigment = u.load_asset("/Game/SakuraDays/Environment/DayNight/Garden/M_GardenPigment")
    assert pigment
    def imported(name):
        path = ROOT/"SourceArt/PaintedSpring/PetalDrifts"/(name+".fbx")
        mesh = import_fbx(path,GARDEN,name)
        if not u.EditorAssetLibrary.save_loaded_asset(mesh):
            raise RuntimeError("Could not save " + name)
        return mesh
    scatter, hedge, pot = [imported(n) for n in ("SM_SweptPetals","SM_TeaGardenHedge","SM_HanaPrimroses")]
    def dress(name,mesh,pos,angle,scale):
        label = "Paint_"+name
        a = labels.get(label)
        if a and not a.actor_has_tag(TAG):
            raise RuntimeError("Unrelated actor at "+label)
        if not a:
            a = actors.spawn_actor_from_class(u.StaticMeshActor,u.Vector(*pos))
            a.set_actor_label(label)
            a.set_folder_path("SakuraDays/PaintedSpring")
            a.set_editor_property("tags",[TAG])
        a.modify()
        a.set_actor_location(u.Vector(*pos),False,False)
        a.set_actor_rotation(u.Rotator(yaw=angle),False)
        a.set_actor_scale3d(u.Vector(*scale))
        c = a.static_mesh_component
        c.set_static_mesh(mesh)
        c.set_material(0,pigment)
        c.set_collision_profile_name("NoCollision")
        c.set_cast_shadow(mesh!=scatter)

    count = 0
    for label,a in sorted(labels.items()):
        if not label.startswith("SD_Shrub"):
            continue
        comp = a.static_mesh_component
        if str(comp.get_collision_profile_name())!="NoCollision":
            continue
        comp.modify()
        comp.set_static_mesh(hedge)
        comp.set_material(0,pigment)
        count+=1
    if count==0:
        raise RuntimeError("Expected the existing garden hedges")
    # Local wind carries petals along the road edge and the lee side of the tree pits.
    # Offset the separate road/sidewalk arrangements above their actual surface heights.
    bounds = scatter.get_bounds().box_extent
    align = 90 if bounds.y>bounds.x else 0
    drifts = [
        (-110,-205,15.7,4,.82),(175,-115,.7,-7,1.12),(640,-320,15.7,6,.72),
        (1180,-103,.7,8,.91),(1660,-275,15.7,-6,.96),(2030,-120,.7,0,1.12),
        (2740,-266,15.7,2,1.0),(3000,-110,.7,7,.71),(4120,-288,15.7,-5,.9),
        (50,390,.7,6,.93),(370,576,15.7,-9,.88),(710,412,.7,2,.82),
        (2100,560,15.7,-3,1.0),(2460,400,.7,4,.79),(3920,580,15.7,0,1.10),
    ]
    for i,(x,y,z,angle,s) in enumerate(drifts):
        dress("PetalDrift_%02d"%i,scatter,(x,y,z),align+angle,(s,s,1))
    for i,(x,y,angle,s) in enumerate([(-139,-610,12,1.25),(-104,-638,107,.81),
                                       (67,-572,90,.94),(477,-600,52,1.06),
                                       (1403,-581,117,.85),(940,803,167,1.12),
                                       (3260,813,21,.82)]):
        dress("Primrose_%02d"%i,pot,(x,y,15),angle,(s,s,s))
    return {"tea_hedges":count,"drifts":len(drifts),"primrose_pots":7}


def apply():
    level=u.get_editor_subsystem(u.LevelEditorSubsystem)
    if u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world() or u.EditorLoadingAndSavingUtils.get_dirty_map_packages():
        raise RuntimeError("Run from a saved editor session with PIE stopped")
    if not level.load_level(MAP):
        raise RuntimeError("Could not open Sakura Street")
    import architecture, blossoms, hills
    report = {}
    for name, fn in [("buildings",architecture.apply),("hills",hills.apply),
                     ("cherries",blossoms.apply),("gardens",street_gardens)]:
        report[name] = fn()
        u.log("Painted spring: "+name+" applied")
    if not level.save_current_level():
        raise RuntimeError("Could not save Sakura Street")
    out=ROOT/"Saved/PaintedSpring"
    out.mkdir(exist_ok=True,parents=True)
    (out/"placement.json").write_text(json.dumps(report,indent=2),encoding="utf-8")


if __name__=="__main__":
    apply()
