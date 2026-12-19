import sys
import time
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Model:
    repo: str
    label: str
    size: str
    revision: str
    weight_bytes: int

    def cached(self):
        from huggingface_hub import try_to_load_from_cache

        for file in FILES:
            path = try_to_load_from_cache(self.repo, file, revision=self.revision)
            if not isinstance(path, str):
                return False
            if file == WEIGHTS and Path(path).stat().st_size != self.weight_bytes:
                return False
        return True


WEIGHTS = "model.safetensors"
FILES = (
    "config.json", "generation_config.json", "processor_config.json",
    "special_tokens_map.json", "tokenizer.json", "tokenizer_config.json",
    "chat_template.jinja", "alignment_tokenizer/tokenizer.json",
    "alignment_tokenizer/tokenizer_config.json", WEIGHTS,
)
DEFAULT_MODEL = "full" if sys.platform == "darwin" else "nano"


def memory_pressure():
    """Read the macOS pressure signal without spawning a process on the UI thread."""
    import ctypes as c

    level = c.c_int()
    size = c.c_size_t(c.sizeof(level))
    if c.CDLL(None).sysctlbyname(b"kern.memorystatus_vm_pressure_level",
                                c.byref(level), c.byref(size), None, 0) != 0:
        return None
    return {1: "normal", 2: "warning", 4: "critical"}.get(level.value)


class SmartModel:
    """Fall back promptly, but require sustained recovery before reloading 2B."""
    recovery_seconds = 180

    def __init__(self):
        self.normal_since = None

    def choose(self, current=None):
        pressure = memory_pressure()
        if pressure != "normal":
            self.normal_since = None
            if pressure in ("warning", "critical"):
                return "nano"
            return current or "full"
        now = time.monotonic()
        if self.normal_since is None:
            self.normal_since = now
        if current == "nano" and now - self.normal_since < self.recovery_seconds:
            return "nano"
        return "full"


if sys.platform == "darwin":
    FILES += ("model.safetensors.index.json",)
    MODELS = {
        "nano": Model("mlx-community/cohere-transcribe-2.0-nano-8bit", "Transcribe 2 Nano · Fast",
                      "565 MB", "a672c2ff33b580749bd81473b4526a1a0b021e9f", 564756357),
        "full": Model("mlx-community/cohere-transcribe-2.0-8bit", "Transcribe 2B · Recommended",
                      "2.57 GB", "062c60e1cbad7fdb2591235b569fb8ba6b709f8b", 2567665059),
    }
else:
    MODELS = {
        "nano": Model("CohereLabs/cohere-transcribe-2.0-nano", "Transcribe 2 Nano · Fast", "912 MB",
                      "bb5db01cc62986c11ea68c7e141ca95a262cc35b", 912147414),
        "full": Model("CohereLabs/cohere-transcribe-2.0", "Transcribe 2 · Accurate", "4.3 GB",
                      "e317dfd3fbb332e2478a9d8f6672a5a73731ce6b", 4294823566),
    }

LANGUAGES = {
    "auto": "Auto-detect", "ar": "Arabic", "zh": "Chinese (Mandarin)",
    "nl": "Dutch", "en": "English", "fr": "French", "de": "German",
    "el": "Greek", "it": "Italian", "ja": "Japanese", "ko": "Korean",
    "pl": "Polish", "pt": "Portuguese", "es": "Spanish", "vi": "Vietnamese",
}
