"""Convert the CC0 VRoid beta sample using only Blender's bundled import/export.

Run with Blender --background --factory-startup --python this_file.py.
The VRM original is preserved. Its glTF core carries skin weights and morphs;
VRM spring-bone physics and MToon runtime shader are not imported.
"""
import bpy
import json
import math
import struct
import bmesh
from pathlib import Path
from mathutils import Vector

ROOT = Path(__file__).resolve().parent / 'SakuradaFumiriya'
src = ROOT / 'Sakurada_Fumiriya.vrm'
raw = src.read_bytes()
jlen = struct.unpack_from('<I', raw, 12)[0]
doc = json.loads(raw[20:20+jlen])
assert doc['extensions']['VRM']['meta']['licenseName'] == 'CC0'
(ROOT / 'vrm_metadata.json').write_text(json.dumps(doc['extensions']['VRM'], indent=2), encoding='utf8')
# SakuraDays adaptation: natural chestnut hair in place of the purple underlayer.
for material in doc['materials']:
    if 'HAIR' in material['name']:
        material['pbrMetallicRoughness']['baseColorFactor']=[.24,.105,.055,1]
doc['extensionsRequired'] = [e for e in doc.get('extensionsRequired', []) if e != 'VRM']
if not doc['extensionsRequired']:
    del doc['extensionsRequired']
js = json.dumps(doc, separators=(',', ':')).encode()
js += b' ' * ((-len(js)) % 4)
tail = raw[20+jlen:]
glb = ROOT / 'Sakurada_Fumiriya.glb'
glb.write_bytes(struct.pack('<III', 0x46546c67, 2, 20+len(js)+len(tail)) + struct.pack('<II', len(js), 0x4e4f534a) + js + tail)
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
bpy.ops.import_scene.gltf(filepath=str(glb))
meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH' and any(m.type=='ARMATURE' for m in o.modifiers)]
rig = next(o for o in bpy.context.scene.objects if o.type == 'ARMATURE')
rig.name = 'SakuradaFumiriya_Rig'
for obj in meshes:
    if obj.name == 'Body':
        tie_slots={i for i,s in enumerate(obj.material_slots) if s.material and 'AccessoryNeck' in s.material.name}
        bm=bmesh.new(); bm.from_mesh(obj.data)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in tie_slots], context='FACES')
        bm.to_mesh(obj.data); bm.free()

# Scale geometry, morph deltas, and bone positions together in source meters.
# Imported VRoid objects have identity object transforms; validate rather than
# silently applying a second transform to a future source revision.
bpy.context.view_layer.update()
for obj in meshes+[rig]:
    assert all(abs(v-1)<1e-5 for v in obj.scale), obj.name
    assert obj.location.length<1e-5, obj.name
height=max((o.matrix_world @ v.co).z for o in meshes for v in o.data.vertices)
scale=1.75/height
for obj in meshes:
    if obj.data.shape_keys:
        for key in obj.data.shape_keys.key_blocks:
            for vertex in key.data: vertex.co *= scale
        # FBX exports the mesh datablock as the neutral Basis. Editing the
        # shape-key Basis does not synchronize these raw vertices in Blender.
        # Keep both representations identical or the neutral face exports at
        # its old height while every facial morph uses the scaled height.
        for vertex, basis_vertex in zip(obj.data.vertices, obj.data.shape_keys.key_blocks[0].data):
            vertex.co = basis_vertex.co
    else:
        for vertex in obj.data.vertices: vertex.co *= scale
bpy.context.view_layer.objects.active=rig
bpy.ops.object.mode_set(mode='EDIT')
for bone in rig.data.edit_bones:
    bone.head*=scale; bone.tail*=scale
bpy.ops.object.mode_set(mode='OBJECT')
for group in doc['extensions']['VRM']['blendShapeMaster']['blendShapeGroups']:
    for binding in group.get('binds', []):
        if binding['mesh'] == 0 and binding['weight'] == 100:
            for obj in meshes:
                if obj.data.shape_keys:
                    key = obj.data.shape_keys.key_blocks.get('target_' + str(binding['index']))
                    if key: key.name = group['name']
texdir = ROOT / 'Textures'
texdir.mkdir(exist_ok=True)
for image in bpy.data.images:
    if image.size[0] > 0 and image.type == 'IMAGE':
        image.filepath_raw = str(texdir / (bpy.path.clean_name(image.name) + '.png'))
        image.file_format = 'PNG'
        image.save()
manifest=[]
for mat in doc['materials']:
    pbr=mat.get('pbrMetallicRoughness', {})
    tid=pbr.get('baseColorTexture', {}).get('index')
    texname=doc['images'][doc['textures'][tid]['source']].get('name') if tid is not None else None
    manifest.append({'name':mat['name'], 'base_color_texture':texname+'.png' if texname else None, 'base_color_factor_linear':pbr.get('baseColorFactor',[1,1,1,1]), 'alpha_mode':mat.get('alphaMode','OPAQUE'), 'alpha_cutoff':mat.get('alphaCutoff',.5), 'double_sided':mat.get('doubleSided',False)})
(ROOT / 'material_manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
for mat in bpy.data.materials:
    if mat.use_nodes:
        for node in mat.node_tree.nodes:
            if node.type == 'BSDF_PRINCIPLED':
                node.inputs['Roughness'].default_value = .9
                node.inputs['Metallic'].default_value = 0
                node.inputs['Specular IOR Level'].default_value = .15

report = {'blender': bpy.app.version_string,
    'adaptation':'SakuraDays casual: necktie removed, warm chestnut hair, 1.75m height',
    'scale_from_original':scale,
    'metadata': doc['extensions']['VRM']['meta'],
    'humanoid': {b['bone']:doc['nodes'][b['node']]['name'] for b in doc['extensions']['VRM']['humanoid']['humanBones']},
    'bones': [b.name for b in rig.data.bones],
    'meshes': [{'name':o.name, 'vertices':len(o.data.vertices), 'triangles':sum(len(p.vertices)-2 for p in o.data.polygons), 'morphs':[k.name for k in o.data.shape_keys.key_blocks] if o.data.shape_keys else [], 'materials':[s.material.name for s in o.material_slots]} for o in meshes],
    'materials': [{'name':m.name, 'images':[n.image.name for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image]} for m in bpy.data.materials if m.use_nodes]}
(ROOT / 'conversion_report.json').write_text(json.dumps(report, indent=2), encoding='utf8')
bpy.ops.object.select_all(action='DESELECT')
for obj in meshes + [rig]: obj.select_set(True)
bpy.context.view_layer.objects.active = rig
for obj in meshes:
    if obj.data.shape_keys:
        assert max((v.co-k.co).length for v,k in zip(obj.data.vertices,obj.data.shape_keys.key_blocks[0].data)) < 1e-6
bpy.ops.export_scene.fbx(filepath=str(ROOT / 'SK_SakuradaFumiriya.fbx'), use_selection=True, object_types={'ARMATURE','MESH'}, add_leaf_bones=False, bake_anim=False, use_mesh_modifiers=False, path_mode='COPY', embed_textures=False, axis_forward='-Z', axis_up='Y')

# Neutral studio preview, keeping source rig and mesh transforms intact.
def camera(name, pos, target, ortho):
    data=bpy.data.cameras.new(name); ob=bpy.data.objects.new(name,data); bpy.context.collection.objects.link(ob)
    ob.location=pos; ob.rotation_euler=(Vector(target)-ob.location).to_track_quat('-Z','Y').to_euler(); data.type='ORTHO'; data.ortho_scale=ortho
    bpy.context.scene.camera=ob
    return ob
scene=bpy.context.scene
scene.render.engine='CYCLES'; scene.cycles.samples=24
scene.render.resolution_x=1000; scene.render.resolution_y=1200; scene.render.resolution_percentage=100
scene.world.color=(.65,.65,.65)
scene.view_settings.view_transform='Standard'
for name,loc,power,size in [('Key',(2,4,5),350,4),('Fill',(-3,1,3),170,3)]:
    data=bpy.data.lights.new(name,'AREA'); data.energy=power; data.shape='DISK'; data.size=size
    ob=bpy.data.objects.new(name,data); bpy.context.collection.objects.link(ob); ob.location=loc; ob.rotation_euler=(Vector((0,0,1))-ob.location).to_track_quat('-Z','Y').to_euler()
bpy.context.view_layer.update()
points=[o.matrix_world @ Vector(corner) for o in meshes for corner in o.bound_box]
lo=Vector(tuple(min(p[i] for p in points) for i in range(3))); hi=Vector(tuple(max(p[i] for p in points) for i in range(3)))
print('BOUNDS',list(lo),list(hi))
center=(lo+hi)/2
camera('PreviewFront', (center.x,4,center.z), center, 2.45)
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / 'SakuradaFumiriya.blend'))
scene.render.filepath=str(ROOT / 'preview_front.png'); bpy.ops.render.render(write_still=True)
camera('PreviewFace',(0,3,hi.z-.18),(0,0,hi.z-.18),.6)
scene.render.filepath=str(ROOT / 'preview_face.png'); bpy.ops.render.render(write_still=True)
print('CHARACTER_CONVERSION_COMPLETE', ROOT)
