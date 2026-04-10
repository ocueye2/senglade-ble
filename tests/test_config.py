from pathlib import Path

from senglade_lights.config import AppConfig, load_config, save_config


def test_roundtrip(tmp_path: Path):
    p = tmp_path / "cfg.json"
    cfg = AppConfig()
    cfg.mesh.uuid = "00000000-0000-0000-0000-000000000000"
    cfg.mesh.unicast_address = "0x0005"
    cfg.mesh.models = ["1307", "1000"]
    cfg.state.on = True
    cfg.state.brightness = 42
    save_config(p, cfg)

    cfg2 = load_config(p)
    assert cfg2.mesh.uuid == cfg.mesh.uuid
    assert cfg2.mesh.unicast_address == cfg.mesh.unicast_address
    assert sorted(cfg2.mesh.models) == sorted(cfg.mesh.models)
    assert cfg2.state.on is True
    assert cfg2.state.brightness == 42

