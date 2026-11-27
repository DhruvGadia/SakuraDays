"""Create isolated playable character and game-mode candidates for Prompt 14.

Duplicates the working Third Person Blueprints, preserving their input graphs,
camera components and controller class. Adds ordinary runtime Shift run/walk
functions; Python is not needed in the packaged game. Does not load/save a map
or change project defaults. Root must validate the candidate before assigning
the new game mode to L_SakuraStreet.
"""
import json
import traceback
from pathlib import Path
import unreal as u

EAL = u.EditorAssetLibrary
BEL = u.BlueprintEditorLibrary
GE = u.BlueprintGraphEditor
ROOT = Path(u.Paths.project_dir())
OUT = ROOT / 'Saved/Prompt14/player_setup.json'
SOURCE_PLAYER = '/Game/ThirdPerson/Blueprints/BP_ThirdPersonCharacter'
SOURCE_MODE = '/Game/ThirdPerson/Blueprints/BP_ThirdPersonGameMode'
PLAYER = '/Game/SakuraDays/Characters/BP_SakuraPlayer'
MODE = '/Game/SakuraDays/Blueprints/BP_SakuraGameMode'
SKIN = '/Game/SakuraDays/Characters/FumiriyaCM/SK_SakuradaFumiriya'
ANIM = '/Game/SakuraDays/Characters/FumiriyaCM/Animations/SD_ABP_Unarmed'
OWNER = 'Prompt14PlayerCandidate_v1'
WALK_SPEED, RUN_SPEED = 180., 430.
REPORT = {'status': 'preparing', 'created': [], 'compiled': [], 'errors': [],
          'map_changed': False, 'project_defaults_changed': False}


def require(value, message):
    if not value:
        raise RuntimeError(message)
    return value


def compile_bp(bp):
    require(BEL.compile_blueprint(bp), 'Blueprint compile failed: ' + bp.get_path_name())
    REPORT['compiled'].append(bp.get_path_name())


def validate_animation_rig(animation):
    """Remove only a proven incompatible rig from our retargeted AnimBlueprint.

    Retargeting clips does not retarget the template's Manny Control Rig. UE's
    compiler reports hierarchy discrepancies on this VRM skeleton. Preserve all
    locomotion/state-machine nodes and forward the rig's input pose unchanged.
    The original template animation and Control Rig assets are never edited.
    """
    require(animation.get_path_name().split('.')[0] == ANIM,
            'Refusing to adjust animation outside the Prompt 14 derived asset')
    compile_bp(animation)
    changes = []
    warnings = []
    for raw_graph in BEL.list_graphs(animation):
        graph = GE.get_graph_editor(raw_graph)
        for node in graph.list_nodes_with_warnings():
            message = str(node.get_editor_property('error_msg'))
            warnings.append({'node': node.get_node_title(), 'message': message})
            if ('ControlRig' not in node.get_class().get_name()
                    or 'hierarchy discrepancy' not in message.lower()):
                continue
            source = node.find_input_pin('Source')
            result = node.find_output_pin('Pose')
            require(source.is_valid() and result.is_valid(),
                    'Incompatible Control Rig has an unexpected pose interface')
            incoming = list(source.list_connected_pins())
            outgoing = list(result.list_connected_pins())
            require(len(incoming) == 1 and outgoing,
                    'Cannot safely bypass an unconnected/multi-source Control Rig')
            for destination in outgoing:
                require(incoming[0].can_create_connection(destination),
                        'Control Rig bypass would create an incompatible pose link')
            changes.append({'node': node.get_node_title(), 'graph': raw_graph.get_name(),
                            'reason': message, 'output_connections': len(outgoing)})
            for destination in outgoing:
                require(result.break_single_pin_link(destination), 'Cannot unlink Control Rig output')
                link(incoming[0], destination)
            graph.remove_nodes([node])
    if changes:
        compile_bp(animation)
        EAL.set_metadata_tag(animation, 'SakuraDays.IncompatibleMannyRigBypassed', OWNER)
        require(EAL.save_loaded_asset(animation, only_if_is_dirty=False), 'Derived animation save failed')
    REPORT['animation_rig_review'] = {
        'original_compile_warnings': warnings, 'bypassed_nodes': changes,
        'template_assets_changed': False,
        'limitation': 'No mannequin-specific procedural foot IK; retargeted locomotion is preserved.' if changes else None,
    }


def duplicate_owned(source, destination):
    if EAL.does_asset_exist(destination):
        asset = u.load_asset(destination)
        require(EAL.get_metadata_tag(asset, 'SakuraDays.Owner') == OWNER,
                'Refusing to edit unowned existing asset: ' + destination)
        return asset, False
    require(EAL.does_asset_exist(source), 'Missing source Blueprint: ' + source)
    asset = require(EAL.duplicate_asset(source, destination), 'Duplicate failed: ' + destination)
    EAL.set_metadata_tag(asset, 'SakuraDays.Owner', OWNER)
    EAL.set_metadata_tag(asset, 'SakuraDays.SourceBlueprint', source)
    REPORT['created'].append(destination)
    return asset, True


def link(a, b):
    require(a.is_valid() and b.is_valid(), 'Invalid Blueprint pin')
    require(a.try_create_connection(b), 'Cannot connect ' + str(a.get_pin_name()) + ' -> ' + str(b.get_pin_name()))


def put(pin, text):
    require(pin.is_valid(), 'Missing Blueprint input pin')
    require(pin.set_pin_value(str(text)), 'Pin value rejected: ' + str(pin.get_pin_name()))


def speed_function(bp, name, speed):
    graph = GE.create_and_edit_function_graph(bp, name)
    require(graph, 'Cannot create function ' + name)
    movement = graph.add_get_member_variable_node('CharacterMovement', '/Script/Engine.Character')
    require(movement, 'CharacterMovement getter unavailable')
    movement.set_node_pos(u.IntPoint(250, 180))
    setter = graph.add_set_member_variable_node('MaxWalkSpeed', '/Script/Engine.CharacterMovementComponent')
    require(setter, 'MaxWalkSpeed setter unavailable')
    setter.set_node_pos(u.IntPoint(500, 0))
    link(movement.find_result_pin(), setter.find_self_pin())
    put(setter.find_input_pin('MaxWalkSpeed'), speed)
    link(graph.find_graph_entry_pin(), setter.find_execute_pin())


def add_running_input(bp):
    event_graph = GE.get_graph_editor_by_name(bp, 'EventGraph')
    original_nodes = [n.get_node_title() for n in event_graph.list_all_nodes()]
    speed_function(bp, 'StartRunning', RUN_SPEED)
    speed_function(bp, 'StopRunning', WALK_SPEED)
    compile_bp(bp)  # Generate function signatures before creating call sites.
    catalog = list(event_graph.list_available_nodes([]))
    action = 'Input|KeyboardEvents|LeftShift'
    require(action in catalog, 'LeftShift keyboard event unavailable in Blueprint action catalog')
    key = require(event_graph.create_node_from_name(action, u.Vector2D(2200, 1800), []), 'Cannot create Shift event')
    start = require(event_graph.add_call_function_node('StartRunning'), 'Cannot call StartRunning')
    stop = require(event_graph.add_call_function_node('StopRunning'), 'Cannot call StopRunning')
    start.set_node_pos(u.IntPoint(2550, 1720))
    stop.set_node_pos(u.IntPoint(2550, 1930))
    link(key.find_output_pin('Pressed'), start.find_execute_pin())
    link(key.find_output_pin('Released'), stop.find_execute_pin())
    compile_bp(bp)
    after_nodes = [n.get_node_title() for n in event_graph.list_all_nodes()]
    require(all(after_nodes.count(n) >= original_nodes.count(n) for n in set(original_nodes)),
            'Original movement/input graph nodes were lost')
    REPORT['input_graph'] = {'original_node_count': len(original_nodes), 'final_node_count': len(after_nodes),
                             'preserved_original_nodes': True, 'run_key': 'LeftShift',
                             'pressed_function': 'StartRunning', 'released_function': 'StopRunning'}
    EAL.set_metadata_tag(bp, 'SakuraDays.RunningGraph', OWNER)


def vec(v):
    return [float(v.x), float(v.y), float(v.z)]


def run():
    skin = require(u.load_asset(SKIN), 'Imported anime skeletal mesh missing')
    animation = require(u.load_asset(ANIM), 'Retargeted Animation Blueprint missing')
    require(isinstance(skin, u.SkeletalMesh) and isinstance(animation, u.AnimBlueprint),
            'Unexpected character/animation asset types')
    validate_animation_rig(animation)
    anim_class = require(BEL.generated_class(animation), 'Retargeted AnimBlueprint is not compiled')
    player, created = duplicate_owned(SOURCE_PLAYER, PLAYER)
    if EAL.get_metadata_tag(player, 'SakuraDays.RunningGraph') != OWNER:
        add_running_input(player)
    compile_bp(player)
    cdo = u.get_default_object(BEL.generated_class(player))
    mesh = require(cdo.get_editor_property('mesh'), 'Candidate CDO mesh component missing')
    movement = require(cdo.get_editor_property('character_movement'), 'Candidate movement missing')
    capsule = require(cdo.get_editor_property('capsule_component'), 'Candidate capsule missing')
    prior = {'capsule_radius_cm': capsule.get_unscaled_capsule_radius(),
             'capsule_half_height_cm': capsule.get_unscaled_capsule_half_height(),
             'max_walk_speed_cm_s': movement.get_editor_property('max_walk_speed')}
    # FBX importer explicitly forced the character's front to +X. Rotation and
    # contacts remain a visual validation gate; no world/map uses this yet.
    mesh.set_skeletal_mesh_asset(skin)
    mesh.set_editor_property('override_materials', [])
    slots = list(skin.get_editor_property('materials'))
    resolved = []
    for index, slot in enumerate(slots):
        name = str(slot.get_editor_property('imported_material_slot_name'))
        mat = require(u.load_asset('/Game/SakuraDays/Characters/Fumiriya/Materials/M_' + name), 'Missing character material ' + name)
        slot.set_editor_property('material_interface', mat)
        mesh.set_material(index, mat)
        resolved.append(mat.get_path_name())
        mat.set_editor_property('used_with_skeletal_mesh', True)
        mat.set_editor_property('used_with_morph_targets', True)
        if not EAL.get_metadata_tag(mat, 'SakuraDays.AmbientFill'):
            lib = u.MaterialEditingLibrary
            base = lib.get_material_property_input_node(mat, u.MaterialProperty.MP_BASE_COLOR)
            gain = lib.create_material_expression(mat, u.MaterialExpressionConstant, -300, 500)
            gain.set_editor_property('r', .24)
            fill = lib.create_material_expression(mat, u.MaterialExpressionMultiply, 0, 440)
            require(lib.connect_material_expressions(base, '', fill, 'A'), 'Missing base color')
            require(lib.connect_material_expressions(gain, '', fill, 'B'), 'Fill gain')
            require(lib.connect_material_property(fill, '', u.MaterialProperty.MP_EMISSIVE_COLOR), 'Ambient color fill')
            EAL.set_metadata_tag(mat, 'SakuraDays.AmbientFill', '0.24')
        u.MaterialEditingLibrary.recompile_material(mat)
        require(EAL.save_loaded_asset(mat, only_if_is_dirty=False), 'Character material save')
    skin.modify()
    skin.set_editor_property('materials', slots)
    require(EAL.save_loaded_asset(skin, only_if_is_dirty=False), 'Character mesh material slots save')
    REPORT['assigned_materials'] = resolved
    mesh.set_editor_property('animation_mode', u.AnimationMode.ANIMATION_BLUEPRINT)
    mesh.set_anim_instance_class(anim_class)
    mesh.set_editor_property('relative_location', u.Vector(0., 0., -88.))
    mesh.set_editor_property('relative_rotation', u.Rotator(yaw=-90.))
    mesh.set_editor_property('relative_scale3d', u.Vector(1., 1., 1.))
    capsule.set_capsule_half_height(88., False)
    movement.set_editor_property('max_walk_speed', WALK_SPEED)
    cdo.set_editor_property('use_controller_rotation_yaw', False)
    movement.set_editor_property('use_controller_desired_rotation', False)
    movement.set_editor_property('orient_rotation_to_movement', True)
    movement.set_editor_property('rotation_rate', u.Rotator(yaw=540.))
    # Existing acceleration, braking, rotation and camera behavior are kept.
    REPORT['player'] = {'path': player.get_path_name(), 'class': cdo.get_class().get_path_name(),
                        'mesh': mesh.get_skeletal_mesh_asset().get_path_name(),
                        'animation_class': mesh.get_editor_property('anim_class').get_path_name(),
                        'mesh_relative_position_cm': vec(mesh.get_editor_property('relative_location')),
                        'mesh_relative_yaw': mesh.get_editor_property('relative_rotation').yaw,
                        'capsule_radius_cm': capsule.get_unscaled_capsule_radius(),
                        'capsule_half_height_cm': capsule.get_unscaled_capsule_half_height(),
                        'walk_speed_cm_s': movement.get_editor_property('max_walk_speed'),
                        'run_speed_cm_s': RUN_SPEED, 'previous_defaults': prior,
                        'visual_orientation_pending': True}
    require(EAL.save_loaded_asset(player, only_if_is_dirty=False), 'Player save failed')

    mode, created = duplicate_owned(SOURCE_MODE, MODE)
    compile_bp(mode)
    mode_cdo = u.get_default_object(BEL.generated_class(mode))
    old_controller = mode_cdo.get_editor_property('player_controller_class')
    mode_cdo.set_editor_property('default_pawn_class', BEL.generated_class(player))
    require(mode_cdo.get_editor_property('player_controller_class') == old_controller,
            'Unexpected controller class change')
    require(EAL.save_loaded_asset(mode, only_if_is_dirty=False), 'Game mode save failed')
    REPORT['game_mode'] = {'path': mode.get_path_name(),
                           'default_pawn': mode_cdo.get_editor_property('default_pawn_class').get_path_name(),
                           'player_controller': old_controller.get_path_name() if old_controller else None}
    REPORT['status'] = 'candidate_saved_pending_PIE_and_visual_validation'


try:
    run()
except Exception:
    REPORT['status'] = 'error'
    REPORT['errors'].append(traceback.format_exc())
    raise
finally:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(REPORT, indent=2), encoding='utf-8')
    u.log('P14_PLAYER_SETUP ' + json.dumps(REPORT))
