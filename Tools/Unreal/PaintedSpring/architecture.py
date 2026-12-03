"""Apply painted architectural surfaces to the loaded L_SakuraStreet level."""
from collections import Counter
import hashlib
from pathlib import Path

import unreal as u


ROOT = Path(__file__).resolve().parents[3]
DEST = '/Game/SakuraDays/Environment/PaintedSpring/Architecture'
EAL = u.EditorAssetLibrary
LIB = u.MaterialEditingLibrary
BASE = u.MaterialProperty.MP_BASE_COLOR
TAG = 'SakuraDays.PaintedArchitecture'

# R collects broad pools of pigment, G holds bristle marks, B is the paper grain.
# Each surface filters the same original painted sheet at its own physical scale.
SURFACES = {
    'Plaster': ('''float2 uv = float2(P.x + .93*P.y, P.z + .11*P.y)/360.;''', '''
float foot = 1.-smoothstep(18.,120.,P.z-O.z);
float pigment = .58*wash.r + .32*wash.g + .10*wash.b;
float3 warm = float3(1.12,1.065,.94);
float3 cool = float3(.78,.85,.91);
float3 body = C.rgb * lerp(cool,warm,smoothstep(.24,.74,pigment));
return body * lerp(1.,.89+.12*wash.r,foot) + float3(.014,.009,.004)*wash.g;
'''),
    'Siding': ('''float2 uv = float2(P.x + .93*P.y, P.z)/float2(360.,185.);''', '''
float z = (P.z-O.z)/16.;
float course = floor(z);
float aa = max(fwidth(z),.012);
float lip = smoothstep(.03-aa,.075+aa,frac(z));
float edge = (1.-smoothstep(.075,.19,frac(z)))*lip;
float shift = frac(sin(course*127.1)*4375.51);
return C.rgb*(.79+.12*lip+.11*wash.r+.065*shift+.11*edge)
    * lerp(float3(.92,.98,1.09),float3(1.07,1.03,.92),wash.g);
'''),
    'Timber': ('''float2 uv = float2(P.x + .91*P.y+.17*P.z,P.z+.11*P.y)/float2(113.,430.);''', '''
float grain = smoothstep(.25,.78,wash.g*.55+wash.r*.45);
return C.rgb*lerp(float3(.76,.68,.63),float3(1.30,1.13,.95),grain)
    +float3(.024,.014,.007)*wash.b;
'''),
    'Roof': ('''float2 uv = float2(P.x+.13*P.z,P.y+.53*P.z)/260.;''', '''
float row = (P.z-O.z)/13.;
float fracRow = frac(row);
float aa = max(.013,fwidth(row));
float visible = saturate(1.-3.*aa);
float seam = (1.-smoothstep(.02,.12+aa,fracRow))*visible;
float glint = smoothstep(.69,.90,fracRow)*(1.-smoothstep(.91,1.,fracRow))*visible;
float3 slate = lerp(float3(.78,.90,1.05),float3(1.16,1.09,1.04),wash.r);
return C.rgb*slate*(.93+.15*wash.g-.19*seam+.09*glint)
    +float3(.009,.014,.021)*wash.g;
'''),
    'Canvas': ('''float2 uv = float2(P.x+.7*P.y,P.z+.45*P.y)/145.;''', '''
float bleaching = smoothstep(.26,.80,wash.r*.63+wash.g*.37);
return C.rgb*lerp(float3(.90,.76,.79),float3(1.15,1.03,.96),bleaching)
    +float3(.032,.015,.010)*bleaching;
'''),
}


def brush_texture():
    path = DEST+'/T_BrushWash'
    if EAL.does_asset_exist(path):
        return EAL.load_asset(path)
    task = u.AssetImportTask()
    task.filename = str(ROOT/'SourceArt/PaintedSpring/Architecture/T_BrushWash.png')
    task.destination_path = DEST
    task.destination_name = 'T_BrushWash'
    task.automated = True
    task.replace_existing = False
    task.save = False
    task.factory = u.TextureFactory()
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    texture = next(obj for obj in task.get_objects() if isinstance(obj,u.Texture2D))
    texture.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_MASKS)
    texture.set_editor_property('srgb',False)
    if not EAL.save_loaded_asset(texture,only_if_is_dirty=False):
        raise RuntimeError('Could not save the painted pigment texture')
    return texture


def role(slot):
    for word, kind in [('plaster','Plaster'),('siding','Siding'),('timber','Timber'),
                       ('wood','Timber'),('roof','Roof'),('rose','Canvas'),
                       ('awning','Canvas'),('noren','Canvas')]:
        if word in slot.lower():
            return kind


def paint(source, kind, pigment):
    if EAL.get_metadata_tag(source,TAG):
        return source
    coord, finish = SURFACES[kind]
    key = hashlib.sha256((source.get_path_name()+kind+coord+finish).encode()).hexdigest()[:12]
    path = DEST+'/M_'+kind+'_'+key
    if EAL.does_asset_exist(path):
        existing = EAL.load_asset(path)
        if EAL.get_metadata_tag(existing,TAG) != key:
            raise RuntimeError('Unexpected asset at '+path)
        return existing
    mat = EAL.duplicate_asset(source.get_path_name(),path)
    original = LIB.get_material_property_input_node(mat,BASE)
    pin = LIB.get_material_property_input_node_output_name(mat,BASE)
    if not original:
        raise RuntimeError('Missing painted input on '+source.get_name())
    pos = LIB.create_material_expression(mat,u.MaterialExpressionWorldPosition,400,160)
    origin = LIB.create_material_expression(mat,u.MaterialExpressionActorPositionWS,400,300)
    texture = LIB.create_material_expression(mat,u.MaterialExpressionTextureObject,400,440)
    texture.set_editor_property('texture',pigment)
    texture.set_editor_property('sampler_type',u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    node = LIB.create_material_expression(mat,u.MaterialExpressionCustom,710,50)
    inputs = []
    bindings = [('C',original,pin),('P',pos,''),('O',origin,''),('Brush',texture,'')]
    for name,_,_ in bindings:
        arg = u.CustomInput()
        arg.set_editor_property('input_name',name)
        inputs.append(arg)
    node.set_editor_property('inputs',inputs)
    node.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT3)
    node.set_editor_property('description',kind+' pigment')
    node.set_editor_property('code',coord+'\nfloat3 wash = Texture2DSample(Brush,BrushSampler,uv).rgb;\n'+finish)
    for name,other,output in bindings:
        if not LIB.connect_material_expressions(other,output,node,name):
            raise RuntimeError('Missing architecture input '+name)
    if not LIB.connect_material_property(node,'',BASE):
        raise RuntimeError('Could not connect '+path)
    errors = LIB.recompile_material(mat)
    if errors:
        raise RuntimeError(str(errors))
    EAL.set_metadata_tag(mat,TAG,key)
    EAL.set_metadata_tag(mat,'SakuraDays.SourceMaterial',source.get_path_name())
    if not EAL.save_loaded_asset(mat,only_if_is_dirty=False):
        raise RuntimeError('Could not save '+path)
    return mat


def apply():
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    if world.get_path_name().split('.')[0] != '/Game/SakuraDays/Maps/L_SakuraStreet':
        raise RuntimeError('Open L_SakuraStreet before applying architecture materials')
    EAL.make_directory(DEST)
    texture = brush_texture()
    counts = Counter()
    buildings = set()
    for actor in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors():
        if not isinstance(actor,u.StaticMeshActor):
            continue
        comp = actor.static_mesh_component
        mesh = comp.static_mesh
        if not mesh or not mesh.get_name().startswith(('SM_House','SM_Cafe01','SM_RamenShop')):
            continue
        for i,slot in enumerate(mesh.static_materials):
            kind = role(str(slot.material_slot_name))
            if not kind:
                continue
            source = comp.get_material(i)
            if not isinstance(source,u.Material):
                raise RuntimeError('Unsupported surface on '+actor.get_actor_label()+' '+str(slot.material_slot_name))
            result = paint(source,kind,texture)
            if result != source:
                comp.modify()
                comp.set_material(i,result)
            counts[kind] += 1
            buildings.add(actor.get_actor_label())
    if set(SURFACES) != set(counts):
        raise RuntimeError('Missing architectural surface: '+str(set(SURFACES)-set(counts)))
    return {'buildings':len(buildings),'slots_by_finish':dict(counts),'painted_mask':texture.get_path_name()}
