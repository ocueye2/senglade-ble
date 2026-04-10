from senglade_lights.config import AppConfig
from senglade_lights.mqtt_bridge import discovery_payload, state_payload, MqttSettings


def test_discovery_payload_shape():
    cfg = AppConfig()
    cfg.mesh.uuid = "00112233-4455-6677-8899-aabbccddeeff"
    s = MqttSettings(host="localhost")
    payload = discovery_payload(cfg, s)
    assert payload["schema"] == "json"
    assert payload["command_topic"]
    assert payload["state_topic"]
    assert payload["unique_id"] == cfg.mesh.uuid


def test_state_payload_shape():
    cfg = AppConfig()
    cfg.state.on = False
    cfg.state.brightness = 7
    cfg.state.r, cfg.state.g, cfg.state.b = 1, 2, 3
    payload = state_payload(cfg)
    assert payload["state"] == "OFF"
    assert payload["brightness"] == 7
    assert payload["color"] == {"r": 1, "g": 2, "b": 3}

