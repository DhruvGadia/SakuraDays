"""Apply the painted garden pass to the already-loaded Sakura Street map."""
import hashlib
from pathlib import Path
import sys

import unreal


ROOT = Path(__file__).resolve().parents[3]
DEST = '/Game/SakuraDays/Environment/DayNight/Garden'
EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
TAG = 'SakuraDaysPaintedGarden'


def custom(material, bindings, code, x=650):
    node = MEL.create_material_expression(material, unreal.MaterialExpressionCustom, x, 0)
    pins = []
    for name in bindings:
        pin = unreal.CustomInput()
        pin.set_editor_property('input_name', name)
        pins.append(pin)
    node.set_editor_property('inputs', pins)
    node.set_editor_property('output_type', unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    node.set_editor_property('code', code)
    for name, (source, output) in bindings.items():
        if not MEL.connect_material_expressions(source, output, node, name):
            raise RuntimeError('Could not connect material pin '+name)
    return node


def connect(node, prop):
    if not MEL.connect_material_property(node, '', prop):
        raise RuntimeError('Could not connect '+str(prop))


def finish(mat):
    MEL.recompile_material(mat)
    if not EAL.save_loaded_asset(mat, only_if_is_dirty=False):
        raise RuntimeError('Could not save '+mat.get_name())
    return mat


# Broad washes and directional dry-brush strokes. World units keep the scale
# consistent on façade modules with different local UVs.
BRUSH = """
float2 q = float2(P.x + .74*P.y, P.z + .47*P.y);
float wash = sin(q.x*.028+sin(q.y*.04))*cos(q.y*.033-q.x*.011);
float stroke = sin(q.y*.37+q.x*.045+2.2*sin(q.x*.036));
float accent = smoothstep(.50,.86,stroke) * smoothstep(-.30,.75,wash);
return max(0,C.rgb*(.995+.045*wash+.026*accent) +
       float3(.008,.004,.0005)*accent);
"""


def painted(base):
    if base.get_path_name().startswith(DEST+'/M_Wash_'):
        return base
    key = hashlib.sha1(base.get_path_name().encode()).hexdigest()[:12]
    path = DEST+'/M_Wash_'+key
    if EAL.does_asset_exist(path):
        return EAL.load_asset(path)
    material = EAL.duplicate_asset(base.get_path_name(), path)
    prop = unreal.MaterialProperty.MP_BASE_COLOR
    old = MEL.get_material_property_input_node(material, prop)
    output = MEL.get_material_property_input_node_output_name(material, prop)
    if not old:
        raise RuntimeError('Missing base color on '+base.get_name())
    position = MEL.create_material_expression(material, unreal.MaterialExpressionWorldPosition, 300, -200)
    result = custom(material, {'C': (old, output), 'P': (position, '')}, BRUSH)
    connect(result, prop)
    EAL.set_metadata_tag(material, 'SakuraDays.SourceMaterial', base.get_path_name())
    return finish(material)


def garden_material(name, water=False):
    path = DEST+'/'+name
    if EAL.does_asset_exist(path):
        return EAL.load_asset(path)
    material = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        name, DEST, unreal.Material, unreal.MaterialFactoryNew())
    if water:
        position = MEL.create_material_expression(material, unreal.MaterialExpressionWorldPosition, -400, -160)
        origin = MEL.create_material_expression(material, unreal.MaterialExpressionActorPositionWS, -400, 0)
        time = MEL.create_material_expression(material, unreal.MaterialExpressionTime, -400, 160)
        result = custom(material, {'P':(position,''), 'Origin':(origin,''), 'T':(time,'')}, """
float2 xy = (P.xy-Origin.xy);
float radial = length(xy);
float angle = radial*.30 - T*2.7 + .12*sin(xy.y*.21 + T*.45);
float ring = smoothstep(.81,.98,cos(angle))*smoothstep(0,5,radial);
float drift = sin(xy.y*.18+sin(xy.x*.08-T*.44)+T*.65)*.5+.5;
float3 jade = lerp(float3(.036,.125,.127),float3(.068,.226,.207),drift);
return jade + ring * float3(.085,.135,.124) * smoothstep(39,12,radial);
""", x=-100)
    else:
        material.set_editor_property('two_sided',True)
        result = MEL.create_material_expression(material, unreal.MaterialExpressionVertexColor, -260, 0)
    connect(result, unreal.MaterialProperty.MP_BASE_COLOR)
    for prop, value, y in [(unreal.MaterialProperty.MP_ROUGHNESS, .42 if water else .91, 220),
                           (unreal.MaterialProperty.MP_SPECULAR, .28 if water else .13, 320)]:
        scalar = MEL.create_material_expression(material, unreal.MaterialExpressionConstant, -180, y)
        scalar.set_editor_property('r',value)
        connect(scalar, prop)
    return finish(material)


def apply():
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    if world.get_path_name().split('.')[0] != '/Game/SakuraDays/Maps/L_SakuraStreet':
        raise RuntimeError('Load Sakura Street before applying its garden art.')
    unreal_tools = str(ROOT/'Tools/Unreal')
    if unreal_tools not in sys.path:
        sys.path.insert(0,unreal_tools)
    from town_common import import_fbx
    subsystem = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    actors = {a.get_actor_label(): a for a in subsystem.get_all_level_actors()}
    fbx_dir = ROOT / 'SourceArt/Environment/GardenWater'
    EAL.make_directory(DEST)
    iris, basin = [import_fbx(fbx_dir/(n+'.fbx'),DEST,n) for n in ('SM_IrisBorder','SM_GardenTsukubai')]
    # The bowl is a small static object. Its mesh accurately blocks the stone
    # and bamboo without filling the open space under the spout.
    basin.get_editor_property('body_setup').set_editor_property(
        'collision_trace_flag', unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    for mesh in (iris,basin):
        if not EAL.save_loaded_asset(mesh, only_if_is_dirty=False):
            raise RuntimeError('Failed to save '+mesh.get_name())
    pigment = garden_material('M_GardenPigment')
    water = garden_material('M_GardenWater', water=True)
    disk = unreal.load_asset('/Engine/BasicShapes/Cylinder')

    def place(label,mesh,material,xyz,scale=(1,1,1),yaw=0,solid=False):
        label = 'SD_GardenArt_'+label
        actor = actors.get(label)
        if actor and not actor.actor_has_tag(TAG):
            raise RuntimeError('Reserved garden actor label '+label)
        if actor is None:
            actor = subsystem.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(*xyz))
            actor.set_actor_label(label)
            actor.set_editor_property('tags',[TAG])
        actor.modify()
        actor.set_folder_path('SakuraDays/GardenArt')
        actor.set_actor_location(unreal.Vector(*xyz),False,False)
        actor.set_actor_rotation(unreal.Rotator(yaw=yaw),False)
        actor.set_actor_scale3d(unreal.Vector(*scale))
        comp = actor.static_mesh_component
        comp.set_static_mesh(mesh)
        comp.set_material(0,material)
        comp.set_collision_profile_name('BlockAll' if solid else 'NoCollision')
        comp.set_cast_shadow(mesh != disk)
        return actor

    # Loose drifts beneath walls, offset from the entrance paths, grates and tactile strip.
    ext = iris.get_bounds().box_extent
    align = 0 if ext.x > ext.y else 90
    beds = [(1295,-547,15,.79,6),(1450,-552,15,.80,-9),(2440,-549,15,1,3),
            (2995,-550,15,.78,172),(4050,-550,15,1,-5),(496,813,15,.85,8),
            (1700,810,15,.87,170),(2750,814,15,.89,-7),(3900,807,15,.82,3),
            (-1310,-239,16,1,4),(-2050,-240,16,.87,169),(-2595,-259,16,.82,-6),
            (-3130,-261,16,.93,3),(-2020,583,16,.86,178),(-3180,597,16,.89,2),
            (-3700,594,16,.92,-6),(-3873,490,16,.7,85)]
    for i,(x,y,z,s,yaw) in enumerate(beds):
        place('Iris%02d'%i,iris,pigment,(x,y,z),(s,s,s),yaw+align)
    # Stone rim and animated surface share the basin centre and respond to scene lights.
    for name,x,y,z in [('Courtyard',-3850,382,18),('Shrine',5350,424,105)]:
        place(name+'Basin',basin,pigment,(x,y,z),solid=True)
        place(name+'Water',disk,water,(x,y,z+37.8),(.78,.78,.003))

    flat = {'Prototype_Road','Prototype_LeftSidewalk','Prototype_RightSidewalk','SD_Cafe_Apron',
            'Residential_SharedSurface','Residential_GardenApron'}
    count = 0
    for label,actor in actors.items():
        if not isinstance(actor,unreal.StaticMeshActor):
            continue
        comp = actor.static_mesh_component
        for i,base in enumerate(comp.get_materials()):
            if not isinstance(base,unreal.Material):
                continue
            path = EAL.get_metadata_tag(base,'SakuraDays.SourceMaterial') or base.get_path_name()
            identity = path.lower().split('/')[-1]
            if not (label in flat or 'plaster' in identity or 'housesiding' in identity):
                continue
            mat = painted(base)
            if mat != base:
                comp.modify()
                comp.set_material(i,mat)
            count += 1
    return {'iris_borders':len(beds),'water_basins':2,'water_material':water.get_path_name(),
            'painted_surface_slots':count,'garden_example_cm':[-3850,382,18]}
