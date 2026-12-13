"""Explicit stages for Thaleia's MetaHuman authoring session.

Open the Thaleia character in the full Unreal Editor first. Execute this file
with THALEIA_PHASE set to status, rig, textures, or assemble in the script's
globals. Cloud stages are asynchronous and may open Epic's sign-in page.
Requests completing is not implied by this script returning successfully.
The existing playable guide is not replaced by this authoring script.
"""
from pathlib import Path
import json
import unreal

phase = globals().get('THALEIA_PHASE', 'status')
character = unreal.load_asset('/Game/Lagina/Characters/ThaleiaMetaHuman/Thaleia')
assert character, 'The Thaleia authoring asset is missing.'
ss = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)
assert ss.is_object_added_for_editing(character), 'Open Thaleia in MetaHuman Creator first.'

if phase == 'rig':
    request = unreal.MetaHumanCharacterAutoRiggingRequestParams()
    request.blocking = False
    request.report_progress = True
    request.rig_type = unreal.MetaHumanRigType.JOINTS_AND_BLEND_SHAPES
    ss.request_auto_rigging(character, request)
elif phase == 'textures':
    request = unreal.MetaHumanCharacterTextureRequestParams()
    request.blocking = False
    request.report_progress = True
    ss.request_texture_sources(character, request)
elif phase == 'assemble':
    # The fitted chiton supplies coverage. Do not bake the preset's modern
    # camisole straps into the exposed shoulders and neckline.
    skin_settings = character.get_editor_property('skin_settings')
    skin = skin_settings.get_editor_property('skin')
    if skin.get_editor_property('show_top_underwear'):
        skin.set_editor_property('show_top_underwear', False)
        skin_settings.set_editor_property('skin', skin)
        ss.commit_skin_settings(character, skin_settings)
    assert ss.can_build_meta_human(character, True), 'Complete rigging and texture download first.'
    params = unreal.MetaHumanCharacterEditorBuildParameters()
    params.pipeline_type = unreal.MetaHumanDefaultPipelineType.OPTIMIZED
    params.pipeline_quality = unreal.MetaHumanQualityLevel.HIGH
    params.absolute_build_path = '/Game/MetaHumans'
    params.common_folder_path = '/Game/MetaHumans/Common'
    params.enable_wardrobe_item_validation = False
    ss.build_meta_human(character=character, params=params)
    unreal.EditorAssetLibrary.save_directory('/Game/MetaHumans', only_if_is_dirty=True, recursive=True)
    assert unreal.EditorAssetLibrary.does_asset_exist('/Game/MetaHumans/Thaleia/BP_Thaleia'), 'Assembly did not produce the character blueprint.'
elif phase != 'status':
    raise ValueError('Unknown authoring phase: ' + phase)

unreal.EditorAssetLibrary.save_loaded_asset(character)
status = {
    'requested_phase': phase,
    'asset': character.get_path_name(),
    'has_high_resolution_textures': character.has_high_resolution_textures,
    'can_assemble': ss.can_build_meta_human(character, False),
}
target = Path(unreal.Paths.project_dir()).resolve() / 'ArtSource/ThaleiaMetaHuman/authoring-status.json'
target.write_text(json.dumps(status, indent=2) + '\n')
unreal.log('THALEIA AUTHORING STATUS: ' + json.dumps(status))
