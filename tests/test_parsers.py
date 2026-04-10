from senglade_lights.parsers import parse_model_ids, parse_unicast_address, parse_unprov_scan


def test_parse_unprov_scan_uuid():
    out = "UUID: 00112233445566778899aabbccddeeff RSSI: -44\n"
    devs = parse_unprov_scan(out)
    assert len(devs) == 1
    assert devs[0].uuid == "00112233-4455-6677-8899-aabbccddeeff"
    assert devs[0].rssi == -44


def test_parse_unicast_address():
    assert parse_unicast_address("Provisioned. Unicast address: 0x0005") == "0x0005"


def test_parse_model_ids():
    text = "Models: 0x1000 0x1307 1002"
    assert parse_model_ids(text) == ["1000", "1002", "1307"]

