"""Read real evaluated skeletal poses; never seeks or advances animation."""
import math
import unreal as u

BONES = ('J_Bip_C_Hips', 'J_Bip_C_Spine', 'J_Bip_C_Chest',
         'J_Bip_L_UpperArm', 'J_Bip_R_UpperArm', 'J_Bip_L_Hand',
         'J_Bip_R_Hand', 'J_Bip_L_LowerLeg', 'J_Bip_R_LowerLeg',
         'J_Bip_L_Foot', 'J_Bip_R_Foot')


def sample(mesh, world):
    bones = {}
    for name in BONES:
        if mesh.get_bone_index(name) < 0:
            continue
        t = mesh.get_bone_transform(name, u.RelativeTransformSpace.RTS_COMPONENT)
        p, q = t.translation, t.rotation
        bones[name] = [float(p.x), float(p.y), float(p.z),
                       float(q.x), float(q.y), float(q.z), float(q.w)]
    instance = mesh.get_anim_instance()
    result = {'game_seconds': float(u.GameplayStatics.get_time_seconds(world)),
              'bones_component_space': bones,
              'anim_instance': instance.get_class().get_path_name() if instance else None}
    if isinstance(instance, u.AnimSingleNodeInstance):
        asset = instance.get_animation_asset()
        result.update(sequence=asset.get_path_name() if asset else None,
                      sequence_seconds=float(mesh.get_position()))
    return result


def summarize(samples):
    changed, max_cm, max_q = set(), 0., 0.
    if samples:
        first = samples[0]['bones_component_space']
        for s in samples[1:]:
            for name, a in first.items():
                b = s['bones_component_space'].get(name)
                if b is None:
                    continue
                cm = math.dist(a[:3], b[:3])
                # q and -q encode the same rotation.
                dq = min(math.dist(a[3:], b[3:]), math.dist(a[3:], [-v for v in b[3:]]))
                max_cm, max_q = max(max_cm, cm), max(max_q, dq)
                if cm > .02 or dq > .0001:
                    changed.add(name)
    positions = [s['sequence_seconds'] for s in samples if 'sequence_seconds' in s]
    return {'sample_count': len(samples), 'changed_bones': sorted(changed),
            'maximum_joint_translation_delta_cm': max_cm,
            'maximum_joint_quaternion_delta': max_q,
            'evaluated_joint_motion': len(changed) >= 2,
            'sequence_time_progress': len(positions) > 1 and max(positions)-min(positions) > .01,
            'game_time_interval_seconds': samples[-1]['game_seconds']-samples[0]['game_seconds'] if len(samples)>1 else 0.,
            'scope': 'Evaluated component-space joints remove actor motion. This is skeletal pose evidence; rendered skin, contacts and clipping require visual review.'}
