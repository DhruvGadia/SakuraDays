"""Place the two-row 歩行者優先 asphalt marking on Sakura Street's café approach."""
from pathlib import Path
import math
import unreal as u

MAP = '/Game/SakuraDays/Maps/L_SakuraStreet'
DEST = '/Game/SakuraDays/Environment/RoadPaint'
LABEL = 'RoadPaint_PedestrianPriority_Cafe'
TAG = 'SakuraDays.PedestrianPriority'
LIB = u.EditorAssetLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()


def paint_material():
    name = 'M_PedestrianPriority'
    if LIB.does_asset_exist(f'{DEST}/{name}'):
        material = LIB.load_asset(f'{DEST}/{name}')
        if not material.get_editor_property('two_sided'):
            material.modify()
            material.set_editor_property('two_sided', True)
            u.MaterialEditingLibrary.recompile_material(material)
            assert LIB.save_loaded_asset(material)
        return material
    source = Path(u.Paths.project_dir()).resolve() / 'SourceArt/Environment/RoadPaint/T_PedestrianPriority.png'
    texture_path = f'{DEST}/{source.stem}'
    if not LIB.does_asset_exist(texture_path):
        task = u.AssetImportTask()
        task.filename = str(source)
        task.destination_path = DEST
        task.automated = True
        task.replace_existing = False
        task.save = True
        task.factory = u.TextureFactory()
        TOOLS.import_asset_tasks([task])
    texture = LIB.load_asset(texture_path)
    if not texture:
        raise RuntimeError('Missing asphalt marking texture')
    mat = TOOLS.create_asset(name, DEST, u.Material, u.MaterialFactoryNew())
    mat.set_editor_property('blend_mode', u.BlendMode.BLEND_MASKED)
    mat.set_editor_property('two_sided', True)
    mel = u.MaterialEditingLibrary
    sample = mel.create_material_expression(mat, u.MaterialExpressionTextureSample, -350, 0)
    sample.texture = texture
    assert mel.connect_material_property(sample, 'RGB', u.MaterialProperty.MP_BASE_COLOR)
    assert mel.connect_material_property(sample, 'A', u.MaterialProperty.MP_OPACITY_MASK)
    rough = mel.create_material_expression(mat, u.MaterialExpressionConstant, -180, 200)
    rough.set_editor_property('r', 0.9)
    assert mel.connect_material_property(rough, '', u.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(mat)
    assert LIB.save_loaded_asset(mat)
    return mat


def orient(plane, actor, length_cm, width_cm):
    # Derive the engine plane's UV basis from its mesh. U increases to the
    # driver's right (+Y), and texture top is ahead of the driver (+X).
    verts, _, _, uvs, _ = u.ProceduralMeshLibrary.get_section_from_static_mesh(plane, 0, 0)
    corners = {(round(uv.x, 4), round(uv.y, 4)): v for v, uv in zip(verts, uvs)}
    right = corners[1, 0] - corners[0, 0]
    up = corners[0, 0] - corners[0, 1]
    # Assign each local mesh axis the required road dimension.
    sx = (abs(right.x) * width_cm + abs(up.x) * length_cm) / (right.x**2 + up.x**2)
    sy = (abs(right.y) * width_cm + abs(up.y) * length_cm) / (right.y**2 + up.y**2)
    if right.x * up.y - right.y * up.x > 0:
        sx = -sx
    yaw = 90 - math.degrees(math.atan2(right.y * sy, right.x * sx))
    actor.set_actor_rotation(u.Rotator(pitch=0, yaw=yaw, roll=0), False)
    actor.set_actor_scale3d(u.Vector(sx, sy, 1))
    transform = actor.get_actor_transform()
    for (x, y), vertex in corners.items():
        p = u.MathLibrary.transform_location(transform, vertex) - actor.get_actor_location()
        if abs(p.x - (0.5-y)*length_cm) > 0.1 or abs(p.y - (x-0.5)*width_cm) > 0.1:
            raise RuntimeError(f'Unexpected world coordinates for UV {(x, y)}: {p}')


def build():
    if u.EditorLoadingAndSavingUtils.get_dirty_map_packages():
        raise RuntimeError('Save pending map edits before running road paint placement')
    levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
    assert levels.load_level(MAP)
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    existing = {a.get_actor_label(): a for a in actors.get_all_level_actors()}
    actor = existing.get(LABEL)
    if actor and not actor.actor_has_tag(TAG):
        raise RuntimeError(f'Another actor already uses {LABEL}')
    material = paint_material()
    plane = LIB.load_asset('/Engine/BasicShapes/Plane')
    if not actor:
        actor = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(340, 0, 1.4))
        actor.set_actor_label(LABEL)
        actor.set_editor_property('tags', [TAG])
    actor.modify()
    actor.set_folder_path('SakuraDays/Street/RoadPaint')
    actor.set_actor_location(u.Vector(340, 0, 1.4), False, False)
    component = actor.static_mesh_component
    component.set_static_mesh(plane)
    component.set_material(0, material)
    component.set_collision_profile_name('NoCollision')
    component.set_editor_property('can_ever_affect_navigation', False)
    component.set_cast_shadow(False)
    orient(plane, actor, length_cm=390, width_cm=205)
    assert str(component.get_collision_profile_name()) == 'NoCollision'
    assert levels.save_current_level()
    u.log('ROAD_PAINT_SAVED: 歩行者優先, +X approach, width 205 cm, length 390 cm')


if __name__ == '__main__':
    build()
