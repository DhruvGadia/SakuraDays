"""Original low-poly HANA errand prop. Run with Blender --background --python."""
from pathlib import Path
import bpy

OUT = Path(__file__).resolve().parent / 'TeaParcel'
OUT.mkdir(exist_ok=True)
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
bpy.context.scene.unit_settings.system = 'METRIC'
bpy.context.scene.unit_settings.scale_length = 1

def mat(name, color):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)
    m.use_nodes = True
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (*color, 1)
    p.inputs['Roughness'].default_value = .88
    return m

paper = mat('M_Parcel_Kraft', (.55, .36, .18))
ribbon = mat('M_Parcel_SakuraRibbon', (.48, .11, .19))
label = mat('M_Parcel_CreamLabel', (.93, .87, .72))
ink = mat('M_Parcel_Ink', (.09, .13, .10))
parts = []

def cube(name, loc, dimensions, material, bevel=0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(material)
    if bevel:
        mod = obj.modifiers.new('Soft paper edges', 'BEVEL')
        mod.width = bevel
        mod.segments = 2
        bpy.ops.object.modifier_apply(modifier=mod.name)
    parts.append(obj)

cube('WrappedTeaBox', (0, 0, .14), (.42, .32, .28), paper, .008)
cube('RibbonCross', (0, 0, .142), (.045, .324, .284), ribbon, .002)
cube('RibbonLong', (0, 0, .143), (.424, .04, .286), ribbon, .002)
cube('DeliveryLabel', (.105, .04, .284), (.14, .17, .003), label)
bpy.ops.object.text_add(location=(.105, .04, .286))
text = bpy.context.object
text.name = 'HANA_TEA_Label'
text.data.body = 'HANA\nTEA'
text.data.align_x = 'CENTER'
text.data.align_y = 'CENTER'
text.data.size = .03
text.data.extrude = .0003
text.data.materials.append(ink)
bpy.ops.object.convert(target='MESH')
parts.append(bpy.context.object)
bpy.ops.object.select_all(action='DESELECT')
for obj in parts:
    obj.select_set(True)
bpy.context.view_layer.objects.active = parts[0]
bpy.ops.object.join()
obj = bpy.context.object
obj.name = 'SM_HanaTeaParcel'
bpy.context.scene.cursor.location = (0, 0, 0)
bpy.ops.object.origin_set(type='ORIGIN_CURSOR')
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(island_margin=.03)
bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'HanaTeaParcel.blend'))
bpy.ops.export_scene.fbx(filepath=str(OUT/'SM_HanaTeaParcel.fbx'), use_selection=True,
    object_types={'MESH'}, apply_unit_scale=True, axis_forward='-Y', axis_up='Z',
    bake_anim=False, mesh_smooth_type='FACE')
print('TEA_PARCEL_COMPLETE', tuple(obj.dimensions))
