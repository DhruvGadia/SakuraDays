"""Read-only CDO/Blueprint rotation diagnostic; no asset or map changes."""
import json
from pathlib import Path
import unreal as u

EAL = u.EditorAssetLibrary
BEL = u.BlueprintEditorLibrary
GE = u.BlueprintGraphEditor
report = {}


def read(obj, name):
    try:
        value = obj.get_editor_property(name)
        if isinstance(value, (str, float, int, bool)) or value is None:
            return value
        return str(value)
    except Exception as error:
        return {'unavailable': str(error)}


for path in ('/Game/ThirdPerson/Blueprints/BP_ThirdPersonCharacter',
             '/Game/SakuraDays/Characters/BP_SakuraPlayer'):
    asset = u.load_asset(path)
    if not asset:
        report[path] = {'missing': True}
        continue
    cdo = u.get_default_object(BEL.generated_class(asset))
    movement = cdo.get_editor_property('character_movement')
    data = {'pawn': {k: read(cdo, k) for k in ('use_controller_rotation_yaw', 'use_controller_rotation_pitch', 'use_controller_rotation_roll')},
            'movement': {k: read(movement, k) for k in ('orient_rotation_to_movement', 'use_controller_desired_rotation', 'rotation_rate', 'allow_physics_rotation_during_anim_root_motion', 'run_physics_with_no_controller', 'max_walk_speed', 'updated_component', 'plane_constraint_enabled')},
            'graphs': []}
    for raw in BEL.list_graphs(asset):
        graph = GE.get_graph_editor(raw)
        nodes = []
        for node in graph.list_all_nodes():
            nodes.append({'title': node.get_node_title(), 'class': node.get_class().get_name(),
                          'inputs': [{'name': str(p.get_pin_name()), 'value': p.get_pin_value(), 'links': [n.get_owning_node().get_node_title() for n in p.list_connected_pins()]} for p in node.list_input_pins()]})
        data['graphs'].append({'name': raw.get_name(), 'nodes': nodes})
    report[path] = data

for path in ('/Game/Characters/Mannequins/Anims/Unarmed/ABP_Unarmed',
             '/Game/SakuraDays/Characters/FumiriyaCM/Animations/SD_ABP_Unarmed'):
    asset = u.load_asset(path)
    if asset:
        cdo = u.get_default_object(BEL.generated_class(asset))
        report[path] = {'root_motion_mode': read(cdo, 'root_motion_mode')}

out = Path(u.Paths.project_saved_dir())/'Prompt14'/'player_turning_inspection.json'
out.write_text(json.dumps(report, indent=2), encoding='utf8')
u.log('P14_PLAYER_TURNING_INSPECTION ' + str(out))
