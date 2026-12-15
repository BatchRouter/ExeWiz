@tool
extends EditorPlugin

const TARGETS = ["windows-x64", "windows-arm64", "linux-x64", "linux-arm64", "macos-x64", "macos-arm64"]
const HELPER = "res://addons/exewiz/stage_export.py"

var picker: EditorFileDialog
var report: AcceptDialog

func _enter_tree() -> void:
    picker = EditorFileDialog.new()
    picker.title = "Choose ExeWiz staging folder"
    picker.access = EditorFileDialog.ACCESS_FILESYSTEM
    picker.file_mode = EditorFileDialog.FILE_MODE_OPEN_DIR
    EditorInterface.get_base_control().add_child(picker)

    report = AcceptDialog.new()
    report.title = "ExeWiz export"
    EditorInterface.get_base_control().add_child(report)

    for target in TARGETS:
        add_tool_menu_item("ExeWiz: Stage " + target, _choose_stage.bind(target))

func _exit_tree() -> void:
    for target in TARGETS:
        remove_tool_menu_item("ExeWiz: Stage " + target)
    picker.queue_free()
    report.queue_free()

func _choose_stage(target: String) -> void:
    if not FileAccess.file_exists(HELPER):
        _notice("Copy integrations/stage_export.py to addons/exewiz/stage_export.py.")
        return
    EditorInterface.save_all_scenes()
    if picker.dir_selected.is_connected(_run_export):
        picker.dir_selected.disconnect(_run_export)
    # Store selection on the reusable dialog so canceling does not duplicate handlers.
    picker.set_meta("target", target)
    picker.dir_selected.connect(_run_export, CONNECT_ONE_SHOT)
    picker.popup_centered_ratio(0.7)

func _run_export(stage: String) -> void:
    var command := OS.get_environment("EXEWIZ_PYTHON")
    if command.is_empty():
        command = "python" if OS.has_feature("windows") else "python3"
    var target: String = picker.get_meta("target")
    var output: Array = []
    var arguments := PackedStringArray([
        ProjectSettings.globalize_path(HELPER), "godot",
        "--project", ProjectSettings.globalize_path("res://"),
        "--godot", OS.get_executable_path(),
        "--target", target, "--stage", stage
    ])
    var code := OS.execute(command, arguments, output, true)
    var details := String(output[0]) if not output.is_empty() else ""
    if not details.is_empty():
        print(details)
    if code == 0:
        _notice("Staged " + target + ". Check the output panel for its path.")
    else:
        _notice("Export failed. Check the output panel, Python 3.12, export templates and the " + target + " preset.")

func _notice(message: String) -> void:
    report.dialog_text = message
    report.popup_centered()
