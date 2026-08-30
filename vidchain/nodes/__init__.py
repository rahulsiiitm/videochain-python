"""Lazy public exports for optional VidChain sensor nodes."""

from importlib import import_module


_EXPORTS = {
    "BaseNode": (".base", "BaseNode"),
    "YoloNode": (".vision", "YoloNode"),
    "WhisperNode": (".audio", "WhisperNode"),
    "OcrNode": (".ocr", "OcrNode"),
    "ActionNode": (".action", "ActionNode"),
    "LlavaNode": (".vlm", "LlavaNode"),
    "AdaptiveKeyframeNode": (".keyframe", "AdaptiveKeyframeNode"),
    "TrackerNode": (".tracker", "TrackerNode"),
    "EmotionNode": (".emotion", "EmotionNode"),
}

__all__ = list(_EXPORTS)


def __getattr__(name):
    try:
        module_name, attribute_name = _EXPORTS[name]
    except KeyError as exc:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}") from exc

    value = getattr(import_module(module_name, __name__), attribute_name)
    globals()[name] = value
    return value


def __dir__():
    return sorted(set(globals()) | set(__all__))
