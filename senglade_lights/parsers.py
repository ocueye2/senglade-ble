from __future__ import annotations

import re
from dataclasses import dataclass


UUID_RE = re.compile(
    r"(?P<uuid>(?:[0-9a-fA-F]{32})|(?:[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}))"
)
RSSI_RE = re.compile(r"\bRSSI[:=]?\s*(?P<rssi>-?\d+)\b", re.IGNORECASE)
NAME_RE = re.compile(r"\bName[:=]?\s*(?P<name>.+?)\s*$", re.IGNORECASE)


@dataclass(frozen=True)
class UnprovDevice:
    uuid: str
    rssi: int | None = None
    name: str | None = None


def parse_unprov_scan(text: str) -> list[UnprovDevice]:
    devices: dict[str, UnprovDevice] = {}
    lines = text.splitlines()
    for line in lines:
        m = UUID_RE.search(line)
        if not m:
            continue
        uuid = m.group("uuid").lower()
        uuid = _normalize_uuid(uuid)
        rssi = None
        mr = RSSI_RE.search(line)
        if mr:
            try:
                rssi = int(mr.group("rssi"))
            except ValueError:
                rssi = None
        name = None
        mn = NAME_RE.search(line)
        if mn:
            name = mn.group("name").strip()

        prev = devices.get(uuid)
        if prev is None:
            devices[uuid] = UnprovDevice(uuid=uuid, rssi=rssi, name=name)
        else:
            devices[uuid] = UnprovDevice(
                uuid=uuid,
                rssi=rssi if rssi is not None else prev.rssi,
                name=name if name is not None else prev.name,
            )
    return list(devices.values())


MODEL_RE = re.compile(r"(?:0x)?(?P<id>[0-9a-fA-F]{4})")


def parse_model_ids(text: str) -> list[str]:
    ids: set[str] = set()
    for m in MODEL_RE.finditer(text):
        ids.add(m.group("id").lower())
    return sorted(ids)


UNICAST_RE = re.compile(r"\b(?:unicast|address|addr)[:=]?\s*(?P<addr>0x[0-9a-fA-F]{4})\b", re.IGNORECASE)


def parse_unicast_address(text: str) -> str | None:
    m = UNICAST_RE.search(text)
    if not m:
        return None
    return m.group("addr").lower()


def _normalize_uuid(u: str) -> str:
    u = u.replace("-", "")
    if len(u) != 32:
        return u
    return f"{u[0:8]}-{u[8:12]}-{u[12:16]}-{u[16:20]}-{u[20:32]}"

