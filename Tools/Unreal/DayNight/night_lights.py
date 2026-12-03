"""Author street lighting against the loaded Sakura Street map and its time collection."""
import hashlib
import unreal as u

ASSETS = '/Game/SakuraDays/Environment/DayNight/Materials'
TAG = 'SakuraDaysNightPool'
POOL_LUMENS = 500.
LIB = u.MaterialEditingLibrary
EAL = u.EditorAssetLibrary
EMISSIVE = u.MaterialProperty.MP_EMISSIVE_COLOR
MATERIAL_SOURCE = 'SakuraDays.NightMaterialSource'


def glow_material(original, collection, parameter, role, color):
    # Duplicate the actual effective material, including actor-specific daylight grading.
    source_path = EAL.get_metadata_tag(original, MATERIAL_SOURCE) or original.get_path_name()
    key = hashlib.sha256(str((source_path, collection.get_path_name(), parameter, role, color)).encode()).hexdigest()[:12]
    path = ASSETS + '/M_' + role + '_' + key
    if EAL.does_asset_exist(path):
        mat = EAL.load_asset(path)
        if EAL.get_metadata_tag(mat, MATERIAL_SOURCE) != source_path:
            raise RuntimeError('Unexpected material at ' + path)
        return mat
    source = EAL.load_asset(source_path)
    if not isinstance(source, u.Material):
        raise RuntimeError('Expected a base material on this lamp or window: ' + source_path)
    mat = EAL.duplicate_asset(source_path, path)
    if not mat:
        raise RuntimeError('Could not duplicate ' + source_path)
    day = LIB.get_material_property_input_node(mat, EMISSIVE)
    day_pin = LIB.get_material_property_input_node_output_name(mat, EMISSIVE)
    alpha = LIB.create_material_expression(mat, u.MaterialExpressionCollectionParameter, -600, 500)
    alpha.set_editor_property('collection', collection)
    alpha.set_editor_property('parameter_name', parameter)
    tint = LIB.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -600, 340)
    tint.set_editor_property('constant', u.LinearColor(*color, 1.))
    target = tint
    if role == 'DistantSkyline':
        # This single vertex-painted, unlit diorama needs its own blue-hour response.
        if not day:
            raise RuntimeError('Distant skyline is missing its painted emissive output')
        target = LIB.create_material_expression(mat, u.MaterialExpressionMultiply, -390, 340)
        assert LIB.connect_material_expressions(day, day_pin, target, 'A')
        assert LIB.connect_material_expressions(tint, '', target, 'B')
    blend = LIB.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -140, 400)
    blend.set_editor_property('const_a', 0.)
    if day:
        assert LIB.connect_material_expressions(day, day_pin, blend, 'A')
    assert LIB.connect_material_expressions(target, '', blend, 'B')
    assert LIB.connect_material_expressions(alpha, '', blend, 'Alpha')
    assert LIB.connect_material_property(blend, '', EMISSIVE)
    errors = LIB.recompile_material(mat)
    if errors:
        raise RuntimeError('Night lighting shader failed: ' + str(errors))
    EAL.set_metadata_tag(mat, MATERIAL_SOURCE, source_path)
    if not EAL.save_loaded_asset(mat):
        raise RuntimeError('Could not save ' + path)
    return mat


def pool(subsystem, existing, lamp, component, offset):
    label = 'NightPool_' + lamp.get_actor_label()
    point = existing.get(label)
    if point and not (isinstance(point, u.PointLight) and point.actor_has_tag(TAG)):
        raise RuntimeError('Light label is already used: ' + label)
    pos = u.MathLibrary.transform_location(component.get_world_transform(), u.Vector(*offset))
    if not point:
        point = subsystem.spawn_actor_from_class(u.PointLight, pos)
        point.set_actor_label(label)
        point.set_editor_property('tags', [TAG])
        point.set_folder_path('SakuraDays/DayNight/StreetLights')
    point.modify()
    point.set_actor_location(pos, False, False)
    light = point.light_component
    light.modify()
    light.set_mobility(u.ComponentMobility.MOVABLE)
    light.set_editor_property('intensity_units', u.LightUnits.LUMENS)
    light.set_editor_property('cast_shadows', False)
    light.set_editor_property('attenuation_radius', 575.)
    light.set_editor_property('source_radius', 14.)
    light.set_light_color(u.LinearColor(1., .63, .34, 1.))
    light.set_intensity(0.)
    return point


def install(collection, parameter='NightGlow'):
    """Return ordered lamp light actors to animate and a report of mapped slots."""
    subsystem = u.get_editor_subsystem(u.EditorActorSubsystem)
    if u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world().get_name() != 'L_SakuraStreet':
        raise RuntimeError('Night fixtures require the loaded Sakura Street map')
    actors = sorted(subsystem.get_all_level_actors(), key=lambda a: a.get_actor_label())
    existing = {a.get_actor_label(): a for a in actors}
    fixtures, coverage = [], {}
    warm = ((.64, .31, .11), (.50, .31, .17), (.58, .37, .20))
    for actor in actors:
        label = actor.get_actor_label()
        for component in actor.get_components_by_class(u.StaticMeshComponent):
            mesh = component.static_mesh
            if not mesh:
                continue
            name = mesh.get_name()
            slots = {}
            lamp_offset = None
            if name.startswith('SM_House'):
                tint = warm[hashlib.sha256(label.encode()).digest()[0] % len(warm)]
                slots = {'m_glass_blue': ('HouseWindow', tint),
                         'm_glass_reflection': ('HouseReflection', tuple(v * 1.15 for v in tint))}
            elif name == 'SM_Cafe01':
                slots = {'m_cafe_glass': ('CafeWindow', (.86,.42,.145)),
                         'm_cafe_reflection': ('CafeReflection', (.94,.51,.21)),
                         'm_cafe_lamp': ('LampGlass', (2.10,1.18,.51))}
                # The assembled FBX includes the terrace lamp at Blender (+4.1,-3.1)m.
                lamp_offset = (310.,410.,278.)
            elif name == 'SM_Cafe_StreetLamp':
                slots = {'m_cafe_lamp': ('LampGlass', (2.10,1.18,.51))}
                lamp_offset = (0.,0.,278.)
            elif name == 'SM_RamenShop_Assembled':
                slots = {'m_town_glass': ('ShopWindow', (.71,.34,.13)),
                         'm_town_reflection': ('ShopReflection', (.80,.43,.19))}
            elif name == 'SM_SakuraTownHorizon':
                slots = {str(mesh.static_materials[0].material_slot_name).lower():
                         ('DistantSkyline', (.038,.070,.15))}
            if not slots:
                continue
            matched = {}
            for i, entry in enumerate(mesh.static_materials):
                slot = str(entry.material_slot_name).lower()
                if slot in slots:
                    role, tint = slots[slot]
                    derived = glow_material(component.get_material(i), collection, parameter, role, tint)
                    if component.get_material(i) != derived:
                        actor.modify()
                        component.modify()
                        component.set_material(i, derived)
                    matched[slot] = derived.get_path_name()
            if set(matched) != set(slots):
                raise RuntimeError(f'{label}: missing authored fixture slots {set(slots) - set(matched)}')
            coverage[label] = matched
            if lamp_offset is not None:
                fixtures.append(pool(subsystem, existing, actor, component, lamp_offset))
    if not fixtures or not any('m_glass_blue' in slots for slots in coverage.values()):
        raise RuntimeError('No street lamps or residential glazing found')
    return fixtures, {'materials_by_actor': coverage, 'lamp_light_count': len(fixtures),
                      'illuminated_house_count': sum('m_glass_blue' in slots for slots in coverage.values()),
                      'pool_lumens': POOL_LUMENS, 'casts_dynamic_shadows': False}
