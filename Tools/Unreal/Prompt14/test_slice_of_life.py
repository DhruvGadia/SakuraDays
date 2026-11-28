"""PIE integration evidence for the SakuraDays cafe milestone.

Movement uses the possessed pawn's add_movement_input; no pawn teleports,
asset saves or map modifications. Dialogue functions exercise real Blueprint
logic. Native Enhanced Input forced-key commands additionally exercise the
E/1/2/Q, Shift and W bindings; these are simulated engine inputs, not hardware.

Run in full Unreal Editor, outside PIE, after saving authored changes. Captures
use `Shot SHOWUI`, which captures the full game window including Slate/UMG.
Prefer a separate 1920x1080 PIE game window. A docked editor may instead include
editor chrome. The script records actual PNG dimensions and capture context;
it never resizes images or labels a non-1080p capture as 1080p.
Optional SAKURA_P14_ROUTE_JSON is an absolute JSON filename containing arrays
`to_cafe`, `to_parcel`, `return_cafe` of [x,y] waypoints. Endpoints are checked
against actual interaction range. Default route uses the previously tested
street lane y=-330 and approaches the actors' actual placed coordinates.
"""
import importlib.util
import json
import math
import os
import struct
import time
import traceback
from pathlib import Path
import unreal as u

spec = importlib.util.spec_from_file_location('p14_pose_evidence',Path(__file__).with_name('pose_evidence.py'))
pose = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pose)
MAP = '/Game/SakuraDays/Maps/L_SakuraStreet'
PLAYER = '/Game/SakuraDays/Characters/BP_SakuraPlayer.BP_SakuraPlayer_C'
NPC = '/Game/SakuraDays/NPC/BP_CafeInteraction.BP_CafeInteraction_C'
SKIN = '/Game/SakuraDays/Characters/FumiriyaCM/SK_SakuradaFumiriya.SK_SakuradaFumiriya'
OUT = (Path(u.Paths.project_saved_dir())/'Prompt14'/'PIE').resolve()
OUT.mkdir(parents=True,exist_ok=True)
STATE = {'map':MAP,'status':'preparing','passed':False,'errors':[],'checks':[],
         'movement_samples':[],'poses':{},'screenshots':{},'distance_cm':0.,
         'test_scope':'Real PIE, pawn movement input API, native Enhanced Input simulated keys and Blueprint dialogue/quest checks. No teleport. Physical keyboard/device input, packaged execution, visual skin quality and performance certification are not covered.',
         'hardware_input_verified':False}
LEVEL = u.get_editor_subsystem(u.LevelEditorSubsystem)
HANDLE, PLAN, CURRENT = None, None, None
OWNS_PIE, SEEN = False, False
SCRIPT_ALIVE, FINISHED = False, False
START = time.monotonic()
WORLD, PAWN, PC, INTERACTION, PARCEL, OWNER = (None,)*6
LAST_GAME_SAMPLE, LAST_POSITION = -1., None
ROUTE_CONFIG = {}
HELD_KEYS = set()


def write():
    STATE['elapsed_seconds'] = time.monotonic()-START
    (OUT/'validation.json').write_text(json.dumps(STATE,indent=2),encoding='utf8')


def check(name, passed, **details):
    STATE['checks'].append(dict(name=name,passed=bool(passed),**details))
    if not passed:
        STATE['errors'].append(name+' failed')
    write()
    u.log('P14_PIE_CHECK '+name+': '+str(bool(passed)))


def prop(name):
    return INTERACTION.get_editor_property(name)


def call(name):
    INTERACTION.call_method(name)


def input_edge(key, down):
    if down:
        HELD_KEYS.add(key)
    u.SystemLibrary.execute_console_command(WORLD, 'Input.' + ('+' if down else '-') + 'key ' + key, PC)
    if not down:
        HELD_KEYS.discard(key)
    STATE.setdefault('engine_input_events',[]).append({'key':key,'down':down,
        'game_seconds':float(u.GameplayStatics.get_time_seconds(WORLD)),
        'method':'Native EnhancedInput Input.+key / Input.-key; simulated, not physical hardware'})


def tap(key):
    # Forced input is queued for the Enhanced Input tick. Release as soon as
    # gameplay responds, allowing for a Slate tick before player input runs.
    yield {'kind':'key','key':key,'released':False,'timeout':10}


def dialogue_state():
    return [bool(prop('ConversationOpen')), int(prop('DialogueStep')),
            int(prop('QuestState')), bool(prop('RevealNow'))]


def look_at_actor(target,pitch=-8.,yaw_offset=25.):
    """Aim the existing gameplay camera; never relocate pawn or NPC."""
    here,there=PAWN.get_actor_location(),target.get_actor_location()
    # Slightly orbit the normal spring arm so the foreground player does not
    # completely cover Aoi when both stand on the same approach line.
    yaw=math.degrees(math.atan2(there.y-here.y,there.x-here.x))+yaw_offset
    PC.set_control_rotation(u.Rotator(pitch=pitch,yaw=yaw,roll=0.))
    STATE.setdefault('camera_aims',[]).append({'target':target.get_path_name(),
        'control_rotation_deg':[pitch,yaw,0.],'method':'Existing third-person camera via player controller rotation'})


def verify_camera(name):
    aim = STATE['camera_aims'][-1]['control_rotation_deg']
    view = PC.player_camera_manager.get_camera_rotation()
    errors = [abs((value - target + 180.) % 360. - 180.)
              for value, target in zip((view.pitch,view.yaw),aim)]
    check(name,PC.get_view_target()==PAWN and max(errors)<4.,
          requested_pitch_yaw=aim[:2],actual_view_pitch_yaw=[view.pitch,view.yaw],
          absolute_errors_degrees=errors)


def widget_text(name):
    widget = prop('DialogueWidget')
    return str(widget.get_editor_property(name).get_text())


def position(actor):
    p = actor.get_actor_location()
    return [float(p.x),float(p.y),float(p.z)]


def locks(expected):
    return PC.is_move_input_ignored() == expected and PC.is_look_input_ignored() == expected


def template_component(component_class):
    """Read Blueprint SCS templates when components are absent from the CDO."""
    blueprint = u.load_asset('/Game/ThirdPerson/Blueprints/BP_ThirdPersonCharacter')
    default = u.get_default_object(u.BlueprintEditorLibrary.generated_class(blueprint))
    component = default.get_component_by_class(component_class)
    if component:
        return component
    subsystem = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    library = u.SubobjectDataBlueprintFunctionLibrary
    for handle in subsystem.k2_gather_subobject_data_for_blueprint(blueprint):
        obj = library.get_object(library.get_data(handle))
        if isinstance(obj, component_class):
            return obj
    return None


def finish(error=None):
    global HANDLE, FINISHED
    if FINISHED:
        return
    FINISHED = True
    if error:
        STATE['errors'].append(str(error))
    if WORLD and PC:
        for key in tuple(HELD_KEYS):
            try:
                input_edge(key,False)
            except Exception as exc:
                STATE['errors'].append('Forced-key cleanup failed for '+key+': '+str(exc))
    if INTERACTION:
        try:
            call('CloseConversation')
        except Exception:
            pass
    if PAWN:
        PAWN.stop_jumping()
        PAWN.character_movement.stop_movement_immediately()
    if HANDLE is not None:
        u.unregister_slate_post_tick_callback(HANDLE)
        HANDLE = None
    STATE['status'] = 'failed' if STATE['errors'] else 'complete'
    STATE['passed'] = not STATE['errors'] and bool(STATE['checks'])
    STATE['forced_keys_remaining']=sorted(HELD_KEYS)
    binding_checks=('W_binding_moves_player','E_binding_opens_conversation','Q_binding_exits_conversation',
                    'Shift_press_selects_running','Shift_release_selects_walking',
                    'decline_keeps_quest_available','accept_starts_tea_quest',
                    'parcel_collected_hidden_noncolliding','tea_quest_completed')
    STATE['engine_simulated_bindings_verified']=all(any(c['name']==name and c['passed'] for c in STATE['checks']) for name in binding_checks)
    write()
    if OWNS_PIE and LEVEL.is_in_play_in_editor():
        LEVEL.editor_request_end_play()
    u.log('P14_PIE_FINISHED '+json.dumps({'passed':STATE['passed'],'report':str(OUT/'validation.json'),'errors':STATE['errors']}))
    if SCRIPT_ALIVE and os.environ.get('SAKURA_P14_TEST_EXIT', '1') == '1':
        closing = time.monotonic()
        close_handle = [None]
        def close_editor(delta):
            if time.monotonic()-closing >= 3 and not LEVEL.is_in_play_in_editor():
                u.unregister_slate_post_tick_callback(close_handle[0])
                u.EditorPythonScripting.set_keep_python_script_alive(False)
        close_handle[0] = u.register_slate_post_tick_callback(close_editor)


def wait(seconds, pose_name=None):
    return {'kind':'wait','seconds':seconds,'pose':pose_name,'timeout':seconds+30}


def move(name, x, y, scale=1., pose_name=None):
    return {'kind':'move','name':name,'xy':(x,y),'scale':scale,'pose':pose_name,'timeout':40}


def capture(name):
    return {'kind':'capture','name':name,'timeout':20}


def dialogue_ready():
    return {'kind':'dialogue_ready','timeout':10}


def route(key, target):
    p = position(target)
    # Stop 140 cm toward street center from the actor; do not collide with it.
    approach_y = p[1] + (140 if p[1] < -330 else -140)
    if key == 'to_parcel':
        defaults = [[4400,-330],[4400,600],[p[0],approach_y]]
    elif key == 'return_cafe':
        defaults = [[4400,600],[4400,-330],[p[0],-330],[p[0],approach_y]]
    else:
        defaults = [[p[0],-330],[p[0],approach_y]]
    points = ROUTE_CONFIG.get(key, defaults)
    for i, (x,y) in enumerate(points):
        yield move(key+'_'+str(i),x,y)


def assert_pose(name):
    measurement = pose.summarize(STATE['poses'].get(name,[]))
    check(name+'_evaluated_skeletal_motion',measurement['evaluated_joint_motion'],**measurement)


def speed_measurement(name):
    speeds = [s['speed_cm_s'] for s in STATE['movement_samples'] if s['phase']==name]
    moving = sorted(v for v in speeds if v > 10)
    return {'sample_count':len(speeds), 'peak_cm_s':max(speeds, default=0.),
            'moving_median_cm_s':moving[len(moving)//2] if moving else 0.,
            'scope':'Observed movement speed from runtime velocity; does not verify a physical Shift press.'}


def movement_alignment(name):
    """Measure facing during sustained travel, excluding braking/settling."""
    samples=[]
    for sample in STATE['movement_samples']:
        displacement=sample.get('displacement_xy_cm',[0.,0.])
        length=math.hypot(*displacement)
        if (sample['phase']!=name or sample.get('phase_age_seconds',0.)<.45
                or sample.get('distance_to_goal_cm',0.)<80. or length<2.):
            continue
        direction=[v/length for v in displacement]
        forward=sample['actor_forward_xy']
        cosine=max(-1.,min(1.,sum(a*b for a,b in zip(direction,forward))))
        samples.append({'direction_xy':direction,'facing_error_deg':math.degrees(math.acos(cosine)),
                        'game_seconds':sample['game_seconds'],'displacement_cm':length})
    errors=sorted(s['facing_error_deg'] for s in samples)
    direction=[sum(s['direction_xy'][i] for s in samples) for i in range(2)]
    length=math.hypot(*direction)
    average=[v/length for v in direction] if length>.001 else [0.,0.]
    return {'sample_count':len(samples),'median_facing_error_deg':errors[len(errors)//2] if errors else None,
            'aligned_fraction':sum(v<=25. for v in errors)/len(errors) if errors else 0.,
            'mean_actual_travel_direction_xy':average,'samples':samples,
            'scope':'Actor forward compared with measured position displacement after .45s settling and before the last 80cm of braking. Endpoint yaw is diagnostic only.'}


def run_plan():
    pawn_class = PAWN.get_class().get_path_name()
    check('sakura_player_possessed',pawn_class==PLAYER and PAWN.is_player_controlled(),pawn_class=pawn_class,world=WORLD.get_path_name())
    mesh = PAWN.mesh.get_skeletal_mesh_asset()
    check('imported_fumiriya_on_player',bool(mesh) and mesh.get_path_name()==SKIN,mesh=mesh.get_path_name() if mesh else None)
    check('blueprint_animation_instance_running',PAWN.mesh.get_anim_instance() is not None,instance=PAWN.mesh.get_anim_instance().get_class().get_path_name() if PAWN.mesh.get_anim_instance() else None)
    camera = PAWN.get_component_by_class(u.CameraComponent)
    arm = PAWN.get_component_by_class(u.SpringArmComponent)
    template_camera = template_component(u.CameraComponent)
    template_arm = template_component(u.SpringArmComponent)
    camera_values = {}
    camera_ok = camera is not None and arm is not None and template_camera is not None and template_arm is not None
    if camera_ok:
        for name, current, original in (('field_of_view',camera,template_camera),('target_arm_length',arm,template_arm),('use_pawn_control_rotation',arm,template_arm),('do_collision_test',arm,template_arm)):
            a,b = current.get_editor_property(name),original.get_editor_property(name)
            camera_values[name] = {'player':a,'template':b}
            camera_ok = camera_ok and a==b
    check('template_camera_configuration',camera_ok,values=camera_values)
    check('normal_player_camera',PC.get_view_target()==PAWN)
    u.SystemLibrary.execute_console_command(WORLD,'r.SetRes 1920x1080w')
    yield wait(2.,'idle')
    assert_pose('idle')
    yield capture('01_GameplayIdle')
    input_start=position(PAWN)
    input_edge('W',True)
    yield wait(.65,'walk_key')
    input_edge('W',False)
    yield wait(.2)
    input_distance=math.dist(position(PAWN)[:2],input_start[:2])
    check('W_binding_moves_player',input_distance>20 and not PAWN.character_movement.is_falling(),
          displacement_cm=input_distance,method='Native Enhanced Input simulated W key, no AddMovementInput in this interval')
    yield move('return_after_W_binding',input_start[0],input_start[1],.5)
    start = position(PAWN)
    PAWN.call_method('StopRunning')
    yield move('walk',start[0]+220,start[1],1.,'walk')
    assert_pose('walk')
    STATE['walk_speed'] = speed_measurement('walk')
    PAWN.call_method('StartRunning')
    yield move('run',start[0]+850,start[1],1.,'run')
    assert_pose('run')
    STATE['run_speed'] = speed_measurement('run')
    check('walk_and_run_runtime_speed_selection',
          150 <= STATE['walk_speed']['peak_cm_s'] <= 220
          and 360 <= STATE['run_speed']['peak_cm_s'] <= 480
          and STATE['run_speed']['moving_median_cm_s'] > STATE['walk_speed']['moving_median_cm_s']*1.35,
          walk=STATE['walk_speed'],run=STATE['run_speed'])
    yaw_before = PAWN.get_actor_rotation().yaw
    yield move('turn_and_return',start[0]+250,start[1],1.,'turn')
    yaw_after = PAWN.get_actor_rotation().yaw
    turn = abs((yaw_after-yaw_before+180)%360-180)
    outbound=movement_alignment('run')
    reversal=movement_alignment('turn_and_return')
    direction_cos=sum(a*b for a,b in zip(outbound['mean_actual_travel_direction_xy'],reversal['mean_actual_travel_direction_xy']))
    check('turn_changes_actor_facing',reversal['sample_count']>=2 and reversal['aligned_fraction']>=.75
          and reversal['median_facing_error_deg']<25. and direction_cos<-.8,
          sustained_reversal=reversal,actual_outbound_direction=outbound['mean_actual_travel_direction_xy'],
          outbound_to_return_direction_cosine=direction_cos,endpoint_yaw_change_degrees=turn)
    assert_pose('turn')
    PAWN.call_method('StopRunning')
    yield wait(.35)
    base = position(PAWN)[2]
    STATE['jump_base_z'] = base
    STATE['jump_max_z'] = base
    PAWN.jump()
    yield wait(.3,'jump')
    PAWN.stop_jumping()
    yield wait(1.8,'jump')
    check('jump_and_land',STATE['jump_max_z']-base>40 and not PAWN.character_movement.is_falling() and abs(position(PAWN)[2]-base)<10,jump_height_cm=STATE['jump_max_z']-base,landing_error_cm=abs(position(PAWN)[2]-base))
    assert_pose('jump')
    yield from route('to_cafe',OWNER)
    yield wait(.25)
    check('cafe_range_and_prompt',bool(prop('NearCafe')) and 'Talk' in widget_text('InteractionPrompt'),prompt=widget_text('InteractionPrompt'),distance_cm=PAWN.get_distance_to(OWNER))
    if not prop('NearCafe'):
        raise RuntimeError('Cafe route did not reach interaction range')
    initial_location = position(PAWN)
    look_at_actor(OWNER)
    yield wait(.4)
    verify_camera('gameplay_camera_orbits_toward_aoi')
    # Deliberately hold through multiple game frames. One physical press
    # should open exactly one line even if a driver repeats IE_Pressed.
    input_edge('E',True)
    yield wait(.55)
    partial=widget_text('DialogueBody')
    check('held_E_opens_one_typing_line',prop('ConversationOpen') and
          prop('DialogueStep')==1 and not prop('RevealNow') and
          0<len(partial)<len(prop('FullLine')),visible=partial,full_line=prop('FullLine'))
    input_edge('E',False)
    yield wait(.2)
    check('E_binding_opens_conversation', prop('ConversationOpen') and locks(True))
    if not prop('ConversationOpen'):
        raise RuntimeError('The E input did not open the nearby café conversation.')
    line = str(prop('FullLine'))
    yield from tap('E')
    check('E_repress_reveals_same_line', prop('ConversationOpen') and
          prop('DialogueStep') == 1 and prop('RevealNow') and
          widget_text('DialogueBody') == line, visible=widget_text('DialogueBody'))
    yield from tap('E')
    check('next_E_repress_opens_choices', prop('DialogueStep') == 3 and
          '2' in widget_text('ChoiceText'), choices=widget_text('ChoiceText'))
    yield from tap('Q')
    check('Q_binding_exits_conversation', not prop('ConversationOpen') and locks(False))
    input_edge('LeftShift', True)
    yield wait(.2)
    check('Shift_press_selects_running', abs(PAWN.character_movement.max_walk_speed - 430) < 1)
    input_edge('LeftShift', False)
    yield wait(.2)
    check('Shift_release_selects_walking', abs(PAWN.character_movement.max_walk_speed - 180) < 1)
    yield from tap('E')
    call('OpenConversation')  # repeated opens must not stack controller locks
    check('conversation_opens_and_locks',prop('ConversationOpen') and locks(True))
    yield wait(.3)
    partial = widget_text('DialogueBody')
    check('dialogue_typewriter_progress',0<len(partial)<len(prop('FullLine')),visible=partial,full_line=prop('FullLine'))
    yield move('movement_locked_during_conversation',initial_location[0]+100,initial_location[1],1.)
    check('conversation_prevents_movement',math.dist(position(PAWN),initial_location)<10)
    owner_location, player_location = position(OWNER), position(PAWN)
    desired_yaw = math.degrees(math.atan2(player_location[1]-owner_location[1],player_location[0]-owner_location[0])) + float(prop('FacingYawOffset'))
    facing_error = abs((OWNER.get_actor_rotation().yaw-desired_yaw+180)%360-180)
    check('cafe_owner_faces_player_during_dialogue',facing_error<20,
          yaw_error_degrees=facing_error,desired_actor_yaw=desired_yaw,
          actual_actor_yaw=OWNER.get_actor_rotation().yaw)
    yield dialogue_ready()
    yield from tap('E')
    yield wait(.15)
    check('two_choice_branch_visible',prop('DialogueStep')==3 and '1' in widget_text('ChoiceText') and '2' in widget_text('ChoiceText'),choices=widget_text('ChoiceText'))
    yield dialogue_ready()
    yield capture('02_DialogueChoices')
    yield from tap('Two')
    check('decline_keeps_quest_available',prop('QuestState')==0 and prop('DialogueStep')==2)
    yield from tap('Q')
    call('CloseConversation')
    check('close_restores_controls_balanced',not prop('ConversationOpen') and locks(False))
    # Actual resumed movement, then return on foot to the same conversation.
    yield move('movement_restored',initial_location[0]+70,initial_location[1],.35)
    check('movement_resumes_after_close',math.dist(position(PAWN),initial_location)>35)
    yield move('return_to_aoi',initial_location[0],initial_location[1],.35)
    yield from tap('E')
    yield dialogue_ready()
    yield from tap('E')
    yield from tap('One')
    check('accept_starts_tea_quest',prop('QuestState')==1 and prop('DialogueStep')==2)
    yield from tap('Q')
    yield wait(.2)
    check('quest_hud_requests_parcel','Collect' in widget_text('QuestText'),text=widget_text('QuestText'))
    # Re-opening during the errand must give the reminder, preserving state.
    yield from tap('E')
    check('active_quest_reminder',prop('QuestState')==1 and len(prop('FullLine'))>0,line=prop('FullLine'))
    yield from tap('Q')
    yield from route('to_parcel',PARCEL)
    yield wait(.25)
    check('parcel_range_and_prompt',bool(prop('NearParcel')) and 'Pick up' in widget_text('InteractionPrompt'),prompt=widget_text('InteractionPrompt'),distance_cm=PAWN.get_distance_to(PARCEL))
    if not prop('NearParcel'):
        raise RuntimeError('Parcel route did not reach pickup range')
    look_at_actor(PARCEL,-21.,38.)
    yield wait(.4)
    verify_camera('gameplay_camera_orbits_toward_parcel')
    yield capture('03_ParcelPrompt')
    yield from tap('E')
    yield wait(.2)
    check('parcel_collected_hidden_noncolliding',prop('QuestState')==2 and bool(PARCEL.get_editor_property('hidden')) and not PARCEL.get_actor_enable_collision())
    check('quest_hud_requests_return','Return' in widget_text('QuestText'),text=widget_text('QuestText'))
    yield from route('return_cafe',OWNER)
    yield wait(.25)
    check('returned_to_cafe_on_foot',bool(prop('NearCafe')),distance_cm=PAWN.get_distance_to(OWNER))
    if not prop('NearCafe'):
        raise RuntimeError('Return route missed Aoi')
    look_at_actor(OWNER)
    yield wait(.4)
    yield from tap('E')
    yield wait(.2)
    check('tea_quest_completed',prop('QuestState')==3 and 'Complete' in widget_text('QuestText'),line=prop('FullLine'),hud=widget_text('QuestText'))
    yield dialogue_ready()
    yield capture('04_QuestComplete')
    yield from tap('Q')
    check('final_controls_restored',locks(False) and not prop('ConversationOpen'))
    yield from tap('E')
    check('completed_quest_repeat_dialogue',prop('QuestState')==3,line=prop('FullLine'))
    yield from tap('Q')
    yield wait(.5)
    owner_mesh = OWNER.get_component_by_class(u.SkeletalMeshComponent) if OWNER else None
    if owner_mesh:
        before = pose.sample(owner_mesh,WORLD)
        yield wait(.6)
        after = pose.sample(owner_mesh,WORLD)
        measurement = pose.summarize([before,after])
        check('aoi_real_idle_joint_motion',measurement['evaluated_joint_motion'],**measurement)
    else:
        check('aoi_skeletal_component_exists',False)


def advance_task():
    global CURRENT
    CURRENT = next(PLAN)
    CURRENT['started'] = time.monotonic()
    CURRENT['game_started'] = float(u.GameplayStatics.get_time_seconds(WORLD))
    if CURRENT['kind']=='key':
        CURRENT['before_dialogue_state']=dialogue_state()
        input_edge(CURRENT['key'],True)
    if CURRENT['kind']=='capture':
        path = OUT/(CURRENT['name']+'.png')
        CURRENT['path'] = path
        CURRENT['before'] = (path.stat().st_mtime_ns,path.stat().st_size) if path.exists() else None
        u.SystemLibrary.execute_console_command(WORLD,'Shot SHOWUI filename="'+path.as_posix()+'" -nosuffix')


def tick(delta):
    global WORLD,PAWN,PC,INTERACTION,PARCEL,OWNER,PLAN,SEEN,LAST_GAME_SAMPLE,LAST_POSITION
    try:
        if time.monotonic()-START>420:
            raise RuntimeError('PIE validation timed out')
        WORLD = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
        pawn = u.GameplayStatics.get_player_character(WORLD,0) if WORLD else None
        if not pawn:
            if SEEN:
                raise RuntimeError('PIE ended before validation completed')
            return
        if not SEEN:
            PAWN,PC = pawn,u.GameplayStatics.get_player_controller(WORLD,0)
            instances = u.GameplayStatics.get_all_actors_of_class(WORLD,u.load_class(None,NPC))
            if len(instances)!=1:
                raise RuntimeError('Expected one cafe interaction actor, found '+str(len(instances)))
            INTERACTION=instances[0]
            PARCEL,OWNER=prop('Parcel'),prop('CafeOwner')
            if not PARCEL or not OWNER:
                raise RuntimeError('Cafe actor missing Parcel/CafeOwner reference')
            STATE['placements']={'spawn':position(PAWN),'cafe':position(INTERACTION),'parcel':position(PARCEL),'owner':position(OWNER)}
            SEEN=True
            STATE['status']='running_pie'
            PLAN=run_plan()
            advance_task()
        game_time=float(u.GameplayStatics.get_time_seconds(WORLD))
        p=position(PAWN)
        if p[2]<40:
            raise RuntimeError('Player fell below street surface')
        if game_time-LAST_GAME_SAMPLE>=.1:
            forward=PAWN.get_actor_forward_vector()
            sample={'game_seconds':game_time,'position_cm':p,'speed_cm_s':PAWN.get_velocity().length(),
                    'phase':CURRENT.get('name',CURRENT['kind']),
                    'phase_age_seconds':game_time-CURRENT['game_started'],
                    'actor_yaw_deg':PAWN.get_actor_rotation().yaw,'actor_forward_xy':[forward.x,forward.y],
                    'displacement_xy_cm':[p[i]-LAST_POSITION[i] for i in range(2)] if LAST_POSITION else [0.,0.]}
            if CURRENT['kind']=='move':
                sample['distance_to_goal_cm']=math.hypot(CURRENT['xy'][0]-p[0],CURRENT['xy'][1]-p[1])
            STATE['movement_samples'].append(sample)
            if LAST_POSITION:
                STATE['distance_cm']+=math.dist(p[:2],LAST_POSITION[:2])
            LAST_POSITION=p
            LAST_GAME_SAMPLE=game_time
            if CURRENT.get('pose'):
                STATE['poses'].setdefault(CURRENT['pose'],[]).append(pose.sample(PAWN.mesh,WORLD))
            if 'jump_max_z' in STATE:
                STATE['jump_max_z']=max(STATE['jump_max_z'],p[2])
        age=time.monotonic()-CURRENT['started']
        game_age=game_time-CURRENT['game_started']
        done=False
        if CURRENT['kind']=='wait':
            done=game_age>=CURRENT['seconds']
        elif CURRENT['kind']=='dialogue_ready':
            if widget_text('DialogueBody')==str(prop('FullLine')) and len(str(prop('FullLine')))>0:
                if 'ready_at' not in CURRENT:
                    CURRENT['ready_at']=game_time
                done=game_time-CURRENT['ready_at']>=.35
            else:
                CURRENT.pop('ready_at',None)
        elif CURRENT['kind']=='move':
            dx,dy=CURRENT['xy'][0]-p[0],CURRENT['xy'][1]-p[1]
            distance=math.hypot(dx,dy)
            if CURRENT['name']=='movement_locked_during_conversation':
                PAWN.add_movement_input(u.Vector(1,0,0),1.)
                done=game_age>=1.
            elif distance<25:
                PAWN.character_movement.stop_movement_immediately()
                check(CURRENT['name'],not PAWN.character_movement.is_falling(),position_cm=p,distance_to_goal_cm=distance)
                done=True
            else:
                # Ease input over the last 2.2m so a slow editor frame cannot
                # carry a full-speed pawn past a waypoint and reverse it again.
                # This changes only test input magnitude, never movement tuning.
                PAWN.add_movement_input(u.Vector(dx/distance,dy/distance,0),min(CURRENT['scale'],distance/220))
        elif CURRENT['kind']=='key':
            if not CURRENT['released'] and game_age>0 and (
                    dialogue_state()!=CURRENT['before_dialogue_state'] or game_age>=.5):
                STATE.setdefault('dialogue_input_response',[]).append({
                    'key':CURRENT['key'], 'before':CURRENT['before_dialogue_state'],
                    'after':dialogue_state(), 'elapsed_game_seconds':game_age})
                input_edge(CURRENT['key'],False)
                CURRENT['released']=True
                CURRENT['release_game_time']=game_time
            elif CURRENT['released']:
                done=game_time-CURRENT['release_game_time']>=.15
        elif CURRENT['kind']=='capture':
            path=CURRENT['path']
            if path.exists() and path.stat().st_size>1000:
                st=path.stat()
                if CURRENT['before']!=(st.st_mtime_ns,st.st_size):
                    with path.open('rb') as f:
                        header=f.read(24)
                    dimensions=list(struct.unpack('>II',header[16:24])) if header[:8]==b'\x89PNG\r\n\x1a\n' else None
                    valid_png = bool(dimensions and dimensions[0]>=640 and dimensions[1]>=360)
                    check(CURRENT['name']+'_genuine_ui_capture',valid_png,dimensions=dimensions,
                          actual_1080p=dimensions==[1920,1080],file=str(path),
                          method='Shot SHOWUI; direct Slate window capture; may include editor chrome when docked')
                    STATE['screenshots'][CURRENT['name']]=str(path)
                    STATE.setdefault('screenshot_dimensions',{})[CURRENT['name']]=dimensions
                    done=True
        if done:
            advance_task()
        elif age>CURRENT['timeout']:
            raise RuntimeError('Timed out: '+CURRENT.get('name',CURRENT['kind']))
    except StopIteration:
        finish()
    except Exception:
        finish(traceback.format_exc())


try:
    if LEVEL.is_in_play_in_editor():
        raise RuntimeError('Existing PIE session preserved; run outside PIE')
    if u.EditorLoadingAndSavingUtils.get_dirty_map_packages():
        raise RuntimeError('Unsaved map changes preserved; save normally first')
    editor_world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    if editor_world.get_path_name().split('.')[0]!=MAP and not LEVEL.load_level(MAP):
        raise RuntimeError('Unable to load milestone map')
    if os.environ.get('SAKURA_P14_ROUTE_JSON'):
        ROUTE_CONFIG=json.loads(Path(os.environ['SAKURA_P14_ROUTE_JSON']).read_text())
    u.EditorPythonScripting.set_keep_python_script_alive(True)
    SCRIPT_ALIVE=True
    STATE['status']='waiting_for_pie'
    write()
    HANDLE=u.register_slate_post_tick_callback(tick)
    LEVEL.editor_request_begin_play()
    OWNS_PIE=True
except Exception:
    finish(traceback.format_exc())
