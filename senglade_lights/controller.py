from __future__ import annotations

from dataclasses import dataclass

from .color import brightness_to_lightness16, rgb_to_hsl16
from .config import AppConfig
from .errors import MeshCtlError
from .meshctl import MeshCtlSession


MODEL_GENERIC_ONOFF_SRV = "1000"
MODEL_GENERIC_LEVEL_SRV = "1002"
MODEL_LIGHT_LIGHTNESS_SRV = "1300"
MODEL_LIGHT_CTL_SRV = "1303"
MODEL_LIGHT_HSL_SRV = "1307"


@dataclass
class Capability:
    onoff: bool
    brightness: bool
    hsl: bool


def detect_capability(cfg: AppConfig) -> Capability:
    models = set(m.lower().removeprefix("0x") for m in cfg.mesh.models)
    onoff = MODEL_GENERIC_ONOFF_SRV in models
    brightness = any(m in models for m in [MODEL_LIGHT_LIGHTNESS_SRV, MODEL_GENERIC_LEVEL_SRV, MODEL_LIGHT_HSL_SRV, MODEL_LIGHT_CTL_SRV])
    hsl = MODEL_LIGHT_HSL_SRV in models
    return Capability(onoff=onoff, brightness=brightness, hsl=hsl)


class MeshLightController:
    def __init__(self, cfg: AppConfig, *, verbose: bool = False):
        self.cfg = cfg
        self.verbose = verbose

    def _addr(self) -> str:
        self.cfg.require_provisioned()
        assert self.cfg.mesh.unicast_address
        return self.cfg.mesh.unicast_address

    def set_onoff(self, on: bool) -> None:
        addr = self._addr()
        onoff = "on" if on else "off"
        cmd = self.cfg.mesh.onoff_template.format(addr=addr, onoff=onoff)
        with _session(self.cfg.mesh.identity, verbose=self.verbose) as sess:
            res = sess.run(cmd)
            if res.unknown_command:
                raise MeshCtlError(f"meshctl does not support on/off command template: {cmd.strip()}")
        self.cfg.state.on = on

    def set_brightness(self, brightness: int) -> None:
        addr = self._addr()
        b = max(0, min(255, int(brightness)))
        lightness = brightness_to_lightness16(b)
        cap = detect_capability(self.cfg)
        cmds: list[str] = []
        if cap.hsl:
            hsl = rgb_to_hsl16(self.cfg.state.r, self.cfg.state.g, self.cfg.state.b, lightness16=lightness)
            cmds.append(
                self.cfg.mesh.hsl_template.format(addr=addr, lightness=hsl.lightness, hue=hsl.hue, saturation=hsl.saturation)
            )
        cmds.append(self.cfg.mesh.level_template.format(addr=addr, level=lightness))
        with _session(self.cfg.mesh.identity, verbose=self.verbose) as sess:
            res = sess.run_first_ok(cmds)
            if res.unknown_command:
                raise MeshCtlError("meshctl does not support brightness command (try adjusting templates in config)")
        self.cfg.state.brightness = b
        if b > 0:
            self.cfg.state.on = True

    def set_rgb(self, r: int, g: int, b: int) -> None:
        addr = self._addr()
        rr = max(0, min(255, int(r)))
        gg = max(0, min(255, int(g)))
        bb = max(0, min(255, int(b)))
        cap = detect_capability(self.cfg)
        if not cap.hsl:
            raise MeshCtlError("device/config lacks Light HSL model; use `send-vendor` or provision to a device exposing HSL")
        lightness = brightness_to_lightness16(self.cfg.state.brightness)
        hsl = rgb_to_hsl16(rr, gg, bb, lightness16=lightness)
        cmd = self.cfg.mesh.hsl_template.format(addr=addr, lightness=hsl.lightness, hue=hsl.hue, saturation=hsl.saturation)
        with _session(self.cfg.mesh.identity, verbose=self.verbose) as sess:
            res = sess.run(cmd)
            if res.unknown_command:
                raise MeshCtlError(f"meshctl does not support HSL command template: {cmd.strip()}")
        self.cfg.state.r, self.cfg.state.g, self.cfg.state.b = rr, gg, bb
        self.cfg.state.on = True

    def send_vendor(self, hex_payload: str) -> None:
        addr = self._addr()
        h = hex_payload.strip().lower()
        h = h.removeprefix("0x")
        if not h or any(c not in "0123456789abcdef" for c in h) or len(h) % 2 != 0:
            raise ValueError("vendor payload must be even-length hex (no spaces), e.g. 01ff0a")
        cmd = self.cfg.mesh.vendor_template.format(addr=addr, hex=h)
        with _session(self.cfg.mesh.identity, verbose=self.verbose) as sess:
            res = sess.run(cmd)
            if res.unknown_command:
                raise MeshCtlError(f"meshctl does not support vendor command template: {cmd.strip()}")


class _session:
    def __init__(self, identity: str, *, verbose: bool):
        self.identity = identity
        self.verbose = verbose
        self.sess: MeshCtlSession | None = None

    def __enter__(self) -> MeshCtlSession:
        self.sess = MeshCtlSession(identity=self.identity, verbose=self.verbose)
        self.sess.open()
        return self.sess

    def __exit__(self, exc_type, exc, tb) -> None:  # noqa: ANN001
        if self.sess:
            self.sess.close()

