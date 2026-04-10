from __future__ import annotations

import json
import time
from dataclasses import dataclass

from .config import AppConfig, save_config
from .controller import MeshLightController
from .errors import DependencyMissingError


def _require_mqtt():
    try:
        import paho.mqtt.client as mqtt  # type: ignore
    except Exception as e:  # noqa: BLE001
        raise DependencyMissingError("python dependency missing: paho-mqtt") from e
    return mqtt


@dataclass(frozen=True)
class MqttSettings:
    host: str
    port: int = 1883
    username: str | None = None
    password: str | None = None
    client_id: str = "senglade-lights"

    discovery_topic: str = "homeassistant/light/senglade/config"
    command_topic: str = "senglade/light/set"
    state_topic: str = "senglade/light/state"

    entity_name: str = "Senglade Light"


def discovery_payload(cfg: AppConfig, s: MqttSettings) -> dict:
    unique_id = (cfg.mesh.uuid or "senglade").lower()
    return {
        "name": s.entity_name,
        "unique_id": unique_id,
        "schema": "json",
        "command_topic": s.command_topic,
        "state_topic": s.state_topic,
        "brightness": True,
        "rgb": True,
        "optimistic": True,
    }


def state_payload(cfg: AppConfig) -> dict:
    return {
        "state": "ON" if cfg.state.on else "OFF",
        "brightness": int(cfg.state.brightness),
        "color": {"r": int(cfg.state.r), "g": int(cfg.state.g), "b": int(cfg.state.b)},
    }


def run_bridge(*, cfg: AppConfig, cfg_path, mqtt_settings: MqttSettings, verbose: bool = False) -> None:  # noqa: ANN001
    mqtt = _require_mqtt()
    ctl = MeshLightController(cfg, verbose=verbose)

    client = mqtt.Client(client_id=mqtt_settings.client_id, clean_session=True)
    if mqtt_settings.username:
        client.username_pw_set(mqtt_settings.username, mqtt_settings.password or "")

    def log(msg: str) -> None:
        if verbose:
            print(msg)

    def publish_state() -> None:
        payload = state_payload(cfg)
        client.publish(mqtt_settings.state_topic, json.dumps(payload), qos=0, retain=True)

    def on_connect(_client, _userdata, _flags, rc):  # noqa: ANN001
        if rc != 0:
            raise RuntimeError(f"mqtt connect failed rc={rc}")
        log("mqtt connected")
        client.subscribe(mqtt_settings.command_topic, qos=0)
        client.publish(mqtt_settings.discovery_topic, json.dumps(discovery_payload(cfg, mqtt_settings)), qos=0, retain=True)
        publish_state()

    def on_message(_client, _userdata, msg):  # noqa: ANN001
        try:
            payload = json.loads(msg.payload.decode("utf-8"))
        except Exception:  # noqa: BLE001
            log("mqtt bad json; ignore")
            return

        # order: state -> brightness -> color; color implies ON
        if isinstance(payload, dict):
            if "state" in payload:
                st = str(payload["state"]).upper()
                if st in ("ON", "OFF"):
                    ctl.set_onoff(st == "ON")
            if "brightness" in payload:
                try:
                    ctl.set_brightness(int(payload["brightness"]))
                except Exception as e:  # noqa: BLE001
                    log(f"brightness failed: {e}")
            if "color" in payload and isinstance(payload["color"], dict):
                c = payload["color"]
                try:
                    ctl.set_rgb(int(c.get("r", cfg.state.r)), int(c.get("g", cfg.state.g)), int(c.get("b", cfg.state.b)))
                except Exception as e:  # noqa: BLE001
                    log(f"rgb failed: {e}")

        save_config(cfg_path, cfg)
        publish_state()

    client.on_connect = on_connect
    client.on_message = on_message

    client.connect(mqtt_settings.host, mqtt_settings.port, keepalive=60)
    client.loop_start()
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        client.loop_stop()
        client.disconnect()

