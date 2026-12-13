"""Local authoring session for Thaleia; no network command listener.

Launch in Unreal Editor with -ExecCmds="py <this file>". The authoring command
file under Saved is local, temporary, and only executed in this opt-in session.
"""
from pathlib import Path
import json
import traceback
import unreal

ROOT = Path(unreal.Paths.project_dir())
COMMAND = ROOT / "Saved/ThaleiaAuthoring/command.py"
STATUS = COMMAND.with_name("status.json")
COMMAND.parent.mkdir(parents=True, exist_ok=True)
_last_command = COMMAND.stat().st_mtime_ns if COMMAND.exists() else 0
_next_check = 0.0
_command_running = False

def _tick(delta):
    global _last_command, _next_check, _command_running
    # Some Unreal build/save calls pump Slate; never re-enter Python while
    # the previous command is still inside an engine call.
    if _command_running:
        return
    _next_check -= delta
    if _next_check > 0:
        return
    _next_check = .5
    if not COMMAND.exists():
        return
    stamp = COMMAND.stat().st_mtime_ns
    if stamp == _last_command:
        return
    _last_command = stamp
    STATUS.write_text(json.dumps({"command": stamp, "state": "running"}))
    _command_running = True
    try:
        exec(compile(COMMAND.read_text(), str(COMMAND), "exec"), globals())
        STATUS.write_text(json.dumps({"command": stamp, "state": "complete"}))
        unreal.log("THALEIA AUTHORING COMMAND COMPLETE")
    except Exception:
        error = traceback.format_exc()
        STATUS.write_text(json.dumps({"command": stamp, "state": "failed", "error": error}))
        unreal.log_error(error)
    finally:
        _command_running = False

_tick_handle = unreal.register_slate_post_tick_callback(_tick)
character = unreal.load_asset("/Game/Lagina/Characters/ThaleiaMetaHuman/Thaleia")
assert character
unreal.get_editor_subsystem(unreal.AssetEditorSubsystem).open_editor_for_assets([character])
unreal.log("THALEIA AUTHORING SESSION READY")
