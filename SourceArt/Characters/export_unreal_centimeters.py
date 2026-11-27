"""Bake centimeter rest lengths and the mannequin-facing axis into the FBX data."""
from pathlib import Path
import math
import bpy
from mathutils import Matrix

folder = Path(__file__).resolve().parent / 'SakuradaFumiriya'
bpy.ops.wm.open_mainfile(filepath=str(folder / 'SakuradaFumiriya.blend'))
rig = next(o for o in bpy.context.scene.objects if o.type == 'ARMATURE')
meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH' and
          any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers)]
assert len(meshes) == 3
conversion = Matrix.Scale(100, 4) @ Matrix.Rotation(math.pi, 4, 'Z')
bpy.ops.object.select_all(action='DESELECT')
for obj in [rig] + meshes:
    change = obj.matrix_world.inverted() @ conversion @ obj.matrix_world
    if obj == rig:
        obj.data.transform(change)
    else:
        obj.data.transform(change, shape_keys=True)
    obj.select_set(True)
bpy.context.view_layer.objects.active = rig
bpy.context.scene.unit_settings.system = 'METRIC'
bpy.context.scene.unit_settings.scale_length = .01
bpy.ops.export_scene.fbx(filepath=str(folder / 'SK_SakuradaFumiriyaCM.fbx'),
    use_selection=True, object_types={'MESH','ARMATURE'}, axis_forward='-Z', axis_up='Y',
    use_mesh_modifiers=False, bake_anim=False, add_leaf_bones=False, path_mode='STRIP')
