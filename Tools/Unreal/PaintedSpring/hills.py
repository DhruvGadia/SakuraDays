"""Place painted, depth-separated hills around the retained original village."""
from pathlib import Path
import sys
import hashlib

import unreal as u


HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[2]/"SourceArt/PaintedSpring/Hills"
DEST = "/Game/SakuraDays/Environment/PaintedSpring/Hills"
EAL = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary


def orchard_material(source):
    """Paint only the eight crown colours authored in the village FBX."""
    tag = "SakuraDays.OrchardPaintSource"
    source_path = EAL.get_metadata_tag(source, tag) or source.get_path_name()
    colours = ("648667", "819B6E", "688C72", "85A17A",
               "68856F", "78947B", "9B899A", "BE9DAC")
    # FBX pipelines can preserve encoded vertex bytes or convert colour space.
    # Match the small imported palette exactly, so roofs, terrain and windows keep
    # the original emissive value throughout the day/night cycle.
    keys = set()
    for swatch in colours:
        rgb = [int(swatch[i:i + 2], 16) / 255. for i in (0, 2, 4)]
        for channels in (rgb,
                         [((v+.055)/1.055)**2.4 for v in rgb],
                         [1.055*v**(1/2.4)-.055 for v in rgb]):
            r, g, b = [round(v * 255.) for v in channels]
            keys.add((r << 16) | (g << 8) | b)
    foliage = " || ".join("id == %du" % k for k in sorted(keys))
    shader = """
uint3 bytes = (uint3)round(saturate(Palette.rgb)*255.);
uint id = (bytes.r << 16) | (bytes.g << 8) | bytes.b;
if (!(SWATCHES)) return Light.rgb;
float3 p = P.xyz-Origin.xyz;
float r = length(p.xy);
float2 uv = float2(atan2(p.y,p.x)*8700.+r*.22, p.z+r*.13);
float broad = .5+.24*sin(uv.x*.018+sin(uv.y*.027))+.23*sin(uv.y*.024-uv.x*.011);
float2 tile = uv/float2(124.,94.);
tile.x += .39*sin(tile.y*.61);
float2 cell = floor(tile);
float2 h = frac(float2(dot(cell,float2(.1031,.2137)), dot(cell,float2(.3197,.1793))));
h = frac((h+4.73)*(h.yx+2.35)*13.97);
float2 q = frac(tile)-.5-(h-.5)*.28;
q.y += (.4*h.x-.31)*q.x;
float2 d = q/float2(.29,.135);
float2 e = (q-float2(.20,.15))/float2(.17,.09);
float edge = min(dot(d,d),dot(e,e));
float aa = clamp(fwidth(edge),.07,.45);
float mark = 1.-smoothstep(.79-aa,1.+aa,edge);
float3 wash = lerp(float3(.70,.75,.86),float3(1.24,1.18,1.02),
                   smoothstep(.19,.75,broad));
float sunward = smoothstep(.25,.69,broad+.25*(h.y-.5));
float3 pigment = lerp(float3(.72,.80,.88),float3(1.56,1.38,1.10),sunward);
return Light.rgb*wash*lerp(float3(1.,1.,1.),pigment,mark);
""".replace("SWATCHES", foliage)
    version = hashlib.sha256((source_path+shader).encode()).hexdigest()[:12]
    path = DEST+"/M_OrchardWash_"+version
    if EAL.does_asset_exist(path):
        material = EAL.load_asset(path)
        if EAL.get_metadata_tag(material, tag) != source_path:
            raise RuntimeError("Unexpected material at "+path)
        return material
    material = EAL.duplicate_asset(source_path, path)
    if not material:
        raise RuntimeError("Could not copy the active village material")
    emissive = u.MaterialProperty.MP_EMISSIVE_COLOR
    original = MEL.get_material_property_input_node(material, emissive)
    pin = MEL.get_material_property_input_node_output_name(material, emissive)
    if not original:
        raise RuntimeError("Expected a day/night emissive input on "+source_path)
    node = MEL.create_material_expression(material, u.MaterialExpressionCustom, 500, 0)
    bindings = [("Light", original, pin)]
    for name, kind, y in (("Palette",u.MaterialExpressionVertexColor,180),
                          ("P",u.MaterialExpressionWorldPosition,315),
                          ("Origin",u.MaterialExpressionActorPositionWS,445)):
        expr = MEL.create_material_expression(material,kind,200,y)
        bindings.append((name,expr,""))
    inputs = []
    for name, _, _ in bindings:
        item = u.CustomInput()
        item.set_editor_property("input_name",name)
        inputs.append(item)
    node.set_editor_property("inputs",inputs)
    node.set_editor_property("code",shader)
    node.set_editor_property("output_type",u.CustomMaterialOutputType.CMOT_FLOAT3)
    node.set_editor_property("description","Paired leaf strokes on orchard crowns")
    for name, expr, output in bindings:
        assert MEL.connect_material_expressions(expr,output,node,name)
    assert MEL.connect_material_property(node,"",emissive)
    if MEL.recompile_material(material):
        raise RuntimeError("Could not compile orchard paint")
    EAL.set_metadata_tag(material,tag,source_path)
    if not EAL.save_loaded_asset(material,only_if_is_dirty=False):
        raise RuntimeError("Could not save "+path)
    return material


def woodland_material():
    path = DEST+"/M_SatoyamaPaint"
    if EAL.does_asset_exist(path):
        return EAL.load_asset(path)
    name = "T_WoodlandGouache"
    if not EAL.does_asset_exist(DEST+"/"+name):
        task = u.AssetImportTask()
        task.filename = str(SOURCE/(name+".png"))
        task.destination_name, task.destination_path = name, DEST
        task.automated, task.replace_existing, task.save = True, False, True
        task.factory = u.TextureFactory()
        u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    tex = EAL.load_asset(DEST+"/"+name)
    if not isinstance(tex,u.Texture2D):
        raise RuntimeError("Woodland paint texture failed to import")
    mat = u.AssetToolsHelpers.get_asset_tools().create_asset(
        "M_SatoyamaPaint",DEST,u.Material,u.MaterialFactoryNew())
    mat.set_editor_property("two_sided",True)
    mat.set_editor_property("shading_model",u.MaterialShadingModel.MSM_UNLIT)
    sample = MEL.create_material_expression(mat,u.MaterialExpressionTextureSample,-620,0)
    sample.set_editor_property("texture",tex)
    night = MEL.create_material_expression(mat,u.MaterialExpressionCollectionParameter,-620,240)
    night.set_editor_property("collection",EAL.load_asset("/Game/SakuraDays/Environment/DayNight/MPC_StreetTime"))
    night.set_editor_property("parameter_name","NightGlow")
    paint = MEL.create_material_expression(mat,u.MaterialExpressionCustom,-300,0)
    pins = []
    for label in ("Ink","Dusk"):
        pin = u.CustomInput()
        pin.set_editor_property("input_name",label)
        pins.append(pin)
    paint.set_editor_property("inputs",pins)
    paint.set_editor_property("output_type",u.CustomMaterialOutputType.CMOT_FLOAT3)
    # Warm low-angle wash gives way to indigo moonlight behind the town.
    paint.set_editor_property("code","float t=saturate(Dusk); float e=t*t*(3.-2.*t); "
                            "return Ink.rgb*.315*lerp(float3(1.,1.,1.),float3(.035,.068,.15),e)"
                            "*(1.+t*(1.-t)*float3(.48,-.08,-.32));")
    assert MEL.connect_material_expressions(sample,"RGB",paint,"Ink")
    assert MEL.connect_material_expressions(night,"",paint,"Dusk")
    assert MEL.connect_material_property(paint,"",u.MaterialProperty.MP_EMISSIVE_COLOR)
    if MEL.recompile_material(mat) or not EAL.save_loaded_asset(mat,only_if_is_dirty=False):
        raise RuntimeError("Could not compile and save the painted ridge material")
    return mat


def apply():
    sys.path.insert(0,str(HERE.parent))
    from town_common import import_fbx
    system = u.get_editor_subsystem(u.EditorActorSubsystem)
    actors = {a.get_actor_label():a for a in system.get_all_level_actors()}
    town = actors["Residential_TownHorizon"]
    comp = town.static_mesh_component
    old = comp.get_material(0)
    if not old or comp.static_mesh.get_name() not in ("SM_SakuraTownHorizon","SM_SatoyamaVillage"):
        raise RuntimeError("Unexpected town horizon in this map")
    EAL.make_directory(DEST)
    village, ridges = [import_fbx(SOURCE/(n+".fbx"),DEST,n)
                       for n in ("SM_SatoyamaVillage","SM_PaintedForestRidges")]
    if not (11000<village.get_bounds().box_extent.x<12200 and 24000<ridges.get_bounds().box_extent.x<25500):
        raise RuntimeError("Horizon FBX sizes do not match the town")
    for mesh in (village,ridges):
        if not EAL.save_loaded_asset(mesh):
            raise RuntimeError("Could not save "+mesh.get_name())
    paint = woodland_material()
    label = "PaintedSpring_ForestRidges"
    a = actors.get(label)
    if a and not a.actor_has_tag("SakuraDaysPaintedRidges"):
        raise RuntimeError("Unowned ridge actor")
    if not a:
        a = system.spawn_actor_from_class(u.StaticMeshActor,town.get_actor_location())
        a.set_actor_label(label)
        a.set_editor_property("tags",["SakuraDaysPaintedRidges"])
        a.set_folder_path("SakuraDays/PaintedSpring")
    a.modify()
    a.set_actor_transform(town.get_actor_transform(),False,False)
    c = a.static_mesh_component
    c.modify()
    c.set_static_mesh(ridges)
    c.set_material(0,paint)
    c.set_collision_profile_name("NoCollision")
    c.set_cast_shadow(False)
    town.modify()
    comp.modify()
    comp.set_static_mesh(village)
    orchard = orchard_material(old)
    comp.set_material(0,orchard)
    return {"ridge_bands":3,"paint_texture_px":[4096,1024],"ridge_radius_metres":[117,181,246],
            "ridge_material":paint.get_path_name(),"near_village_material":orchard.get_path_name()}
