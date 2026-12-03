"""Apply street-time cel shading to the playable character and Aoi in the loaded street.

Call apply(collection) after creating MPC_StreetTime. The caller saves the map.
Both characters retain their own texture graphs, alpha masks and animation setup.
"""
import unreal as u


DEST = '/Game/SakuraDays/Environment/DayNight/Characters'
PLAYER = '/Game/SakuraDays/Characters/BP_SakuraPlayer'
SOURCE_TAG = 'SakuraDays.CelSource'
RECIPE_TAG = 'SakuraDays.CelRecipe'
RECIPE = 'SpringInk01'
MEL = u.MaterialEditingLibrary
EAL = u.EditorAssetLibrary


def connect(source, output, dest, pin):
    if not MEL.connect_material_expressions(source, output, dest, pin):
        raise RuntimeError(f'Cel shading could not connect {source.get_name()} to {pin}')


def property_link(node, prop):
    if not MEL.connect_material_property(node, '', prop):
        raise RuntimeError(f'Cel shading could not connect {prop}')


def custom(mat, label, pins, code, x, y):
    node = MEL.create_material_expression(mat, u.MaterialExpressionCustom, x, y)
    inputs = []
    for pin in pins:
        arg = u.CustomInput()
        arg.set_editor_property('input_name', pin)
        inputs.append(arg)
    node.set_editor_property('inputs', inputs)
    node.set_editor_property('code', code)
    node.set_editor_property('description', label)
    node.set_editor_property('output_type', u.CustomMaterialOutputType.CMOT_FLOAT3)
    return node


def collection_input(mat, collection, name, y):
    node = MEL.create_material_expression(mat, u.MaterialExpressionCollectionParameter, 560, y)
    node.set_editor_property('collection', collection)
    node.set_editor_property('parameter_name', name)
    return node


def cel_material(source, collection):
    """Derive from the actual resolved input, including the HANA uniform."""
    if EAL.get_metadata_tag(source, RECIPE_TAG) == RECIPE:
        return source
    if not isinstance(source, u.Material):
        raise RuntimeError('Unexpected character material: ' + source.get_path_name())
    path = DEST + '/M_Cel_' + source.get_name().removeprefix('M_')
    if EAL.does_asset_exist(path):
        mat = u.load_asset(path)
        if (EAL.get_metadata_tag(mat, SOURCE_TAG) == source.get_path_name()
                and EAL.get_metadata_tag(mat, RECIPE_TAG) == RECIPE):
            return mat
        raise RuntimeError('An unrelated or incomplete material exists at ' + path)
    mat = EAL.duplicate_asset(source.get_path_name(), path)
    if not mat:
        raise RuntimeError('Could not derive character material from ' + source.get_path_name())
    prop = u.MaterialProperty.MP_BASE_COLOR
    albedo = MEL.get_material_property_input_node(mat, prop)
    output = MEL.get_material_property_input_node_output_name(mat, prop)
    if not albedo:
        raise RuntimeError('Missing base color in ' + source.get_path_name())

    normal = MEL.create_material_expression(mat, u.MaterialExpressionPixelNormalWS, 560, 220)
    direction = collection_input(mat, collection, 'KeyDirection', 360)
    night = collection_input(mat, collection, 'NightGlow', 520)
    # Facial linework is already painted into the licensed model's textures.
    # Keep its tonal range narrower than the cheek planes, cloth folds and hair.
    name = source.get_name().lower()
    if '_eye' in name or '_face' in name and '_skin' not in name:
        strength = 0.28
    elif '_skin' in name:
        strength = 0.66
    else:
        strength = 1.0
    code = """
float ndl = dot(normalize(SurfaceNormal.xyz), normalize(Direction.xyz + float3(0, 0, 0.00001)));
float edge = clamp(fwidth(ndl), 0.018, 0.07);
float mid = smoothstep(-0.08-edge, -0.08+edge, ndl);
float light = smoothstep(0.54-edge, 0.54+edge, ndl);
float3 shadow = lerp(float3(.51,.52,.66), float3(.55,.62,.77), saturate(Night));
float3 tone = lerp(lerp(shadow, float3(.84,.82,.86), mid), float3(1.045,1.015,.995), light);
return Pigment.rgb * lerp(float3(1,1,1), tone, STRENGTH);
""".replace('STRENGTH', str(strength))
    band = custom(mat, 'Painted light, half-tone and shadow', ['Pigment', 'SurfaceNormal', 'Direction', 'Night'],
                  code, 860, 100)
    connect(albedo, output, band, 'Pigment')
    connect(normal, '', band, 'SurfaceNormal')
    connect(direction, '', band, 'Direction')
    connect(night, '', band, 'Night')
    property_link(band, prop)

    # Replace the legacy, constant 0.24 ambient lift. Keep local lighting and
    # directional shadow maps active on the lit surface, including at dusk.
    fill = custom(mat, 'Daylight bounce', ['Paint', 'Night'],
                  'return Paint.rgb * lerp(.075, .002, saturate(Night));', 1190, 350)
    connect(band, '', fill, 'Paint')
    connect(night, '', fill, 'Night')
    property_link(fill, u.MaterialProperty.MP_EMISSIVE_COLOR)
    errors = MEL.recompile_material(mat)
    if errors:
        raise RuntimeError('Character material compilation failed: ' + str(errors))
    EAL.set_metadata_tag(mat, SOURCE_TAG, source.get_path_name())
    EAL.set_metadata_tag(mat, RECIPE_TAG, RECIPE)
    if not EAL.save_loaded_asset(mat, only_if_is_dirty=False):
        raise RuntimeError('Could not save ' + path)
    return mat


def apply(collection):
    """Return material coverage for both characters after binding the new assets."""
    actors = u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
    aoi = next((a for a in actors if a.get_actor_label() == 'P14_Aoi_HanaCafe'), None)
    if not aoi:
        raise RuntimeError('Missing Aoi in the loaded Sakura Street map')
    player_bp = u.load_asset(PLAYER)
    player_defaults = u.get_default_object(u.BlueprintEditorLibrary.generated_class(player_bp))
    targets = [('player', player_defaults), ('aoi', aoi)]
    assignments = {}
    for label, actor in targets:
        mesh = actor.mesh
        resolved = [mesh.get_material(i) for i in range(mesh.get_num_materials())]
        if not resolved or not all(resolved):
            raise RuntimeError('Incomplete source materials on ' + label)
        assignments[label] = [cel_material(src, collection) for src in resolved]

    report = {}
    for label, actor in targets:
        materials = assignments[label]
        if any(actor.mesh.get_material(i) != m for i, m in enumerate(materials)):
            if label == 'player':
                player_bp.modify()
            actor.modify()
            actor.mesh.modify()
            for i, mat in enumerate(materials):
                actor.mesh.set_material(i, mat)
            if label == 'player' and not EAL.save_loaded_asset(player_bp, only_if_is_dirty=False):
                raise RuntimeError('Could not save character materials on the player Blueprint')
        if not all(actor.mesh.get_material(i) == m for i, m in enumerate(materials)):
            raise RuntimeError('Character material assignment failed on ' + label)
        report[label] = [m.get_name() for m in materials]
    return report
