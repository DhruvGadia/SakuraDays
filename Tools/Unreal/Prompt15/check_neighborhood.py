"""Walk the saved residential route in both directions and capture its street views in PIE."""
import json
import math
import runpy
import statistics
import struct
import time
import traceback
from pathlib import Path

import unreal as u

MAP = '/Game/SakuraDays/Maps/L_SakuraStreet'
OUT = Path(u.Paths.project_saved_dir()).resolve() / 'TownExpansion' / time.strftime('%Y%m%d_%H%M%S')
OUT.mkdir(parents=True, exist_ok=True)
route = runpy.run_path(str(Path(__file__).with_name('build_neighborhood.py')))['WALK_ROUTE']
level = u.get_editor_subsystem(u.LevelEditorSubsystem)
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
report = {'map': MAP, 'route': [], 'captures': []}
started = time.monotonic()
walking_intervals = []


def walk(pawn, x, y):
    deadline = time.monotonic() + 60
    previous_tick = None
    while time.monotonic() < deadline:
        now = time.perf_counter()
        if previous_tick is not None:
            walking_intervals.append((now - previous_tick) * 1000)
        previous_tick = now
        pos = pawn.get_actor_location()
        dx, dy = x - pos.x, y - pos.y
        distance = math.hypot(dx, dy)
        if pos.z < 40:
            raise RuntimeError(f'Player fell below the street at {pos}')
        if distance < 26:
            if pawn.character_movement.is_falling():
                yield
                continue
            pawn.character_movement.stop_movement_immediately()
            report['route'].append([round(pos.x), round(pos.y), round(pos.z)])
            return
        pawn.add_movement_input(u.Vector(dx/distance, dy/distance, 0), min(1, distance/180))
        yield
    raise RuntimeError(f'Could not walk to ({x}, {y}) from {pawn.get_actor_location()}')


def picture(world, name):
    until = time.monotonic() + 2
    while time.monotonic() < until:
        yield
    path = OUT / (name + '.png')
    pc = u.GameplayStatics.get_player_controller(world, 0)
    u.SystemLibrary.execute_console_command(world, f'HighResShot 1920x1080 filename="{path.as_posix()}"', pc)
    deadline = time.monotonic() + 25
    while time.monotonic() < deadline:
        if path.exists() and path.stat().st_size > 1024:
            with path.open('rb') as f:
                header = f.read(24)
                f.seek(-8, 2)
                complete = b'IEND' in f.read() and struct.unpack('>II', header[16:24]) == (1920, 1080)
            if complete:
                report['captures'].append(path.name)
                # Hold the view until pending viewport capture frames have drained.
                hold = time.monotonic() + 2
                while time.monotonic() < hold:
                    yield
                return
        yield
    raise RuntimeError(f'Capture failed for {name}')


def survey():
    world = None
    while time.monotonic() - started < 60:
        world = editor.get_game_world()
        pawn = u.GameplayStatics.get_player_character(world, 0) if world else None
        if pawn:
            break
        yield
    else:
        raise RuntimeError('No possessed player in PIE')
    pc = u.GameplayStatics.get_player_controller(world, 0)
    assert pawn.get_class().get_name() == 'BP_SakuraPlayer_C'
    assert len(u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None,
               '/Game/SakuraDays/NPC/BP_CafeInteraction.BP_CafeInteraction_C'))) == 1
    spawn = pawn.get_actor_location()
    cams = u.GameplayStatics.get_all_actors_of_class(world, u.CameraActor)
    reference = next(c for c in cams if c.get_actor_label() == 'CAM_SakuraStreet_Reference')
    pc.set_view_target_with_blend(reference, 0)
    yield from picture(world, 'Reference')
    # Adjust the PIE copy of the spare street camera for the two inspection views.
    camera = next(c for c in cams if c.get_actor_label() == 'JP_Camera_MainStreet')
    camera.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    camera.set_actor_location(u.Vector(-425, -25, 265), False, False)
    camera.set_actor_rotation(u.Rotator(pitch=-14, yaw=2, roll=0), False)
    pc.set_view_target_with_blend(camera, 0)
    yield from picture(world, 'RoadPaint')
    camera.set_actor_location(u.Vector(1600, -275, 175), False, False)
    camera.set_actor_rotation(u.Rotator(pitch=0, yaw=87, roll=0), False)
    yield from picture(world, 'AcrossStreet')
    pc.set_view_target_with_blend(pawn, 0)
    for index, (x, y) in enumerate(route):
        yield from walk(pawn, x, y)
        if index == 3:
            pc.set_control_rotation(u.Rotator(pitch=-6, yaw=180, roll=0))
            yield from picture(world, 'ResidentialEntrance')
    dx, dy = route[-2][0]-route[-1][0], route[-2][1]-route[-1][1]
    pc.set_control_rotation(u.Rotator(pitch=-7, yaw=math.degrees(math.atan2(dy, dx)), roll=0))
    yield from picture(world, 'ResidentialGameplay')
    for x, y in reversed(route[:-1]):
        yield from walk(pawn, x, y)
    yield from walk(pawn, spawn.x, spawn.y)
    ordered = sorted(walking_intervals)
    report['editor_movement_ticks'] = {
        'samples': len(ordered), 'median_ms': round(statistics.median(ordered), 2),
        'p95_ms': round(ordered[math.ceil(len(ordered)*0.95)-1], 2),
        'scope': 'Wall-clock time between movement updates in PIE. Capture waits excluded. Includes editor overhead.',
    }
    report['passed'] = True


def tick(delta):
    try:
        next(plan)
        return
    except StopIteration:
        pass
    except Exception:
        report.update(passed=False, error=traceback.format_exc())
    u.unregister_slate_post_tick_callback(handle)
    (OUT/'validation.json').write_text(json.dumps(report, indent=2), encoding='utf8')
    u.log('P15_RESULT ' + str(OUT) + ' ' + str(report.get('error', 'passed')))
    level.editor_request_end_play()
    def after_pie(delta):
        if not level.is_in_play_in_editor():
            u.unregister_slate_post_tick_callback(close_handle)
            u.EditorPythonScripting.set_keep_python_script_alive(False)
    close_handle = u.register_slate_post_tick_callback(after_pie)


if level.is_in_play_in_editor() or u.EditorLoadingAndSavingUtils.get_dirty_map_packages():
    raise RuntimeError('Run against a saved street outside PIE')
if editor.get_editor_world().get_path_name().split('.')[0] != MAP:
    assert level.load_level(MAP)
u.EditorPythonScripting.set_keep_python_script_alive(True)
plan = survey()
handle = u.register_slate_post_tick_callback(tick)
level.editor_request_begin_play()
