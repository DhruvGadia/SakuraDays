"""Add the first HANA café interaction to the existing street, non-destructively.

Run through Run-Script.ps1 after build_cafe_gameplay.py. Existing environment,
lighting, cameras, input assets and project defaults are untouched. The anime
player mode is assigned only after a successful saved candidate PIE report.
"""
import hashlib
import json
import runpy
import shutil
import traceback
from pathlib import Path
import unreal as u

ROOT = Path(u.Paths.project_dir()).resolve()
OUT = ROOT / 'Saved/Prompt14'
MAP = '/Game/SakuraDays/Maps/L_SakuraStreet'
DEST = '/Game/SakuraDays/Gameplay/Cafe'
SKIN = '/Game/SakuraDays/Characters/FumiriyaCM/SK_SakuradaFumiriya'
IDLE = '/Game/SakuraDays/Characters/FumiriyaCM/Animations/SD_MM_Idle'
MODE = '/Game/SakuraDays/Blueprints/BP_SakuraGameMode'
MANAGER = '/Game/SakuraDays/NPC/BP_CafeInteraction'
TAG = 'SakuraDaysPrompt14Cafe_v1'
EAL, MEL = u.EditorAssetLibrary, u.MaterialEditingLibrary
AT = u.AssetToolsHelpers.get_asset_tools()
REPORT = {'status': 'preparing', 'created_assets': [], 'actors': {}, 'errors': [],
          'project_defaults_changed': False}


def require(value, message):
    if not value:
        raise RuntimeError(message)
    return value


def save(asset):
    require(EAL.save_loaded_asset(asset, only_if_is_dirty=False), 'Save failed: ' + asset.get_path_name())


def own(asset):
    EAL.set_metadata_tag(asset, 'SakuraDays.Owner', TAG)
    REPORT['created_assets'].append(asset.get_path_name())
    return asset


def owned_asset(path):
    if not EAL.does_asset_exist(path):
        return None
    asset = require(u.load_asset(path), 'Cannot load ' + path)
    require(EAL.get_metadata_tag(asset, 'SakuraDays.Owner') == TAG,
            'Refusing to edit unrelated asset ' + path)
    return asset


def constant_material(name, color):
    path = DEST + '/Materials/' + name
    existing = owned_asset(path)
    if existing:
        return existing
    mat = own(require(AT.create_asset(name, DEST + '/Materials', u.Material, u.MaterialFactoryNew()), name))
    rgb = MEL.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -300, 0)
    rgb.set_editor_property('constant', u.LinearColor(*color, 1))
    require(MEL.connect_material_property(rgb, '', u.MaterialProperty.MP_BASE_COLOR), 'Base color link')
    for prop, val, y in ((u.MaterialProperty.MP_ROUGHNESS, .9, 180), (u.MaterialProperty.MP_SPECULAR, .12, 280)):
        n = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -300, y)
        n.set_editor_property('r', val)
        require(MEL.connect_material_property(n, '', prop), 'Material scalar link')
    MEL.recompile_material(mat)
    save(mat)
    return mat


def import_parcel():
    path = DEST + '/SM_HanaTeaParcel'
    existing = owned_asset(path)
    if existing:
        return existing
    source = ROOT / 'SourceArt/Characters/TeaParcel/SM_HanaTeaParcel.fbx'
    require(source.is_file(), 'Original tea parcel FBX is missing')
    options = u.FbxImportUI()
    for key, val in dict(import_mesh=True, import_as_skeletal=False,
                         mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH,
                         automated_import_should_detect_type=False,
                         import_materials=False, import_textures=False).items():
        options.set_editor_property(key, val)
    data = options.get_editor_property('static_mesh_import_data')
    for key, val in dict(combine_meshes=True, auto_generate_collision=True,
                         convert_scene=True, convert_scene_unit=True,
                         import_uniform_scale=1., generate_lightmap_u_vs=True).items():
        data.set_editor_property(key, val)
    task = u.AssetImportTask()
    for key, val in dict(filename=str(source), destination_path=DEST,
                         destination_name='SM_HanaTeaParcel', options=options,
                         automated=True, replace_existing=False, save=False).items():
        task.set_editor_property(key, val)
    AT.import_asset_tasks([task])
    mesh = require(u.load_asset(path), 'Parcel FBX import failed')
    require(isinstance(mesh, u.StaticMesh), 'Parcel must be a static mesh')
    own(mesh)
    palette = {'M_Parcel_Kraft': (.55, .36, .18), 'M_Parcel_SakuraRibbon': (.48, .11, .19),
               'M_Parcel_CreamLabel': (.93, .87, .72), 'M_Parcel_Ink': (.09, .13, .10)}
    for i, slot in enumerate(mesh.get_editor_property('static_materials')):
        name = str(slot.get_editor_property('imported_material_slot_name'))
        require(name in palette, 'Unexpected parcel material: ' + name)
        mesh.set_material(i, constant_material(name, palette[name]))
    bounds = mesh.get_bounds().box_extent
    size = [2 * bounds.x, 2 * bounds.y, 2 * bounds.z]
    require(25 < min(size) < 35 and 40 < max(size) < 46, 'Parcel scale is not expected centimetres: ' + str(size))
    REPORT['parcel_dimensions_cm'] = size
    save(mesh)
    return mesh


def aoi_top(source):
    """Use the authored UV-aligned HANA vest texture; player mats stay intact."""
    path = DEST + '/Materials/M_Aoi_HanaUniform_v2'
    existing = owned_asset(path)
    if existing:
        return existing
    require(isinstance(source, u.Material), 'Expected editable character top material')
    texture_path = DEST + '/Textures/T_Aoi_HanaUniform'
    texture = owned_asset(texture_path)
    if not texture:
        filename = ROOT / 'SourceArt/Characters/AoiCafe/T_Aoi_HanaUniform.png'
        require(filename.is_file(), 'Run SourceArt/Characters/build_aoi_uniform.py first')
        task = u.AssetImportTask()
        for key, val in dict(filename=str(filename), destination_path=DEST+'/Textures',
                             destination_name='T_Aoi_HanaUniform', automated=True,
                             replace_existing=False, save=False).items():
            task.set_editor_property(key, val)
        AT.import_asset_tasks([task])
        texture = own(require(u.load_asset(texture_path), 'Uniform texture import failed'))
        texture.set_editor_property('srgb', True)
        save(texture)
    mat = own(require(EAL.duplicate_asset(source.get_path_name(), path), 'Aoi material duplicate'))
    sample = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, 200, 0)
    sample.set_editor_property('texture', texture)
    sample.set_editor_property('sampler_type', u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    require(MEL.connect_material_property(sample, 'RGB', u.MaterialProperty.MP_BASE_COLOR), 'Uniform color output')
    require(MEL.connect_material_property(sample, 'A', u.MaterialProperty.MP_OPACITY_MASK), 'Uniform original alpha')
    MEL.recompile_material(mat)
    save(mat)
    return mat


def aoi_hair(source):
    # Keep the strand texture and the alpha mask, including fine flyaways.
    # A darker plum-brown reads distinctly from the player's chestnut hair.
    path = DEST + '/Materials/' + source.get_name().replace('M_', 'M_Aoi_', 1)
    existing = owned_asset(path)
    if existing:
        return existing
    mat = own(require(EAL.duplicate_asset(source.get_path_name(), path), 'Aoi hair duplicate'))
    base = require(MEL.get_material_property_input_node(mat, u.MaterialProperty.MP_BASE_COLOR), 'Hair base color')
    pigment = MEL.create_material_expression(mat, u.MaterialExpressionConstant3Vector, 20, 420)
    pigment.set_editor_property('constant', u.LinearColor(.17, .22, .32, 1.))
    color = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, 260, 120)
    require(MEL.connect_material_expressions(base, '', color, 'A'), 'Hair texture')
    require(MEL.connect_material_expressions(pigment, '', color, 'B'), 'Hair pigment')
    require(MEL.connect_material_property(color, '', u.MaterialProperty.MP_BASE_COLOR), 'Hair color')
    fill = MEL.get_material_property_input_node(mat, u.MaterialProperty.MP_EMISSIVE_COLOR)
    if isinstance(fill, u.MaterialExpressionMultiply):
        require(MEL.connect_material_expressions(color, '', fill, 'A'), 'Dyed hair ambient fill')
    MEL.recompile_material(mat)
    save(mat)
    return mat


def snapshot(actors):
    rows = {}
    for actor in actors:
        if TAG in [str(t) for t in actor.tags]:
            continue
        p, r, s = actor.get_actor_location(), actor.get_actor_rotation(), actor.get_actor_scale3d()
        row = {'label': actor.get_actor_label(), 'class': actor.get_class().get_path_name(),
               'transform': [p.x, p.y, p.z, r.pitch, r.yaw, r.roll, s.x, s.y, s.z], 'meshes': []}
        for c in actor.get_components_by_class(u.StaticMeshComponent):
            row['meshes'].append({'name': c.get_name(), 'asset': c.static_mesh.get_path_name() if c.static_mesh else None,
                                 'collision': str(c.get_collision_profile_name()),
                                 'materials': [c.get_material(i).get_path_name() if c.get_material(i) else None for i in range(c.get_num_materials())]})
        rows[actor.get_path_name()] = row
    return rows


def backup():
    folder = OUT / 'CafeBackup'
    manifest = folder / 'complete.json'
    if manifest.is_file():
        return
    files = [ROOT / 'Content/SakuraDays/Maps/L_SakuraStreet.umap']
    for kind in ('__ExternalActors__', '__ExternalObjects__'):
        base = ROOT / 'Content' / kind / 'SakuraDays/Maps/L_SakuraStreet'
        if base.exists():
            files.extend(f for f in base.rglob('*') if f.is_file())
    result = []
    for source in files:
        require(source.is_file(), 'Cannot back up ' + str(source))
        target = folder / source.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        result.append({'path': source.relative_to(ROOT).as_posix(), 'sha256': hashlib.sha256(source.read_bytes()).hexdigest()})
    manifest.write_text(json.dumps(result, indent=2), encoding='utf8')


def run():
    OUT.mkdir(parents=True, exist_ok=True)
    if (u.EditorLoadingAndSavingUtils.get_dirty_map_packages() or
            u.EditorLoadingAndSavingUtils.get_dirty_content_packages()):
        raise RuntimeError('Unsaved editor work exists; preserved without alteration')
    if '-run=' not in u.SystemLibrary.get_command_line().lower():
        require(not u.get_editor_subsystem(u.LevelEditorSubsystem).is_in_play_in_editor(), 'End PIE first')
    skin, idle = require(u.load_asset(SKIN), 'Character missing'), require(u.load_asset(IDLE), 'Idle animation missing')
    manager_bp = require(u.load_asset(MANAGER), 'Build café Blueprint first')
    require(u.BlueprintEditorLibrary.compile_blueprint(manager_bp), 'Café Blueprint does not compile')
    widget = require(u.load_asset('/Game/SakuraDays/UI/WBP_CafeDialogue'), 'Missing dialogue widget')
    if EAL.get_metadata_tag(widget, 'SakuraDays.CafePresentation') != '1':
        runpy.run_path(str(Path(__file__).with_name('style_cafe_widget.py')))
    parcel_mesh = import_parcel()
    backup()
    require(u.EditorLevelLibrary.load_level(MAP), 'Street load failed')
    subsystem = u.get_editor_subsystem(u.EditorActorSubsystem)
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    actors = list(subsystem.get_all_level_actors())
    before = snapshot(actors)
    (OUT / 'cafe_before.json').write_text(json.dumps(before, indent=2), encoding='utf8')
    known = {a.get_actor_label(): a for a in actors}

    def actor(label, cls, loc, yaw=0):
        a = known.get(label)
        if a:
            require(TAG in [str(t) for t in a.tags], 'Existing unrelated actor label: ' + label)
            expected = cls if isinstance(cls, u.Class) else cls.static_class()
            require(a.get_class() == expected, 'Unexpected café actor class')
        else:
            a = require(subsystem.spawn_actor_from_class(cls, u.Vector(*loc), u.Rotator(yaw=yaw)), 'Actor spawn failed: ' + label)
            a.set_actor_label(label)
            a.tags = list(a.tags) + [u.Name(TAG)]
        a.set_folder_path('SakuraDays/Gameplay/HanaCafe')
        a.set_actor_location(u.Vector(*loc), False, False)
        a.set_actor_rotation(u.Rotator(yaw=yaw), False)
        REPORT['actors'][label] = a.get_path_name()
        return a

    # A native Character supplies a conventional capsule. Its mesh has no
    # collision and its idle is serialized so this also works after reopening.
    # Stand on the entry apron, between the threshold and the terrace seats.
    owner = actor('P14_Aoi_HanaCafe', u.Character, (207, -586, 103), 90)
    owner.set_editor_property('auto_possess_ai', u.AutoPossessAI.DISABLED)
    owner.capsule_component.set_capsule_size(34, 88, False)
    owner.capsule_component.set_collision_profile_name('Pawn')
    mesh = owner.mesh
    mesh.set_skeletal_mesh_asset(skin)
    mesh.set_editor_property('relative_location', u.Vector(0, 0, -88))
    mesh.set_editor_property('relative_rotation', u.Rotator(yaw=-90.))
    mesh.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    mesh.set_editor_property('animation_mode', u.AnimationMode.ANIMATION_SINGLE_NODE)
    mesh.override_animation_data(idle, True, True, 0., 1.)
    require(mesh.get_editor_property('animation_data').get_editor_property('anim_to_play') == idle, 'NPC idle not serialized')
    for i, slot in enumerate(skin.get_editor_property('materials')):
        slot_name = str(slot.get_editor_property('material_slot_name'))
        if 'Tops' in slot_name:
            mesh.set_material(i, aoi_top(slot.get_editor_property('material_interface')))
        elif 'Hair' in slot_name:
            mesh.set_material(i, aoi_hair(slot.get_editor_property('material_interface')))
    owner.character_movement.set_editor_property('orient_rotation_to_movement', False)
    parcel = actor('P14_HanaTeaParcel', u.StaticMeshActor, (4430, 800, 15), -20)
    parcel.static_mesh_component.set_static_mesh(parcel_mesh)
    parcel.static_mesh_component.set_collision_profile_name('BlockAll')
    manager = actor('P14_CafeInteraction', u.BlueprintEditorLibrary.generated_class(manager_bp), (207, -586, 15))
    for name, val in {'CafeOwner': owner, 'Parcel': parcel, 'Speaker': 'Aoi  /  HANA Café', 'FacingYawOffset': 0., 'InteractionRange': 260.}.items():
        manager.set_editor_property(name, val)
    validation_file = OUT / 'player_validation.json'
    validation = json.loads(validation_file.read_text(encoding='utf8')) if validation_file.exists() else {}
    approved = validation.get('passed') is True and str(validation.get('player_class', '')).endswith('BP_SakuraPlayer_C')
    settings = world.get_world_settings()
    prior_mode = settings.get_editor_property('default_game_mode')
    REPORT['prior_map_game_mode'] = prior_mode.get_path_name() if prior_mode else None
    if approved:
        mode = require(u.load_asset(MODE), 'Validated player mode missing')
        settings.set_editor_property('default_game_mode', u.BlueprintEditorLibrary.generated_class(mode))
    REPORT['anime_player_assigned'] = approved
    REPORT['player_gate'] = 'Saved player_validation.json passed for BP_SakuraPlayer_C' if approved else 'Current working pawn retained; candidate PIE validation has not passed'
    after = snapshot(subsystem.get_all_level_actors())
    require(before == after, 'Existing environment transforms, meshes, materials or collision changed; level not saved')
    REPORT['protected_actor_count'] = len(before)
    REPORT['original_environment_preserved'] = True
    require(u.EditorLevelLibrary.save_current_level(), 'Street save failed')
    REPORT['status'] = 'placed_pending_PIE_validation'
    REPORT['limitations'] = ['Aoi shares the licensed base mesh and rig with the player, with a cafe uniform and darker hair.',
                             'First NPC has a looping idle and conversation facing, not a walking schedule.']


try:
    run()
except Exception:
    REPORT['status'] = 'error'
    REPORT['errors'].append(traceback.format_exc())
    raise
finally:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'cafe_placement.json').write_text(json.dumps(REPORT, indent=2), encoding='utf8')
    u.log('P14_CAFE_PLACEMENT ' + json.dumps(REPORT))
