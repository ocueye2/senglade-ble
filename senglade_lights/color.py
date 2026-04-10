from __future__ import annotations

import colorsys
from dataclasses import dataclass


def brightness_to_lightness16(brightness_0_255: int) -> int:
    b = max(0, min(255, int(brightness_0_255)))
    return int(round(b * 65535 / 255))


@dataclass(frozen=True)
class Hsl16:
    hue: int  # 0..65535
    saturation: int  # 0..65535
    lightness: int  # 0..65535


def rgb_to_hsl16(r: int, g: int, b: int, *, lightness16: int) -> Hsl16:
    rr = max(0, min(255, int(r))) / 255.0
    gg = max(0, min(255, int(g))) / 255.0
    bb = max(0, min(255, int(b))) / 255.0
    h, l, s = colorsys.rgb_to_hls(rr, gg, bb)
    hue = int(round(h * 65535)) & 0xFFFF
    sat = int(round(s * 65535)) & 0xFFFF
    light = max(0, min(65535, int(lightness16)))
    return Hsl16(hue=hue, saturation=sat, lightness=light)

