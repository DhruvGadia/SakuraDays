"""Import only new P14 character assets. Does not replace any pawn or save maps."""
import json
import traceback
from pathlib import Path
import unreal

ROOT=Path(unreal.Paths.project_dir())
SRC=ROOT/'SourceArt/Characters/SakuradaFumiriya'
DEST='/Game/SakuraDays/Characters/FumiriyaCM'
SHARED='/Game/SakuraDays/Characters/Fumiriya'
OUT=ROOT/'Saved/Prompt14'
OUT.mkdir(parents=True,exist_ok=True)
REPORT={'status':'running','created':[]}
AT=unreal.AssetToolsHelpers.get_asset_tools()
EAL=unreal.EditorAssetLibrary

def task(filename,path,name,options=None):
    t=unreal.AssetImportTask()
    for key,value in dict(filename=str(filename),destination_path=path,destination_name=name,automated=True,replace_existing=False,save=True).items():
        t.set_editor_property(key,value)
    if options: t.set_editor_property('options',options)
    AT.import_asset_tasks([t])
    REPORT['created']+=list(t.get_editor_property('imported_object_paths'))
    return [unreal.load_asset(p) for p in t.get_editor_property('imported_object_paths')]

def make_material(entry,textures):
    name='M_'+entry['name']
    path=SHARED+'/Materials/'+name
    if EAL.does_asset_exist(path): return unreal.load_asset(path)
    mat=AT.create_asset(name,SHARED+'/Materials',unreal.Material,unreal.MaterialFactoryNew())
    mat.set_editor_property('two_sided',entry['double_sided'])
    if entry['alpha_mode']!='OPAQUE':
        mat.set_editor_property('blend_mode',unreal.BlendMode.BLEND_MASKED)
        mat.set_editor_property('opacity_mask_clip_value',.333 if entry['alpha_mode']=='BLEND' else entry['alpha_cutoff'])
    lib=unreal.MaterialEditingLibrary
    sample=lib.create_material_expression(mat,unreal.MaterialExpressionTextureSample,-600,0)
    sample.set_editor_property('texture',textures[entry['base_color_texture']])
    sample.set_editor_property('sampler_type',unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    tint=lib.create_material_expression(mat,unreal.MaterialExpressionConstant3Vector,-600,220)
    c=entry['base_color_factor_linear']; tint.set_editor_property('constant',unreal.LinearColor(c[0],c[1],c[2],1))
    mul=lib.create_material_expression(mat,unreal.MaterialExpressionMultiply,-350,0)
    lib.connect_material_expressions(sample,'RGB',mul,'A'); lib.connect_material_expressions(tint,'',mul,'B')
    lib.connect_material_property(mul,'',unreal.MaterialProperty.MP_BASE_COLOR)
    if entry['alpha_mode']!='OPAQUE':lib.connect_material_property(sample,'A',unreal.MaterialProperty.MP_OPACITY_MASK)
    rough=lib.create_material_expression(mat,unreal.MaterialExpressionConstant,-200,240); rough.set_editor_property('r',.9)
    lib.connect_material_property(rough,'',unreal.MaterialProperty.MP_ROUGHNESS)
    spec=lib.create_material_expression(mat,unreal.MaterialExpressionConstant,-200,320); spec.set_editor_property('r',.1)
    lib.connect_material_property(spec,'',unreal.MaterialProperty.MP_SPECULAR)
    lib.recompile_material(mat); EAL.save_loaded_asset(mat)
    REPORT['created'].append(mat.get_path_name())
    return mat

try:
    mesh_path=DEST+'/SK_SakuradaFumiriya'
    if EAL.does_asset_exist(mesh_path):
        mesh=unreal.load_asset(mesh_path)
    else:
        opts=unreal.FbxImportUI()
        for key,value in dict(import_mesh=True,import_as_skeletal=True,
                mesh_type_to_import=unreal.FBXImportType.FBXIT_SKELETAL_MESH,
                automated_import_should_detect_type=False,import_animations=False,
                import_materials=False,import_textures=False,create_physics_asset=True).items():
            opts.set_editor_property(key,value)
        skeletal_options=opts.get_editor_property('skeletal_mesh_import_data')
        for key,value in dict(import_morph_targets=True,convert_scene=True,
                convert_scene_unit=True,force_front_x_axis=True,import_uniform_scale=1.0).items():
            skeletal_options.set_editor_property(key,value)
        results=task(SRC/'SK_SakuradaFumiriyaCM.fbx',DEST,'SK_SakuradaFumiriya',opts)
        mesh=next(a for a in results if isinstance(a,unreal.SkeletalMesh))
    manifest=json.loads((SRC/'material_manifest.json').read_text())
    textures={}
    for entry in manifest:
        filename=entry['base_color_texture']
        if filename in textures:continue
        name='T_'+Path(filename).stem
        path=SHARED+'/Textures/'+name
        tex=unreal.load_asset(path) if EAL.does_asset_exist(path) else next(a for a in task(SRC/'Textures'/filename,SHARED+'/Textures',name) if isinstance(a,unreal.Texture2D))
        tex.set_editor_property('srgb',True); EAL.save_loaded_asset(tex); textures[filename]=tex
    materials={e['name']:make_material(e,textures) for e in manifest}
    slots=mesh.get_editor_property('materials')
    slot_report=[]
    for i,slot in enumerate(slots):
        name=str(slot.get_editor_property('imported_material_slot_name'))
        if name not in materials:name=str(slot.get_editor_property('material_slot_name'))
        if name not in materials:raise RuntimeError('No material manifest entry for '+name)
        slot.set_editor_property('material_interface',materials[name])
        slots[i]=slot
        slot_report.append({'index':i,'slot':name,'material':materials[name].get_path_name()})
    mesh.set_editor_property('materials',slots)
    EAL.save_loaded_asset(mesh)
    REPORT.update(status='imported_pending_animation_validation',mesh=mesh.get_path_name(),skeleton=mesh.get_editor_property('skeleton').get_path_name(),materials=slot_report)
    try:REPORT['morphs']=[m.get_name() for m in mesh.get_editor_property('morph_targets')]
    except Exception as err:REPORT['morph_inspection_note']=str(err)
except Exception:
    REPORT.update(status='error',error=traceback.format_exc())
    unreal.log_error(REPORT['error'])
finally:
    (OUT/'character_import.json').write_text(json.dumps(REPORT,indent=2),encoding='utf8')
    unreal.log('P14_CHARACTER_IMPORT '+json.dumps(REPORT))
