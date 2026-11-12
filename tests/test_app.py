import subprocess

import pytest

import usbids
import app as webapp

FAKE_DEVICES = [
    {'busid': '1-1', 'busnum': 1, 'devnum': 2, 'vidpid': '045e:028e',
     'name': 'Microsoft X-Box360 pad', 'bound': False},
    {'busid': '2-1.1.3', 'busnum': 2, 'devnum': 5, 'vidpid': '36b0:3035',
     'name': '', 'bound': True},
]


@pytest.fixture
def client(monkeypatch, tmp_path):
    rules_file = tmp_path / "auto_usbids.txt"
    rules_file.write_text("Microsoft*\n")
    monkeypatch.setattr(webapp, 'RULES_PATH', str(rules_file))
    monkeypatch.setattr(usbids, 'list_devices', lambda: [dict(d) for d in FAKE_DEVICES])
    monkeypatch.setattr(subprocess, 'check_output',
                         lambda *a, **k: "usbip list output\n---\n---\nlocalhost : Some Device (1-1)\n")
    webapp.app.config['TESTING'] = True
    return webapp.app.test_client()


def test_home_renders_with_mocked_commands(client):
    resp = client.get('/')
    assert resp.status_code == 200
    assert b'1-1' in resp.data
    assert b'bound' in resp.data


def test_save_writes_rules_file(client):
    resp = client.post('/', data={'save': '1', 'editor': 'Microsoft*\nFiiO*\n'})
    assert resp.status_code == 200
    assert webapp._load_rules_content() == 'Microsoft*\nFiiO*\n'


def test_bind_device_rejects_unknown_busid_without_running_a_command(client, monkeypatch):
    calls = []
    monkeypatch.setattr(usbids, 'bind', lambda busid, usbip_path=None: calls.append(busid) or (True, 'ok'))

    resp = client.post('/', data={'bind_device': '1', 'busid': 'not-a-real-device'})

    assert resp.status_code == 200
    assert calls == []
    assert b'Unknown device' in resp.data


def test_bind_device_with_known_busid_calls_bind(client, monkeypatch):
    calls = []

    def fake_bind(busid, usbip_path=None):
        calls.append(busid)
        return True, 'bound ok'

    monkeypatch.setattr(usbids, 'bind', fake_bind)

    resp = client.post('/', data={'bind_device': '1', 'busid': '1-1'})

    assert resp.status_code == 200
    assert calls == ['1-1']


def test_unbind_device_with_known_busid_calls_unbind(client, monkeypatch):
    calls = []

    def fake_unbind(busid, usbip_path=None):
        calls.append(busid)
        return True, 'unbound ok'

    monkeypatch.setattr(usbids, 'unbind', fake_unbind)

    resp = client.post('/', data={'unbind_device': '1', 'busid': '2-1.1.3'})

    assert resp.status_code == 200
    assert calls == ['2-1.1.3']


def test_apply_now_uses_bind_matching(client, monkeypatch):
    calls = []
    monkeypatch.setattr(usbids, 'bind_matching', lambda devices, patterns: calls.append((devices, patterns)) or [])

    resp = client.post('/', data={'apply_now': '1'})

    assert resp.status_code == 200
    assert len(calls) == 1
    assert calls[0][1] == ['Microsoft*']
