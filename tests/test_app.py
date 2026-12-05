import subprocess

import pytest

import usbids
import app as webapp

FAKE_DEVICES = [
    {'busid': '1-1', 'busnum': 1, 'devnum': 2, 'vidpid': '045e:028e',
     'name': 'Microsoft X-Box360 pad', 'bound': False, 'classes': ['Vendor']},
    {'busid': '2-1.1.3', 'busnum': 2, 'devnum': 5, 'vidpid': '36b0:3035',
     'name': '', 'bound': True, 'classes': ['Audio', 'HID']},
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


def test_home_renders_type_chips_and_filter_data(client):
    html = client.get('/').data.decode()
    assert 'id="device-filter"' in html
    for cls in ('Audio', 'HID', 'Vendor'):
        assert f'data-class="{cls}"' in html
    assert html.count('class="chip"') == 3  # unique across devices
    assert 'data-classes="Audio|HID"' in html
    assert 'data-search="Microsoft X-Box360 pad 1-1 045e:028e"' in html


def test_rules_render_as_items_with_match_counts(client):
    webapp._write_rule_file_lines(['# comment', 'Microsoft*', 'Nothing*'])
    html = client.get('/').data.decode()
    assert 'value="Microsoft*"' in html and 'value="Nothing*"' in html
    assert 'value="# comment"' not in html
    assert '<textarea' not in html
    # Microsoft* matches the X-Box pad, Nothing* matches nothing.
    assert 'match-count has-matches" title="Plugged-in devices this rule matches right now">1<' in html
    assert 'match-count" title="Plugged-in devices this rule matches right now">0<' in html


def test_add_rule_appends_and_rejects_duplicates_and_comments(client):
    client.post('/', data={'rule_add': '1', 'pattern': '  FiiO*  '})
    assert webapp._load_rules_content() == 'Microsoft*\nFiiO*\n'

    resp = client.post('/', data={'rule_add': '1', 'pattern': 'FiiO*'})
    assert b'already exists' in resp.data
    resp = client.post('/', data={'rule_add': '1', 'pattern': '# nope'})
    assert b'cannot start with' in resp.data
    resp = client.post('/', data={'rule_add': '1', 'pattern': '   '})
    assert b'cannot be empty' in resp.data
    assert webapp._load_rules_content() == 'Microsoft*\nFiiO*\n'


def test_edit_and_remove_rule_keep_comments_and_blank_lines(client):
    webapp._write_rule_file_lines(['# header', '', 'Microsoft*', '# note', 'FiiO*'])

    client.post('/', data={'rule_edit': '1', 'line': '2', 'original': 'Microsoft*', 'pattern': 'Microsoft* Xbox*'})
    assert webapp._read_rule_file_lines() == ['# header', '', 'Microsoft* Xbox*', '# note', 'FiiO*']

    client.post('/', data={'rule_remove': '1', 'line': '4', 'original': 'FiiO*'})
    assert webapp._read_rule_file_lines() == ['# header', '', 'Microsoft* Xbox*', '# note']


def test_edit_or_remove_is_refused_if_the_file_changed(client):
    webapp._write_rule_file_lines(['Microsoft*', 'FiiO*'])

    # Line 0 is no longer what the page showed: nothing must be touched.
    resp = client.post('/', data={'rule_remove': '1', 'line': '0', 'original': 'FiiO*'})
    assert b'rules changed' in resp.data
    resp = client.post('/', data={'rule_edit': '1', 'line': '9', 'original': 'FiiO*', 'pattern': 'X'})
    assert b'rules changed' in resp.data
    resp = client.post('/', data={'rule_edit': '1', 'line': 'abc', 'original': 'FiiO*', 'pattern': 'X'})
    assert b'rules changed' in resp.data
    assert webapp._read_rule_file_lines() == ['Microsoft*', 'FiiO*']


def test_rule_from_device_saves_its_name(client):
    resp = client.post('/', data={'rule_from_device': '1', 'busid': '1-1'})
    assert b'Added rule: Microsoft X-Box360 pad' in resp.data
    assert webapp._read_rule_file_lines() == ['Microsoft*', 'Microsoft X-Box360 pad']

    resp = client.post('/', data={'rule_from_device': '1', 'busid': '2-1.1.3'})
    assert b'no name reported' in resp.data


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
