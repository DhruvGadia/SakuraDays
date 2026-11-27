"""Validate a player candidate in real PIE before assigning it to the street.

Temporarily overrides the editor World's GameMode in memory, starts PIE, then
restores the original override. No asset or map is saved. Movement uses the
possessed pawn's ordinary movement input, never teleportation. StartRunning /
StopRunning exercise the same Blueprint functions as Shift, but this does not
claim a hardware keyboard test. Root owns the single Editor process launch.
"""
import hashlib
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
MODE = '/Game/SakuraDays/Blueprints/BP_SakuraGameMode.BP_SakuraGameMode_C'
SKIN = '/Game/SakuraDays/Characters/FumiriyaCM/SK_SakuradaFumiriya.SK_SakuradaFumiriya'
ROOT = Path(u.Paths.project_dir())
OUT = ROOT/'Saved/Prompt14'
OUT.mkdir(parents=True,exist_ok=True)
CAPTURES = OUT/'PlayerCandidate'/time.strftime('run_%Y%m%d_%H%M%S')
CAPTURES.mkdir(parents=True,exist_ok=False)
REPORT = OUT/'player_validation.json'
STATE = {'status':'preparing','passed':False,'checks':[],'errors':[],
         'poses':{},'movement_samples':[],'screenshots':{},'distance_cm':0.,
         'visual_review_required':True,'hardware_input_verified':False,
         'scope':'Real candidate pawn possession, runtime animation, movement input and genuine Unreal captures. No map saves, actor teleports or physical-key claims.'}
LEVEL = u.get_editor_subsystem(u.LevelEditorSubsystem)
HANDLE = None
WORLD = PAWN = PC = CAMERA = EDITOR_SETTINGS = ORIGINAL_MODE = None
PLAN = CURRENT = None
OWNS_PIE = SCRIPT_ALIVE = FINISHED = SEEN = OVERRIDE_SET = False
START = time.monotonic()
LAST_SAMPLE = -1.
LAST_POSITION = None
LAST_TICK_GAME = None
DISK_BEFORE = {}


def write():
    STATE['elapsed_seconds'] = time.monotonic()-START
    REPORT.write_text(json.dumps(STATE,indent=2),encoding='utf8')


def check(name,passed,**details):
    STATE['checks'].append(dict(name=name,passed=bool(passed),**details))
    if not passed:
        STATE['errors'].append(name+' failed')
    write()
    u.log('P14_CANDIDATE_CHECK '+name+': '+str(bool(passed)))


def path_name(obj):
    return obj.get_path_name() if obj else None


def position(actor):
    p=actor.get_actor_location()
    return [float(p.x),float(p.y),float(p.z)]


def disk_hashes():
    # The map and project defaults must remain byte-for-byte unchanged.
    files=[ROOT/'Content/SakuraDays/Maps/L_SakuraStreet.umap',ROOT/'sakuradays.uproject',ROOT/'Config/DefaultEngine.ini']
    return {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files if p.exists()}


def restore_override():
    global OVERRIDE_SET
    if OVERRIDE_SET:
        EDITOR_SETTINGS.set_editor_property('default_game_mode',ORIGINAL_MODE)
        OVERRIDE_SET=False
        STATE['editor_game_mode_restored'] = path_name(EDITOR_SETTINGS.get_editor_property('default_game_mode'))==path_name(ORIGINAL_MODE)


def finish(error=None):
    global HANDLE,FINISHED
    if FINISHED:
        return
    FINISHED=True
    if error:
        STATE['errors'].append(str(error))
    if PAWN:
        PAWN.stop_jumping()
        PAWN.character_movement.stop_movement_immediately()
    if CAMERA:
        if PC and PAWN:
            PC.set_view_target_with_blend(PAWN,0.)
        CAMERA.destroy_actor()
    if HANDLE is not None:
        u.unregister_slate_post_tick_callback(HANDLE)
        HANDLE=None
    restore_override()
    if DISK_BEFORE:
        check('map_and_project_disk_bytes_preserved',DISK_BEFORE==disk_hashes(),before=DISK_BEFORE,after=disk_hashes())
    STATE['dirty_map_packages_after_restore']=[p.get_name() for p in u.EditorLoadingAndSavingUtils.get_dirty_map_packages()]
    STATE['status']='failed' if STATE['errors'] else 'complete'
    STATE['passed']=not STATE['errors'] and bool(STATE['checks'])
    write()
    if OWNS_PIE and LEVEL.is_in_play_in_editor():
        LEVEL.editor_request_end_play()
    u.log('P14_PLAYER_CANDIDATE_FINISHED '+json.dumps({'passed':STATE['passed'],'report':str(REPORT),'errors':STATE['errors']}))
    if SCRIPT_ALIVE and os.environ.get('SAKURA_P14_TEST_EXIT','1')=='1':
        closing=time.monotonic()
        close_handle=[None]
        def close_editor(delta):
            if time.monotonic()-closing>=3 and not LEVEL.is_in_play_in_editor():
                u.unregister_slate_post_tick_callback(close_handle[0])
                u.EditorPythonScripting.set_keep_python_script_alive(False)
        close_handle[0]=u.register_slate_post_tick_callback(close_editor)


def spawn_camera():
    """Stock reflected deferred spawn, only in PIE; no editor actors."""
    global CAMERA
    p=PAWN.get_actor_location()
    forward=PAWN.get_actor_forward_vector()
    right=PAWN.get_actor_right_vector()
    location=u.Vector(p.x+forward.x*340-right.x*85,p.y+forward.y*340-right.y*85,p.z+35)
    transform=u.Transform(location=location)
    lib=u.get_default_object(u.GameplayStatics)
    CAMERA=lib.call_method('BeginDeferredActorSpawnFromClass',(
        WORLD,u.CameraActor,transform,u.SpawnActorCollisionHandlingMethod.ALWAYS_SPAWN,
        None,u.SpawnActorScaleMethod.MULTIPLY_WITH_ROOT))
    CAMERA=lib.call_method('FinishSpawningActor',(CAMERA,transform,u.SpawnActorScaleMethod.MULTIPLY_WITH_ROOT))
    CAMERA.set_actor_rotation(u.MathLibrary.find_look_at_rotation(location,p),False)
    CAMERA.camera_component.set_field_of_view(55.)
    PC.set_view_target_with_blend(CAMERA,0.)


def template_component(component_class):
    blueprint=u.load_asset('/Game/ThirdPerson/Blueprints/BP_ThirdPersonCharacter')
    default=u.get_default_object(u.BlueprintEditorLibrary.generated_class(blueprint))
    component=default.get_component_by_class(component_class)
    if component:
        return component
    subsystem=u.get_engine_subsystem(u.SubobjectDataSubsystem)
    library=u.SubobjectDataBlueprintFunctionLibrary
    for handle in subsystem.k2_gather_subobject_data_for_blueprint(blueprint):
        obj=library.get_object(library.get_data(handle))
        if isinstance(obj,component_class):
            return obj
    return None


def wait(seconds,pose_name=None):
    return {'kind':'wait','seconds':seconds,'pose':pose_name,'timeout':seconds+40}


def move(name,x,y,pose_name):
    return {'kind':'move','name':name,'xy':(x,y),'pose':pose_name,'timeout':35}


def capture(name):
    return {'kind':'capture','name':name,'timeout':30}


def assert_pose(name):
    measurement=pose.summarize(STATE['poses'].get(name,[]))
    check(name+'_evaluated_joint_motion',measurement['evaluated_joint_motion'],**measurement)


def speed(name):
    samples=[s['speed_cm_s'] for s in STATE['movement_samples'] if s['phase']==name]
    moving=sorted(s for s in samples if s>10)
    return {'peak_cm_s':max(samples,default=0.),'moving_median_cm_s':moving[len(moving)//2] if moving else 0.,'samples':len(samples)}


def turning_evidence(phase, yaw_before, intended_yaw):
    """Measure the actual reversal, not a later waypoint correction's yaw.

    Require several consecutive moving samples that both travel and face the
    intended direction after a substantial actor turn. A single transient spin
    or sideways/backwards traversal therefore cannot pass this check.
    """
    samples=[s for s in STATE['movement_samples'] if s['phase']==phase]
    heading=(math.cos(math.radians(intended_yaw)), math.sin(math.radians(intended_yaw)))
    longest_seconds=0.
    longest_count=0
    run_start=None
    run_count=0
    qualified_run=False
    peak_yaw_change=0.
    evidence=[]
    for sample in samples:
        yaw_change=abs((sample['yaw']-yaw_before+180)%360-180)
        peak_yaw_change=max(peak_yaw_change,yaw_change)
        facing=(math.cos(math.radians(sample['yaw'])),math.sin(math.radians(sample['yaw'])))
        velocity=sample['velocity_cm_s']
        horizontal_speed=math.hypot(velocity[0],velocity[1])
        face_alignment=facing[0]*heading[0]+facing[1]*heading[1]
        travel_alignment=(velocity[0]*heading[0]+velocity[1]*heading[1])/horizontal_speed if horizontal_speed>1. else 0.
        aligned=yaw_change>100 and horizontal_speed>50 and face_alignment>.9 and travel_alignment>.9
        evidence.append({'game_seconds':sample['game_seconds'],'yaw_change_degrees':yaw_change,
                         'facing_alignment':face_alignment,'travel_alignment':travel_alignment,
                         'moving_aligned':aligned})
        if aligned:
            if run_start is None:
                run_start=sample['game_seconds']
                run_count=0
            run_count+=1
            run_seconds=sample['game_seconds']-run_start
            longest_seconds=max(longest_seconds,run_seconds)
            longest_count=max(longest_count,run_count)
            qualified_run=qualified_run or (run_seconds>=.5 and run_count>=3)
        else:
            run_start=None
            run_count=0
    return {'passed':qualified_run,
            'maximum_yaw_change_degrees':peak_yaw_change,
            'sustained_alignment_seconds':longest_seconds,
            'longest_aligned_sample_count':longest_count,
            'intended_heading_degrees':intended_yaw,'samples':evidence}


def orientation_evidence():
    """Measure toes and eye midpoint relative to the actor's actual forward."""
    names=('J_Bip_L_Foot','J_Bip_R_Foot','J_Bip_L_ToeBase','J_Bip_R_ToeBase',
           'J_Bip_C_Head','J_Adj_L_FaceEye','J_Adj_R_FaceEye')
    component,world={},{}
    for name in names:
        if PAWN.mesh.get_bone_index(name)<0:
            raise RuntimeError('Orientation reference bone missing: '+name)
        for result,space in ((component,u.RelativeTransformSpace.RTS_COMPONENT),(world,u.RelativeTransformSpace.RTS_WORLD)):
            v=PAWN.mesh.get_bone_transform(name,space).translation
            result[name]=[float(v.x),float(v.y),float(v.z)]
    def delta(a,b):
        return [a[i]-b[i] for i in range(3)]
    component_toes={side:delta(component['J_Bip_'+side+'_ToeBase'],component['J_Bip_'+side+'_Foot']) for side in ('L','R')}
    world_toes={side:delta(world['J_Bip_'+side+'_ToeBase'],world['J_Bip_'+side+'_Foot']) for side in ('L','R')}
    eyes=[(world['J_Adj_L_FaceEye'][i]+world['J_Adj_R_FaceEye'][i])*.5 for i in range(3)]
    face=delta(eyes,world['J_Bip_C_Head'])
    forward=PAWN.get_actor_forward_vector()
    def alignment(v):
        length=math.hypot(v[0],v[1])
        return (v[0]*forward.x+v[1]*forward.y)/length if length>.001 else None
    toes=[(world_toes['L'][i]+world_toes['R'][i])*.5 for i in range(3)]
    actor_rotation=PAWN.get_actor_rotation()
    relative_rotation=PAWN.mesh.get_editor_property('relative_rotation')
    evidence={'bones_component_space_cm':component,'bones_world_space_cm':world,
              'toe_minus_foot_component_space_cm':component_toes,
              'toe_minus_foot_world_space_cm':world_toes,
              'eye_midpoint_minus_head_world_cm':face,
              'actor_rotation_deg':[actor_rotation.pitch,actor_rotation.yaw,actor_rotation.roll],
              'mesh_relative_rotation_deg':[relative_rotation.pitch,relative_rotation.yaw,relative_rotation.roll],
              'toe_forward_alignment':alignment(toes),'face_forward_alignment':alignment(face),
              'scope':'Horizontal toe direction and eye midpoint offset are orientation checks; front/side captures still require visual inspection.'}
    STATE['orientation']=evidence
    check('geometry_faces_actor_forward',evidence['toe_forward_alignment'] is not None and evidence['toe_forward_alignment']>.5
          and evidence['face_forward_alignment'] is not None and evidence['face_forward_alignment']>.3,**evidence)


def plan():
    movement = PAWN.character_movement
    STATE['rotation_settings'] = {
        'controller_yaw': PAWN.get_editor_property('use_controller_rotation_yaw'),
        'orient_to_move': movement.get_editor_property('orient_rotation_to_movement'),
        'use_controller_desired': movement.get_editor_property('use_controller_desired_rotation'),
        'rate_yaw': movement.get_editor_property('rotation_rate').yaw,
        'root_motion_mode': str(PAWN.mesh.get_anim_instance().get_editor_property('root_motion_mode')),
    }
    STATE['player_class']=PAWN.get_class().get_path_name()
    check('candidate_possessed',PAWN.get_class().get_path_name()==PLAYER and PAWN.is_player_controlled(),actual_class=PAWN.get_class().get_path_name())
    check('candidate_imported_mesh',path_name(PAWN.mesh.get_skeletal_mesh_asset())==SKIN,mesh=path_name(PAWN.mesh.get_skeletal_mesh_asset()))
    instance=PAWN.mesh.get_anim_instance()
    check('retargeted_animation_blueprint_running',bool(instance) and 'SD_ABP_Unarmed_C' in instance.get_class().get_name(),actual_class=path_name(instance.get_class()) if instance else None)
    camera=PAWN.get_component_by_class(u.CameraComponent)
    arm=PAWN.get_component_by_class(u.SpringArmComponent)
    template_camera=template_component(u.CameraComponent)
    template_arm=template_component(u.SpringArmComponent)
    values={}
    camera_ok=all(v is not None for v in (camera,arm,template_camera,template_arm))
    if camera_ok:
        for name,current,original in [('field_of_view',camera,template_camera),('target_arm_length',arm,template_arm),('use_pawn_control_rotation',arm,template_arm),('do_collision_test',arm,template_arm)]:
            a,b=current.get_editor_property(name),original.get_editor_property(name)
            values[name]={'candidate':a,'template':b}
            camera_ok=camera_ok and a==b
    check('working_template_camera_preserved',camera_ok,values=values)
    check('normal_player_view_target',PC.get_view_target()==PAWN)
    u.AutomationLibrary.finish_loading_before_screenshot()
    STATE['assigned_materials'] = [path_name(PAWN.mesh.get_material(i)) for i in range(PAWN.mesh.get_num_materials())]
    yield wait(2.,'idle')
    assert_pose('idle')
    orientation_evidence()
    yield capture('01_CandidateGameplayRear')
    spawn_camera()
    yield wait(1.5)
    yield capture('02_CandidateFront')
    PC.set_view_target_with_blend(PAWN,0.)
    start=position(PAWN)
    STATE['start_position_cm']=start
    PAWN.call_method('StopRunning')
    yield move('walk',start[0]+220,start[1],'walk')
    assert_pose('walk')
    PAWN.call_method('StartRunning')
    yield move('run',start[0]+850,start[1],'run')
    assert_pose('run')
    walk,run=speed('walk'),speed('run')
    check('walk_run_speed_selection',150<=walk['peak_cm_s']<=220 and 360<=run['peak_cm_s']<=480 and run['moving_median_cm_s']>walk['moving_median_cm_s']*1.35,walk=walk,run=run)
    yaw_before=PAWN.get_actor_rotation().yaw
    turn_start=position(PAWN)
    intended_yaw=math.degrees(math.atan2(start[1]-turn_start[1],start[0]+250-turn_start[0]))
    yield move('turn_and_return',start[0]+250,start[1],'turn')
    turning=turning_evidence('turn_and_return',yaw_before,intended_yaw)
    turning_passed=turning.pop('passed')
    check('character_rotation_follows_movement',turning_passed,**turning)
    assert_pose('turn')
    PAWN.call_method('StopRunning')
    yield wait(.4)
    base=position(PAWN)[2]
    STATE['jump_max_z']=base
    PAWN.jump()
    yield wait(.3,'jump')
    PAWN.stop_jumping()
    yield wait(1.8,'jump')
    height=STATE['jump_max_z']-base
    error=abs(position(PAWN)[2]-base)
    check('jump_and_land_collision',height>40 and error<10 and not PAWN.character_movement.is_falling(),height_cm=height,landing_error_cm=error)
    assert_pose('jump')
    yield capture('03_CandidateAfterMovement')
    yield wait(1.,'idle_after_movement')
    assert_pose('idle_after_movement')
    check('stopped_without_drift',PAWN.get_velocity().length()<1.,velocity_cm_s=PAWN.get_velocity().length())
    STATE['end_position_cm']=position(PAWN)


def advance():
    global CURRENT
    CURRENT=next(PLAN)
    CURRENT['started']=time.monotonic()
    CURRENT['game_started']=float(u.GameplayStatics.get_time_seconds(WORLD))
    if CURRENT['kind']=='capture':
        path=CAPTURES/(CURRENT['name']+'.png')
        CURRENT['path']=path
        u.SystemLibrary.execute_console_command(WORLD,'HighResShot 1920x1080 filename="'+path.as_posix()+'"',PC)


def tick(delta):
    global WORLD,PAWN,PC,SEEN,PLAN,LAST_POSITION,LAST_SAMPLE,LAST_TICK_GAME
    try:
        if time.monotonic()-START>240:
            raise RuntimeError('Candidate validation timed out')
        WORLD=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
        pawn=u.GameplayStatics.get_player_character(WORLD,0) if WORLD else None
        if not pawn:
            if SEEN:
                raise RuntimeError('PIE ended before candidate validation completed')
            return
        if not SEEN:
            PAWN,PC=pawn,u.GameplayStatics.get_player_controller(WORLD,0)
            SEEN=True
            restore_override()  # PIE already copied the candidate mode.
            STATE['runtime_world']=WORLD.get_path_name()
            STATE['status']='running_pie'
            PLAN=plan()
            advance()
        if CURRENT is None or FINISHED:
            return  # Shader completion may pump Slate while plan() is initializing.
        game_time=float(u.GameplayStatics.get_time_seconds(WORLD))
        game_step=max(1./60.,min(.5,game_time-LAST_TICK_GAME)) if LAST_TICK_GAME is not None else 1./60.
        LAST_TICK_GAME=game_time
        p=position(PAWN)
        if p[2]<40:
            raise RuntimeError('Candidate fell below the street')
        if game_time-LAST_SAMPLE>=.1:
            velocity=PAWN.get_velocity()
            STATE['movement_samples'].append({'game_seconds':game_time,'position_cm':p,'speed_cm_s':velocity.length(),
                                              'velocity_cm_s':[float(velocity.x),float(velocity.y),float(velocity.z)],
                                              'yaw':PAWN.get_actor_rotation().yaw,'phase':CURRENT.get('name',CURRENT['kind'])})
            if LAST_POSITION:
                STATE['distance_cm']+=math.dist(p[:2],LAST_POSITION[:2])
            LAST_POSITION=p
            LAST_SAMPLE=game_time
            if CURRENT.get('pose'):
                STATE['poses'].setdefault(CURRENT['pose'],[]).append(pose.sample(PAWN.mesh,WORLD))
            if 'jump_max_z' in STATE:
                STATE['jump_max_z']=max(STATE['jump_max_z'],p[2])
        age=time.monotonic()-CURRENT['started']
        done=False
        if CURRENT['kind']=='wait':
            done=game_time-CURRENT['game_started']>=CURRENT['seconds']
        elif CURRENT['kind']=='move':
            dx,dy=CURRENT['xy'][0]-p[0],CURRENT['xy'][1]-p[1]
            distance=math.hypot(dx,dy)
            if distance<20:
                PAWN.character_movement.stop_movement_immediately()
                check(CURRENT['name']+'_navigation',not PAWN.character_movement.is_falling(),distance_to_goal_cm=distance,position_cm=p)
                done=True
            else:
                # The test driver uses analogue input to brake before arriving.
                # Editor capture stalls can make game ticks ~0.33s, so a fixed
                # 100cm slowdown radius previously overshot then reversed the
                # pawn again; this was a driver artifact, not broken turning.
                max_speed=float(PAWN.character_movement.get_editor_property('max_walk_speed'))
                lookahead=max(.45,game_step*2.)
                input_scale=min(1.,distance/max(1.,max_speed*lookahead))
                PAWN.add_movement_input(u.Vector(dx/distance,dy/distance,0),input_scale)
        elif CURRENT['kind']=='capture':
            path=CURRENT['path']
            if path.exists() and path.stat().st_size>1000:
                header=path.read_bytes()[:24]
                dimensions=list(struct.unpack('>II',header[16:24])) if header[:8]==b'\x89PNG\r\n\x1a\n' else None
                check(CURRENT['name']+'_genuine_capture',dimensions==[1920,1080],dimensions=dimensions,file=str(path),source='Unreal HighResShot during live candidate PIE')
                STATE['screenshots'][CURRENT['name']]={'path':str(path),'dimensions':dimensions}
                done=True
        if done:
            advance()
        elif age>CURRENT['timeout']:
            raise RuntimeError('Candidate step timed out: '+CURRENT.get('name',CURRENT['kind']))
    except StopIteration:
        finish()
    except Exception:
        finish(traceback.format_exc())


try:
    if LEVEL.is_in_play_in_editor():
        raise RuntimeError('Existing PIE session preserved; run outside PIE')
    if u.EditorLoadingAndSavingUtils.get_dirty_map_packages():
        raise RuntimeError('Unsaved map preserved; save normally before testing')
    editor_world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    if editor_world.get_path_name().split('.')[0]!=MAP:
        if not LEVEL.load_level(MAP):
            raise RuntimeError('Milestone map unavailable')
        editor_world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    mode=u.load_class(None,MODE)
    if not mode or not u.load_class(None,PLAYER):
        raise RuntimeError('Prepare player and game-mode candidates before testing')
    DISK_BEFORE=disk_hashes()
    EDITOR_SETTINGS=editor_world.get_world_settings()
    ORIGINAL_MODE=EDITOR_SETTINGS.get_editor_property('default_game_mode')
    STATE['original_editor_game_mode']=path_name(ORIGINAL_MODE)
    EDITOR_SETTINGS.set_editor_property('default_game_mode',mode)
    OVERRIDE_SET=True
    u.EditorPythonScripting.set_keep_python_script_alive(True)
    SCRIPT_ALIVE=True
    STATE['status']='waiting_for_pie'
    write()
    HANDLE=u.register_slate_post_tick_callback(tick)
    LEVEL.editor_request_begin_play()
    OWNS_PIE=True
except Exception:
    finish(traceback.format_exc())
