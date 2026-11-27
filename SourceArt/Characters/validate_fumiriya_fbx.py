"""Standalone FBX round-trip and skin/morph checks using bundled Blender only."""
import bpy
import json
from pathlib import Path
from mathutils import Vector

root=Path(__file__).resolve().parent/'SakuradaFumiriya'
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
bpy.ops.import_scene.fbx(filepath=str(root/'SK_SakuradaFumiriya.fbx'), use_anim=False)
meshes=[o for o in bpy.context.scene.objects if o.type=='MESH']
rig=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
bpy.context.view_layer.update()
report={'armatures':sum(o.type=='ARMATURE' for o in bpy.context.scene.objects), 'bone_count':len(rig.data.bones), 'meshes':[]}
for obj in meshes:
    unweighted=sum(not any(g.weight>0 for g in v.groups) for v in obj.data.vertices)
    keys=[k.name for k in obj.data.shape_keys.key_blocks] if obj.data.shape_keys else []
    report['meshes'].append({'name':obj.name,'vertices':len(obj.data.vertices),'unweighted_vertices':unweighted,'armature_modifier':any(m.type=='ARMATURE' and m.object==rig for m in obj.modifiers),'morphs':keys})
    assert unweighted==0, obj.name
    assert any(m.type=='ARMATURE' and m.object==rig for m in obj.modifiers), obj.name
face=next(o for o in meshes if o.data.shape_keys)
keys=face.data.shape_keys.key_blocks
assert 'Blink' in keys and 'Joy' in keys
report['blink_max_displacement_m']=max((a.co-b.co).length for a,b in zip(keys['Basis'].data,keys['Blink'].data))
assert 0 < report['blink_max_displacement_m'] < .04, 'Blink deforms beyond the eyelid region; check neutral Basis scale'
points=[o.matrix_world @ v.co for o in meshes for v in o.data.vertices]
report['neutral_height_m']=max(p.z for p in points)-min(p.z for p in points)
assert abs(report['neutral_height_m']-1.75)<.02, report['neutral_height_m']
deform=next(o for o in meshes if 'Body' in o.name)
deps=bpy.context.evaluated_depsgraph_get()
before=[v.co.copy() for v in deform.evaluated_get(deps).data.vertices]
bone=rig.pose.bones['J_Bip_L_LowerArm']; bone.rotation_mode='XYZ'; bone.rotation_euler.x=.5
bpy.context.view_layer.update()
after=[v.co.copy() for v in deform.evaluated_get(deps).data.vertices]
report['forearm_pose_max_vertex_displacement_m']=max((a-b).length for a,b in zip(after,before))
assert report['forearm_pose_max_vertex_displacement_m']>.005
report['status']='PASS: FBX reimport, all vertices weighted, armature binding, facial morph deltas, pose deformation'
(root/'fbx_validation.json').write_text(json.dumps(report,indent=2),encoding='utf8')
print(json.dumps({k:v for k,v in report.items() if k!='meshes'},indent=2))
