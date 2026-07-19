import json
import os

import gradio as gr

import modules.scripts as scripts
from modules import script_callbacks

LOG_PREFIX = "[model-settings]"

EXTENSION_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SETTINGS_PATH = os.path.join(EXTENSION_ROOT, "model_settings.json")

FIELD_ORDER = ["steps", "cfg_scale", "width", "height", "sampler_name", "scheduler"]

# elem_id -> ("checkpoint", None) or (tabname, field)
ELEM_ID_TARGETS = {"setting_sd_model_checkpoint": ("checkpoint", None)}
for _tabname in ("txt2img", "img2img"):
    ELEM_ID_TARGETS[f"{_tabname}_steps"] = (_tabname, "steps")
    ELEM_ID_TARGETS[f"{_tabname}_cfg_scale"] = (_tabname, "cfg_scale")
    ELEM_ID_TARGETS[f"{_tabname}_width"] = (_tabname, "width")
    ELEM_ID_TARGETS[f"{_tabname}_height"] = (_tabname, "height")
    ELEM_ID_TARGETS[f"{_tabname}_sampling"] = (_tabname, "sampler_name")
    ELEM_ID_TARGETS[f"{_tabname}_scheduler"] = (_tabname, "scheduler")

components = {
    "checkpoint": None,
    "txt2img": {field: None for field in FIELD_ORDER},
    "img2img": {field: None for field in FIELD_ORDER},
}

buttons = {
    "txt2img": {"save": None, "delete": None, "status": None},
    "img2img": {"save": None, "delete": None, "status": None},
}


def load_settings():
    if not os.path.isfile(SETTINGS_PATH):
        return {"version": 1, "models": {}}
    try:
        with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict) or not isinstance(data.get("models"), dict):
            raise ValueError("malformed model_settings.json")
        return data
    except Exception as e:
        print(f"{LOG_PREFIX} failed to load {SETTINGS_PATH} ({e}); starting with empty settings")
        return {"version": 1, "models": {}}


def save_settings():
    with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
        json.dump(_settings, f, ensure_ascii=False, indent=2)


def get_for_model(model_key):
    if not model_key:
        return None
    return _settings["models"].get(model_key)


def set_for_model(model_key, values):
    _settings["models"][model_key] = values
    save_settings()


def delete_for_model(model_key):
    if model_key in _settings["models"]:
        del _settings["models"][model_key]
        save_settings()


_settings = load_settings()


def on_after_component(component, **kwargs):
    elem_id = kwargs.get("elem_id")
    if elem_id and elem_id in ELEM_ID_TARGETS:
        target, field = ELEM_ID_TARGETS[elem_id]
        if target == "checkpoint":
            components["checkpoint"] = component
        else:
            components[target][field] = component
    maybe_wire()


def build_updates(model_value, tabname):
    entry = get_for_model(model_value)
    comps = components[tabname]
    if not entry:
        return [gr.update() for _ in FIELD_ORDER]

    updates = []
    for field in FIELD_ORDER:
        value = entry.get(field)
        comp = comps.get(field)
        if value is None or comp is None:
            updates.append(gr.update())
            continue
        if field in ("sampler_name", "scheduler"):
            choices = getattr(comp, "choices", None) or []
            choice_values = [c[0] if isinstance(c, (list, tuple)) else c for c in choices]
            if value not in choice_values:
                updates.append(gr.update())
                continue
        updates.append(gr.update(value=value))
    return updates


def apply_settings_txt2img(model_value):
    return build_updates(model_value, "txt2img")


def apply_settings_img2img(model_value):
    return build_updates(model_value, "img2img")


def make_save_fn(tabname):
    def save_fn(model_value, steps, cfg_scale, width, height, sampler_name, scheduler):
        if not model_value:
            return "체크포인트가 선택되지 않았습니다."
        set_for_model(model_value, {
            "steps": steps,
            "cfg_scale": cfg_scale,
            "width": width,
            "height": height,
            "sampler_name": sampler_name,
            "scheduler": scheduler,
        })
        return f"'{model_value}' 모델에 현재 설정을 저장했습니다."
    return save_fn


def make_delete_fn(tabname):
    def delete_fn(model_value):
        if not model_value:
            return "체크포인트가 선택되지 않았습니다."
        delete_for_model(model_value)
        return f"'{model_value}' 모델의 저장된 설정을 삭제했습니다."
    return delete_fn


_wired = False


def all_required_present():
    if components.get("checkpoint") is None:
        return False
    for tabname in ("txt2img", "img2img"):
        comps = components[tabname]
        if any(comps.get(field) is None for field in FIELD_ORDER):
            return False
        btns = buttons[tabname]
        if btns.get("save") is None or btns.get("delete") is None or btns.get("status") is None:
            return False
    return True


def wire_events():
    """Bind .change()/.click() handlers. Must run before demo.launch() finalizes the UI config,
    so this is triggered from on_after_component (as soon as all target components exist)
    rather than on_app_started, which fires after launch() and is too late for new bindings
    to take effect in this gradio version."""
    global _wired
    if _wired:
        return

    checkpoint_comp = components["checkpoint"]
    for tabname in ("txt2img", "img2img"):
        comps = components[tabname]
        outputs = [comps[field] for field in FIELD_ORDER]
        handler = apply_settings_txt2img if tabname == "txt2img" else apply_settings_img2img
        checkpoint_comp.change(fn=handler, inputs=[checkpoint_comp], outputs=outputs)

        btns = buttons[tabname]
        save_inputs = [checkpoint_comp] + outputs
        btns["save"].click(fn=make_save_fn(tabname), inputs=save_inputs, outputs=[btns["status"]])
        btns["delete"].click(fn=make_delete_fn(tabname), inputs=[checkpoint_comp], outputs=[btns["status"]])

    _wired = True
    print(f"{LOG_PREFIX} loaded (auto-apply + save/delete wired for txt2img, img2img)")


def maybe_wire():
    if not _wired and all_required_present():
        wire_events()


def report_if_not_wired(demo, app):
    if _wired:
        return
    missing = []
    if components.get("checkpoint") is None:
        missing.append("setting_sd_model_checkpoint")
    for tabname in ("txt2img", "img2img"):
        comps = components[tabname]
        missing += [f"{tabname}_{field}" for field in FIELD_ORDER if comps.get(field) is None]
        btns = buttons[tabname]
        if btns.get("save") is None or btns.get("delete") is None:
            missing.append(f"{tabname}_model_settings_save/delete button")
    print(f"{LOG_PREFIX} WARNING: not wired at app_started; missing/unresolved: {missing}")


def reset_component_refs():
    """A1111 can rebuild the UI in-process (soft restart via 'Reload UI' / applying settings)
    without reimporting this module, which would create fresh component objects while _wired
    stayed True from the previous build and blocked re-wiring. Clear everything before each
    UI build so the new components get captured and wired again."""
    global _wired
    _wired = False
    components["checkpoint"] = None
    for tabname in ("txt2img", "img2img"):
        for field in FIELD_ORDER:
            components[tabname][field] = None
        buttons[tabname] = {"save": None, "delete": None, "status": None}


script_callbacks.on_before_ui(reset_component_refs)
script_callbacks.on_after_component(on_after_component)
script_callbacks.on_app_started(report_if_not_wired)


class ModelSettingsScript(scripts.Script):
    def title(self):
        return "Model Settings"

    def show(self, is_img2img):
        return scripts.AlwaysVisible

    def ui(self, is_img2img):
        tabname = "img2img" if is_img2img else "txt2img"
        with gr.Accordion("Model Settings (per-checkpoint)", open=False,
                           elem_id=f"{tabname}_model_settings_accordion"):
            with gr.Row():
                save_btn = gr.Button("현재 값을 이 모델에 저장", elem_id=f"{tabname}_model_settings_save")
                delete_btn = gr.Button("이 모델 설정 삭제", elem_id=f"{tabname}_model_settings_delete")
            status = gr.Markdown("", elem_id=f"{tabname}_model_settings_status")

        buttons[tabname]["save"] = save_btn
        buttons[tabname]["delete"] = delete_btn
        buttons[tabname]["status"] = status
        maybe_wire()
        return []
