"""Temporary PIE actor exercises imported skin and retargeted sequence playback.

Run from a full editor outside PIE. Saves no assets and changes no map actors.
Root agent owns launches. Output: Saved/Prompt14/skeletal_validation.json.
This is an isolated sequence test, not evidence of player locomotion selection.
"""
import importlib.util
import json
import os
import struct
import time
import traceback
from pathlib import Path
import unreal as u

module_path = Path(__file__).with_name('pose_evidence.py')
spec = importlib.util.spec_from_file_location('p14_pose_evidence', module_path)
pose = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pose)
OUT = Path(u.Paths.project_saved_dir())/'Prompt14'/'skeletal_validation.json'
OUT.parent.mkdir(parents=True, exist_ok=True)
CAPTURES = OUT.parent/'Skeletal'/time.strftime('run_%Y%m%d_%H%M%S')
CAPTURES.mkdir(parents=True, exist_ok=False)
DEST = '/Game/SakuraDays/Characters/FumiriyaCM'
STATE = {'status':'preparing', 'passed':False, 'clips':[], 'errors':[],
         'screenshots':{}, 'visual_review_required':True,
         'scope':'Isolated transient PIE actor. Real sequence time and component-space joint changes plus genuine Unreal captures; no pawn integration or keyboard claims.'}
LEVEL = u.get_editor_subsystem(u.LevelEditorSubsystem)
HANDLE, ACTOR, MESH = None, None, None
CAMERA, PC, PAWN = None, None, None
OWNS_PIE = False
SCRIPT_ALIVE = False
FINISHED = False
START = time.monotonic()
INDEX = -1
CLIP_START, LAST_SAMPLE = 0., -1.
CLIPS = []


def spawn_in_game(world, actor_class, transform):
    """Call stock reflected UFunctions hidden by BlueprintInternalUseOnly.

    Unlike EditorActorSubsystem, this creates the actor only in the PIE world.
    UE's Python Object.call_method builds a reflected wrapper for UFunctions
    even when no ordinary Python method was generated for the native function.
    """
    library = u.get_default_object(u.GameplayStatics)
    actor = library.call_method('BeginDeferredActorSpawnFromClass', (
        world, actor_class, transform, u.SpawnActorCollisionHandlingMethod.ALWAYS_SPAWN,
        None, u.SpawnActorScaleMethod.MULTIPLY_WITH_ROOT))
    if not actor:
        raise RuntimeError('Deferred PIE spawn returned no '+actor_class.__name__)
    return library.call_method('FinishSpawningActor', (
        actor, transform, u.SpawnActorScaleMethod.MULTIPLY_WITH_ROOT))


def png_size(path):
    if path.exists():
        header = path.read_bytes()[:24]
        if header[:8] == b'\x89PNG\r\n\x1a\n':
            return list(struct.unpack('>II',header[16:24]))
    return None


def write():
    OUT.write_text(json.dumps(STATE, indent=2), encoding='utf8')


def finish(error=None):
    global HANDLE, FINISHED
    if FINISHED:
        return
    FINISHED = True
    if error:
        STATE['errors'].append(str(error))
    for capture in STATE['screenshots'].values():
        capture['dimensions'] = png_size(Path(capture['path']))
        capture['exists'] = capture['dimensions'] is not None
        capture['actual_1080p'] = capture['dimensions'] == [1920,1080]
        if not capture['exists']:
            STATE['errors'].append('Unreal screenshot missing: '+capture['path'])
    STATE['status'] = 'complete' if not STATE['errors'] else 'failed'
    STATE['passed'] = not STATE['errors'] and bool(STATE['clips']) and all(c.get('passed',False) for c in STATE['clips'])
    write()
    if HANDLE is not None:
        u.unregister_slate_post_tick_callback(HANDLE)
        HANDLE = None
    if ACTOR:
        ACTOR.destroy_actor()
    if CAMERA:
        CAMERA.destroy_actor()
    if OWNS_PIE and LEVEL.is_in_play_in_editor():
        LEVEL.editor_request_end_play()
    u.log('P14_SKELETAL_FINISHED '+json.dumps({'passed':STATE['passed'],'report':str(OUT),'errors':STATE['errors']}))
    if SCRIPT_ALIVE and os.environ.get('SAKURA_P14_TEST_EXIT', '1') == '1':
        closing = time.monotonic()
        close_handle = [None]
        def close_editor(delta):
            if time.monotonic()-closing >= 3 and not LEVEL.is_in_play_in_editor():
                u.unregister_slate_post_tick_callback(close_handle[0])
                u.EditorPythonScripting.set_keep_python_script_alive(False)
        close_handle[0] = u.register_slate_post_tick_callback(close_editor)


def tick(delta):
    global ACTOR, MESH, INDEX, CLIP_START, LAST_SAMPLE, CAMERA, PC, PAWN
    try:
        if time.monotonic()-START > 150:
            raise RuntimeError('Skeletal test timed out')
        world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
        if not world:
            return
        game_time = float(u.GameplayStatics.get_time_seconds(world))
        if not ACTOR:
            PAWN = u.GameplayStatics.get_player_pawn(world, 0)
            if not PAWN:
                return
            # A game-world-only actor near the player, never an editor asset.
            p = PAWN.get_actor_location()
            transform = u.Transform(location=u.Vector(p.x+150,p.y,p.z-90))
            ACTOR = spawn_in_game(world,u.SkeletalMeshActor,transform)
            MESH = ACTOR.skeletal_mesh_component
            MESH.set_skeletal_mesh_asset(u.load_asset(DEST+'/SK_SakuradaFumiriya'))
            MESH.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            MESH.set_editor_property('visibility_based_anim_tick_option',u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
            STATE['runtime_world'] = world.get_path_name()
            STATE['temporary_actor'] = ACTOR.get_path_name()
            focus = u.Vector(p.x+150,p.y,p.z-90+90)
            camera_location = u.Vector(p.x+490,p.y-90,p.z-90+125)
            rotation = u.MathLibrary.find_look_at_rotation(camera_location,focus)
            CAMERA = spawn_in_game(world,u.CameraActor,u.Transform(location=camera_location))
            CAMERA.set_actor_rotation(rotation,False)
            CAMERA.camera_component.set_field_of_view(55.)
            PC = u.GameplayStatics.get_player_controller(world,0)
            PC.set_view_target_with_blend(CAMERA,0.)
            STATE['camera'] = {'position_cm':[camera_location.x,camera_location.y,camera_location.z],
                'rotation_deg':[rotation.pitch,rotation.yaw,rotation.roll], 'horizontal_fov':55.}
        if INDEX < 0 or game_time-CLIP_START >= 1.6:
            if INDEX >= 0:
                clip = STATE['clips'][-1]
                clip['measurement'] = pose.summarize(clip['samples'])
                m = clip['measurement']
                clip['passed'] = m['evaluated_joint_motion'] and m['sequence_time_progress'] and m['game_time_interval_seconds'] > .5
                if not clip['passed']:
                    STATE['errors'].append('No measured pose/time progression: '+clip['asset'])
                write()
            INDEX += 1
            if INDEX >= len(CLIPS):
                finish()
                return
            category, asset = CLIPS[INDEX]
            MESH.play_animation(asset, True)
            CLIP_START, LAST_SAMPLE = game_time, -1.
            STATE['clips'].append({'category':category,'asset':asset.get_path_name(),'samples':[]})
        if game_time-CLIP_START > .15 and game_time-LAST_SAMPLE >= .10:
            STATE['clips'][-1]['samples'].append(pose.sample(MESH,world))
            LAST_SAMPLE = game_time
        category = STATE['clips'][-1]['category']
        if category in ('idle','walk','run') and game_time-CLIP_START >= .7 and category not in STATE['screenshots']:
            path = CAPTURES/(category+'.png')
            STATE['screenshots'][category] = {'path':str(path),'game_seconds':game_time,
                'source':'Unreal HighResShot of live PIE skeletal sequence, no postprocessing outside engine'}
            u.SystemLibrary.execute_console_command(world, 'HighResShot 1920x1080 filename="'+str(path).replace('\\','/')+'"',PC)
    except Exception:
        finish(traceback.format_exc())


try:
    if LEVEL.is_in_play_in_editor():
        raise RuntimeError('Run outside PIE; existing session preserved')
    if u.EditorLoadingAndSavingUtils.get_dirty_map_packages():
        raise RuntimeError('Unsaved map preserved; save normally before testing')
    mesh = u.load_asset(DEST+'/SK_SakuradaFumiriya')
    if not mesh:
        raise RuntimeError('Imported Fumiriya skeletal mesh missing')
    assets = [u.load_asset(p) for p in u.EditorAssetLibrary.list_assets(DEST+'/Animations',True,False)]
    sequences = [a for a in assets if isinstance(a,u.AnimSequence)]
    STATE['available_sequences'] = [a.get_path_name() for a in sequences]
    for category in ('idle','walk','run','jump'):
        tokens = ('run', 'jog') if category == 'run' else (category,)
        matches = [a for a in sequences if any(token in a.get_name().lower() for token in tokens)]
        # Prefer ordinary forward locomotion over backward/strafe or wall-jump
        # variants. The template names its running gait "Jog".
        matches.sort(key=lambda a: (
            0 if a.get_name().lower().endswith('_fwd') else 1,
            0 if a.get_name().lower().endswith('_'+category) else 1,
            a.get_name()))
        if not matches:
            raise RuntimeError('Missing retargeted '+category+' sequence')
        CLIPS.append((category,matches[0]))
    turns = [a for a in sequences if 'turn' in a.get_name().lower()]
    if turns:
        CLIPS.append(('turn_clip',turns[0]))
    STATE['turn_note'] = 'Explicit turn clip sampled' if turns else 'No separate turn clip found; pawn turning and joint motion must be measured by integration test.'
    u.EditorPythonScripting.set_keep_python_script_alive(True)
    SCRIPT_ALIVE = True
    STATE['status'] = 'waiting_for_pie'
    write()
    HANDLE = u.register_slate_post_tick_callback(tick)
    LEVEL.editor_request_begin_play()
    OWNS_PIE = True
except Exception:
    finish(traceback.format_exc())
