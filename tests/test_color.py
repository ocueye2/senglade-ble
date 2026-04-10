from senglade_lights.color import brightness_to_lightness16, rgb_to_hsl16


def test_brightness_bounds():
    assert brightness_to_lightness16(-1) == 0
    assert brightness_to_lightness16(0) == 0
    assert brightness_to_lightness16(255) == 65535
    assert brightness_to_lightness16(999) == 65535


def test_rgb_to_hsl16_bounds():
    hsl = rgb_to_hsl16(255, 0, 0, lightness16=123)
    assert 0 <= hsl.hue <= 65535
    assert 0 <= hsl.saturation <= 65535
    assert hsl.lightness == 123

