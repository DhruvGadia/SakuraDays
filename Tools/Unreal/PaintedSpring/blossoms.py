"""Use the street's original rose crowns; keep the painted atlas recipe available."""
from pathlib import Path

import unreal as u


DEST = "/Game/SakuraDays/Environment/PaintedSpring/Blossoms"
WIND = "/Game/SakuraDays/Environment/Foliage/Sakura/Prompt12/Materials/r_3c1d065b6c/M_Sakura_Blossom_Wind"
STREET_CROWN = "/Game/SakuraDays/Environment/AnimeRefinement/Pass2/M_Anime_f5817154e756282d"
TIME = "/Game/SakuraDays/Environment/DayNight/MPC_StreetTime"
ATLAS = Path(__file__).resolve().parents[3] / "SourceArt/PaintedSpring/Blossoms/T_SakuraPaintedSprays.png"
LIB = u.MaterialEditingLibrary
EAL = u.EditorAssetLibrary


def texture():
    name = ATLAS.stem
    path = DEST + "/" + name
    if EAL.does_asset_exist(path):
        return u.load_asset(path)
    task = u.AssetImportTask()
    task.filename, task.destination_path, task.destination_name = str(ATLAS), DEST, name
    task.automated, task.replace_existing, task.save = True, False, False
    task.factory = u.TextureFactory()
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    atlas, = [obj for obj in task.get_objects() if isinstance(obj, u.Texture2D)]
    atlas.set_editor_property("srgb", True)
    # Retain the coverage of the finer twigs and petal notches as the crowns switch LOD.
    atlas.set_editor_property("do_scale_mips_for_alpha_coverage", True)
    atlas.set_editor_property("alpha_coverage_thresholds", u.Vector4(0, 0, 0, .32))
    if not EAL.save_loaded_asset(atlas):
        raise RuntimeError("Could not save painted spray atlas")
    return atlas


def pin(mat, cls, x, y):
    return LIB.create_material_expression(mat, cls, x, y)


def custom(mat, title, inputs, code, x, y):
    expr = pin(mat, u.MaterialExpressionCustom, x, y)
    pins = []
    for name in inputs:
        p = u.CustomInput()
        p.set_editor_property("input_name", name)
        pins.append(p)
    expr.set_editor_property("inputs", pins)
    expr.set_editor_property("description", title)
    expr.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    expr.set_editor_property("code", code)
    for name, (src, output) in inputs.items():
        if not LIB.connect_material_expressions(src, output, expr, name):
            raise RuntimeError("Could not wire " + title + "/" + name)
    return expr


def painted_material():
    path = DEST + "/M_Sakura_PaintedCrowns"
    atlas = texture()
    if EAL.does_asset_exist(path):
        material = u.load_asset(path)
        if EAL.get_metadata_tag(material, "SakuraDays.PaintedSprays") == "1":
            return material
        raise RuntimeError("Unexpected material at " + path)
    mat = EAL.duplicate_asset(WIND, path)
    prop = u.MaterialProperty
    sample = LIB.get_material_property_input_node(mat, prop.MP_OPACITY_MASK)
    if not isinstance(sample, u.MaterialExpressionTextureSample):
        raise RuntimeError("Expected the V2 card atlas in the opacity mask")
    sample.set_editor_property("texture", atlas)
    mat.set_editor_property("opacity_mask_clip_value", .32)
    mat.set_editor_property("tangent_space_normal", False)
    position = pin(mat, u.MaterialExpressionWorldPosition, -660, 650)
    centre = pin(mat, u.MaterialExpressionObjectPositionWS, -660, 800)
    # One soft light volume shared by all the cards in the crown, with raised
    # lobes for flowering sprays. Individual flat quads would otherwise pop
    # between bright pink and dark purple at every angle.
    normal = custom(mat, "Clouds of spring blossom",
                    {"P": (position, ""), "Centre": (centre, "")}, """
float3 local = P.xyz - Centre.xyz;
float2 lobes = float2(sin(local.y*.029 + local.z*.018), cos(local.x*.027 - local.z*.023));
return normalize(float3(local.xy*.70+lobes*23., max(19.,local.z*.65+53.+16.*lobes.x)));
""", -210, 670)
    base = LIB.get_material_property_input_node(mat, prop.MP_BASE_COLOR)
    night = pin(mat, u.MaterialExpressionCollectionParameter, -640, 975)
    night.set_editor_property("collection", u.load_asset(TIME))
    night.set_editor_property("parameter_name", "NightGlow")
    pigment = custom(mat, "Cool rose undersides and peach tips",
                     {"Ink": (base, ""), "P": (position, ""), "Centre": (centre, ""), "Night": (night, "")}, """
float3 q = (P.xyz-Centre.xyz)*.014;
float wash = smoothstep(-.55,.68, .64*sin(q.x+q.z*.62)+.40*sin(q.y*1.8-q.x*.69)+.16*cos(q.z*2.1));
float3 color = Ink.rgb*lerp(float3(.78,.73,.87),float3(1.06,1.015,.96),wash);
return color*lerp(float3(1,1,1),float3(.78,.77,.88),saturate(Night));
""", -200, 975)
    fill = custom(mat, "Soft daylight bounce",
                  {"Paint": (pigment, ""), "Night": (night, "")},
                  "return Paint.rgb * lerp(.038,.003,saturate(Night));", 150, 1080)
    for source, output in [(normal, prop.MP_NORMAL), (pigment, prop.MP_BASE_COLOR), (fill, prop.MP_EMISSIVE_COLOR)]:
        if not LIB.connect_material_property(source, "", output):
            raise RuntimeError("Cannot connect painted crown " + str(output))
    if LIB.recompile_material(mat):
        raise RuntimeError("Cannot compile the painted sakura material")
    EAL.set_metadata_tag(mat, "SakuraDays.PaintedSprays", "1")
    if not EAL.save_loaded_asset(mat):
        raise RuntimeError("Cannot save the painted sakura material")
    return mat


def apply():
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    if world.get_name() != "L_SakuraStreet":
        raise RuntimeError("Load Sakura Street before painting the trees")
    mat = u.load_asset(STREET_CROWN)
    if not isinstance(mat, u.Material):
        raise RuntimeError("Missing original street blossom material: " + STREET_CROWN)
    trees = []
    for actor in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors():
        for comp in actor.get_components_by_class(u.StaticMeshComponent):
            mesh = comp.static_mesh
            if not mesh or not mesh.get_name().startswith("SM_Sakura_") or not mesh.get_name().endswith("_LOD0"):
                continue
            slots = [i for i, slot in enumerate(mesh.static_materials)
                     if "blossom" in str(slot.material_slot_name).lower()
                     or slot.material_interface and "blossom" in slot.material_interface.get_name().lower()]
            if len(slots) != 1:
                raise RuntimeError("Unexpected blossom slots on " + mesh.get_name())
            i, = slots
            if comp.get_material(i) != mat:
                actor.modify()
                comp.modify()
                comp.set_material(i, mat)
            trees.append(actor.get_actor_label())
    if not trees:
        raise RuntimeError("No V2 street trees received the painted material")
    return {"trees": sorted(trees), "tree_count": len(trees), "material": mat.get_path_name()}
