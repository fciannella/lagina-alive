"""Remove retargeted planar hip travel; CharacterMovement owns navigation.

The MetaHuman retargeter baked source travel into pelvis keys under a fixed
root. Root locking alone cannot remove this and each loop snaps backwards.
Keep vertical bounce, rotations and cyclic hip sway; remove only net XY travel.
Safe to rerun: a corrected cycle has no net planar displacement.
"""
from pathlib import Path
import json
import math
import unreal

folder='/Game/Lagina/Characters/ThaleiaMetaHuman/Animation'
report=[]
for path in unreal.EditorAssetLibrary.list_assets(folder,recursive=False):
    sequence=unreal.load_asset(path)
    if not isinstance(sequence,unreal.AnimSequence):continue
    model=sequence.get_editor_property('data_model_interface')
    count=model.get_number_of_keys()
    length=unreal.AnimationLibrary.get_sequence_length(sequence)
    poses=[unreal.AnimationLibrary.get_bone_pose_for_time(sequence,'pelvis',length*i/(count-1),False) for i in range(count)]
    first,last=poses[0].translation,poses[-1].translation
    dx,dy=last.x-first.x,last.y-first.y
    drift=math.hypot(dx,dy)
    if drift>1:
        positions=[unreal.Vector(p.translation.x-dx*i/(count-1),p.translation.y-dy*i/(count-1),p.translation.z) for i,p in enumerate(poses)]
        controller=sequence.get_editor_property('controller')
        if not controller:
            controller=unreal.new_object(unreal.AnimDataController)
            controller.set_model(model)
        assert controller.set_bone_track_keys('pelvis',positions,[p.rotation for p in poses],[p.scale3d for p in poses],False),sequence.get_name()
    sequence.set_editor_property('enable_root_motion',False)
    sequence.set_editor_property('force_root_lock',True)
    unreal.EditorAssetLibrary.save_loaded_asset(sequence,only_if_is_dirty=False)
    start=unreal.AnimationLibrary.get_bone_pose_for_time(sequence,'pelvis',0,False).translation
    end=unreal.AnimationLibrary.get_bone_pose_for_time(sequence,'pelvis',length,False).translation
    residual=math.hypot(end.x-start.x,end.y-start.y)
    assert residual<1, f'{sequence.get_name()}: {residual} cm uncorrected travel'
    report.append({'asset':sequence.get_path_name(),'keys':count,'removed_planar_travel_cm':drift if drift>1 else 0,'remaining_cycle_travel_cm':residual})
assert len(report)>=17,'Expected the complete locomotion clip set.'
(Path(unreal.Paths.project_dir()).resolve()/'ArtSource/ThaleiaMetaHuman/in-place-locomotion.json').write_text(json.dumps(report,indent=2)+'\n')
unreal.log('THALEIA IN-PLACE LOCOMOTION COMPLETE: '+json.dumps(report))
