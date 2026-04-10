from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

from .config import default_config_path, load_config, save_config
from .controller import MeshLightController, detect_capability
from .errors import ConfigError, DependencyMissingError, MeshCtlError, SengladeLightsError
from .meshctl import MeshCtlSession, scan_unprovisioned
from .mqtt_bridge import MqttSettings, run_bridge
from .parsers import parse_model_ids, parse_unicast_address, parse_unprov_scan


def main() -> int:
    p = argparse.ArgumentParser(prog="senglade-lights")
    p.add_argument("--config", type=Path, default=default_config_path())
    p.add_argument("--verbose", action="store_true")

    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("probe")

    sp = sub.add_parser("scan-unprov")
    sp.add_argument("--seconds", type=int, default=10)

    sp = sub.add_parser("provision")
    sp.add_argument("--uuid", type=str, default=None)
    sp.add_argument("--seconds", type=int, default=10, help="scan seconds when --uuid not provided")

    sub.add_parser("on")
    sub.add_parser("off")

    sp = sub.add_parser("brightness")
    sp.add_argument("value", type=int)

    sp = sub.add_parser("rgb")
    sp.add_argument("r", type=int)
    sp.add_argument("g", type=int)
    sp.add_argument("b", type=int)

    sp = sub.add_parser("send-vendor")
    sp.add_argument("hex", type=str)

    sp = sub.add_parser("mqtt-bridge")
    sp.add_argument("--mqtt-host", required=True)
    sp.add_argument("--mqtt-port", type=int, default=1883)
    sp.add_argument("--mqtt-user", default=None)
    sp.add_argument("--mqtt-pass", default=None)
    sp.add_argument("--entity-name", default="Senglade Light")

    args = p.parse_args()
    cfg = load_config(args.config)

    try:
        if args.cmd == "probe":
            return _cmd_probe()
        if args.cmd == "scan-unprov":
            return _cmd_scan_unprov(cfg, seconds=args.seconds, verbose=args.verbose)
        if args.cmd == "provision":
            return _cmd_provision(cfg, args.config, uuid=args.uuid, seconds=args.seconds, verbose=args.verbose)
        if args.cmd in ("on", "off", "brightness", "rgb", "send-vendor"):
            cfg.require_provisioned()
            ctl = MeshLightController(cfg, verbose=args.verbose)
            if args.cmd == "on":
                ctl.set_onoff(True)
            elif args.cmd == "off":
                ctl.set_onoff(False)
            elif args.cmd == "brightness":
                ctl.set_brightness(args.value)
            elif args.cmd == "rgb":
                ctl.set_rgb(args.r, args.g, args.b)
            elif args.cmd == "send-vendor":
                ctl.send_vendor(args.hex)
            save_config(args.config, cfg)
            _print_json({"ok": True, "state": cfg.state.__dict__})
            return 0
        if args.cmd == "mqtt-bridge":
            cfg.require_provisioned()
            s = MqttSettings(
                host=args.mqtt_host,
                port=args.mqtt_port,
                username=args.mqtt_user,
                password=args.mqtt_pass,
                entity_name=args.entity_name,
            )
            run_bridge(cfg=cfg, cfg_path=args.config, mqtt_settings=s, verbose=args.verbose)
            return 0
        raise AssertionError("unreachable")
    except (DependencyMissingError, ConfigError, MeshCtlError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except SengladeLightsError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


def _cmd_probe() -> int:
    problems: list[str] = []
    for exe in ("bluetoothctl", "meshctl"):
        if not shutil.which(exe):
            problems.append(f"missing: {exe}")

    if shutil.which("systemctl"):
        try:
            out = subprocess.check_output(["systemctl", "is-active", "bluetooth"], stderr=subprocess.STDOUT, text=True).strip()
            if out != "active":
                problems.append(f"bluetooth service not active (systemctl is-active bluetooth = {out})")
        except Exception:
            pass

    if problems:
        print("probe fail")
        for pr in problems:
            print(f"- {pr}")
        print("fix: install bluez + tools (meshctl), start bluetoothd, run as sudo or add user to bluetooth group")
        return 1

    print("probe ok")
    return 0


def _cmd_scan_unprov(cfg, *, seconds: int, verbose: bool) -> int:  # noqa: ANN001
    sess = MeshCtlSession(identity=cfg.mesh.identity, verbose=verbose)
    sess.open()
    try:
        raw = scan_unprovisioned(sess, seconds=seconds)
    finally:
        sess.close()

    devices = parse_unprov_scan(raw)
    _print_json({"seconds": seconds, "devices": [d.__dict__ for d in devices]})
    return 0


def _cmd_provision(cfg, cfg_path: Path, *, uuid: str | None, seconds: int, verbose: bool) -> int:  # noqa: ANN001
    sess = MeshCtlSession(identity=cfg.mesh.identity, verbose=verbose)
    sess.open()
    try:
        picked = uuid
        if not picked:
            raw = scan_unprovisioned(sess, seconds=seconds)
            devices = parse_unprov_scan(raw)
            if not devices:
                raise MeshCtlError("no unprovisioned devices found")
            if len(devices) == 1:
                picked = devices[0].uuid
            else:
                print("multiple devices found; pick one uuid and re-run:")
                for d in devices:
                    print(f"- {d.uuid} rssi={d.rssi} name={d.name}")
                return 1

        prov = sess.run_first_ok([f"provision {picked}", f"prov {picked}"], timeout=120)
        unicast = parse_unicast_address(prov.output)
        if not unicast:
            # try list/info patterns
            maybe = sess.run_first_ok(["list", "nodes", "info"], timeout=10)
            unicast = parse_unicast_address(maybe.output)
        if not unicast:
            raise MeshCtlError("provision succeeded? but unicast address not found in output; run with --verbose and inspect logs")

        comp = sess.run_first_ok(
            [f"composition {unicast}", f"composition-get {unicast}", f"get-comp {unicast}", f"comp {unicast}"],
            timeout=30,
        )
        models = parse_model_ids(comp.output) if not comp.unknown_command else []

        cfg.mesh.uuid = picked
        cfg.mesh.unicast_address = unicast
        cfg.mesh.models = models
        save_config(cfg_path, cfg)

        cap = detect_capability(cfg)
        _print_json(
            {
                "ok": True,
                "uuid": picked,
                "unicast_address": unicast,
                "models": models,
                "capability": cap.__dict__,
            }
        )
        return 0
    finally:
        sess.close()


def _print_json(obj) -> None:  # noqa: ANN001
    print(json.dumps(obj, indent=2, sort_keys=True))


if __name__ == "__main__":
    raise SystemExit(main())

