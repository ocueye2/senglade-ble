# senglade-lights
## a vibe coded senglade light ha addon that may work
Python CLI + MQTT bridge to control one Telink Bluetooth Mesh light via **BlueZ `meshctl`**.

## Prereqs (Linux host)

- BlueZ installed and running (`bluetoothd`)
- `meshctl` available on PATH (often from BlueZ tools)
- Permissions to use Bluetooth (typically run with `sudo` or be in `bluetooth` group)

Install:

```bash
python3 -m pip install -e .[dev]
```

## Quick start

1) Factory reset light so it advertises as **unprovisioned**.

2) Probe:

```bash
senglade-lights probe
```

3) Scan (10s):

```bash
senglade-lights scan-unprov --seconds 10
```

4) Provision:

```bash
senglade-lights provision --uuid <uuid>
```

5) Control:

```bash
senglade-lights on
senglade-lights brightness 128
senglade-lights rgb 255 0 0
senglade-lights off
```

## Home Assistant (MQTT discovery)

Recommended: Home Assistant Mosquitto add-on (broker).

Then run bridge:

```bash
senglade-lights mqtt-bridge --mqtt-host <broker-ip> --mqtt-user <user> --mqtt-pass <pass>
```

Entity shows as `light.senglade_light` (default name).

## Notes / Limitations

- Uses **optimistic state** (publishes last-commanded values; no guaranteed readback).
- RGB requires device to expose a standard mesh color model (Light HSL preferred). If not present, use `send-vendor` with vendor payloads you discover.

