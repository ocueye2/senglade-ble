from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .errors import ConfigError


def default_config_path() -> Path:
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    return base / "senglade-lights" / "config.json"


@dataclass
class MeshSettings:
    identity: str = "senglade"
    unicast_address: str | None = None  # hex string like "0x0005"
    uuid: str | None = None
    element_address: str | None = None
    models: list[str] = field(default_factory=list)  # hex model ids, lowercase, no 0x

    onoff_template: str = "onoff {addr} {onoff}"
    level_template: str = "level {addr} {level}"
    hsl_template: str = "hsl {addr} {lightness} {hue} {saturation}"
    vendor_template: str = "vendor {addr} {hex}"


@dataclass
class State:
    on: bool = False
    brightness: int = 255
    r: int = 255
    g: int = 255
    b: int = 255


@dataclass
class AppConfig:
    mesh: MeshSettings = field(default_factory=MeshSettings)
    state: State = field(default_factory=State)

    def require_provisioned(self) -> None:
        if not self.mesh.unicast_address or not self.mesh.uuid:
            raise ConfigError("not provisioned; run `senglade-lights provision` first")


def _as_int(v: Any, *, name: str, min_v: int, max_v: int) -> int:
    if not isinstance(v, int):
        raise ConfigError(f"{name} must be int")
    if v < min_v or v > max_v:
        raise ConfigError(f"{name} out of range ({min_v}-{max_v})")
    return v


def load_config(path: Path) -> AppConfig:
    if not path.exists():
        return AppConfig()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        raise ConfigError(f"failed to read config: {e}") from e

    mesh = data.get("mesh", {})
    state = data.get("state", {})

    cfg = AppConfig()
    cfg.mesh.identity = str(mesh.get("identity", cfg.mesh.identity))
    cfg.mesh.unicast_address = mesh.get("unicast_address") or None
    cfg.mesh.uuid = mesh.get("uuid") or None
    cfg.mesh.element_address = mesh.get("element_address") or None
    cfg.mesh.models = [str(m).lower().removeprefix("0x") for m in (mesh.get("models") or [])]

    for k in ("onoff_template", "level_template", "hsl_template", "vendor_template"):
        if k in mesh and isinstance(mesh[k], str) and mesh[k].strip():
            setattr(cfg.mesh, k, mesh[k])

    cfg.state.on = bool(state.get("on", cfg.state.on))
    cfg.state.brightness = _as_int(state.get("brightness", cfg.state.brightness), name="brightness", min_v=0, max_v=255)
    cfg.state.r = _as_int(state.get("r", cfg.state.r), name="r", min_v=0, max_v=255)
    cfg.state.g = _as_int(state.get("g", cfg.state.g), name="g", min_v=0, max_v=255)
    cfg.state.b = _as_int(state.get("b", cfg.state.b), name="b", min_v=0, max_v=255)
    return cfg


def save_config(path: Path, cfg: AppConfig) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data: dict[str, Any] = {
        "mesh": {
            "identity": cfg.mesh.identity,
            "unicast_address": cfg.mesh.unicast_address,
            "uuid": cfg.mesh.uuid,
            "element_address": cfg.mesh.element_address,
            "models": cfg.mesh.models,
            "onoff_template": cfg.mesh.onoff_template,
            "level_template": cfg.mesh.level_template,
            "hsl_template": cfg.mesh.hsl_template,
            "vendor_template": cfg.mesh.vendor_template,
        },
        "state": {
            "on": cfg.state.on,
            "brightness": cfg.state.brightness,
            "r": cfg.state.r,
            "g": cfg.state.g,
            "b": cfg.state.b,
        },
    }
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")

