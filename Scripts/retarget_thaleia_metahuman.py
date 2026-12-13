"""Retarget the existing guide locomotion to the assembled MetaHuman body."""
from pathlib import Path
import json
import unreal

out = '/Game/Lagina/Characters/ThaleiaMetaHuman/Animation'
source = unreal.load_asset('/Game/Characters/Mannequins/Meshes/SKM_Quinn_Simple')
target = unreal.load_asset('/Game/MetaHumans/Thaleia/Body/SKM_Thaleia_BodyMesh')
assert source and target, 'Assemble the final Thaleia character before retargeting.'
retargeter = unreal.load_asset(out + '/RTG_Thaleia')
if not retargeter:
    template = unreal.load_asset('/MetaHumanCharacter/Animation/Retargeting/RTG_MH_IKRig')
    retargeter = unreal.AssetToolsHelpers.get_asset_tools().duplicate_asset('RTG_Thaleia', out, template)
controller = unreal.IKRetargeterController.get_controller(retargeter)
controller.set_preview_mesh(unreal.RetargetSourceOrTarget.SOURCE, source)
controller.set_preview_mesh(unreal.RetargetSourceOrTarget.TARGET, target)
inputs = unreal.IKRetargetBatchOperationInputs()
inputs.assets_to_retarget = [unreal.EditorAssetLibrary.find_asset_data('/Game/Characters/Mannequins/Anims/Unarmed/BS_Idle_Walk_Run')]
inputs.source_mesh = source
inputs.target_mesh = target
inputs.ik_retarget_asset = retargeter
inputs.target_path = out
inputs.prefix = 'Thaleia_'
inputs.use_source_path = False
inputs.include_referenced_assets = True
inputs.overwrite_existing_files = True
result = unreal.IKRetargetBatchOperation.run_batch_retarget(inputs)
assert len(result) > 0, 'Locomotion retargeting produced no assets.'
unreal.EditorAssetLibrary.save_directory(out, only_if_is_dirty=True, recursive=True)
report = [str(asset) for asset in result]
(Path(unreal.Paths.project_dir()).resolve() / 'ArtSource/ThaleiaMetaHuman/retarget-result.json').write_text(json.dumps(report, indent=2))
unreal.log('THALEIA LOCOMOTION RETARGET COMPLETE')
fix=Path(unreal.Paths.project_dir()).resolve()/'Scripts/make_thaleia_locomotion_in_place.py'
exec(compile(fix.read_text(),str(fix),'exec'),{'__name__':'__main__'})
