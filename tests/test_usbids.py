import subprocess

import usbids


class FakeAttrs:
    def __init__(self, data):
        self._data = data

    def asint(self, key):
        return int(self._data[key])

    def get(self, key):
        val = self._data.get(key)
        return val.encode() if val is not None else None


class FakeDevice:
    def __init__(self, sys_name, busnum, devnum, vendor, product, driver=None,
                 device_class='00', interface_classes=(), children=()):
        self.sys_name = sys_name
        self.driver = driver
        self.attributes = FakeAttrs({
            'busnum': busnum,
            'devnum': devnum,
            'idVendor': vendor,
            'idProduct': product,
            'bDeviceClass': device_class,
        })
        # Like pyudev, children includes every descendant: the device's own
        # interfaces plus anything further down (e.g. devices behind a hub).
        self.children = [FakeInterface(f"{sys_name}:1.{i}", cls)
                         for i, cls in enumerate(interface_classes)] + list(children)


class FakeInterface:
    def __init__(self, sys_name, interface_class):
        self.sys_name = sys_name
        self.attributes = FakeAttrs({'bInterfaceClass': interface_class})


class FakeContext:
    def __init__(self, devices):
        self._devices = devices

    def list_devices(self, **kwargs):
        return list(self._devices)


def test_matches_case_insensitive():
    patterns = ["Microsoft* Xbox360 Controller", "FiiO Electronics*"]
    assert usbids.matches("MICROSOFT CORP. XBOX360 CONTROLLER", patterns)
    assert usbids.matches("fiio electronics usb dac", patterns)
    assert not usbids.matches("Logitech Mouse", patterns)


def test_matches_empty_name_never_crashes():
    assert usbids.matches('', ["*"]) is True
    assert usbids.matches(None, ["Some Device"]) is False


def test_find_device_handles_tricky_busids():
    devices = [
        {'busid': '1-1', 'name': 'a'},
        {'busid': '1-1.2', 'name': 'b'},
        {'busid': '1-1.10', 'name': 'c'},
        {'busid': '2-1.1.3', 'name': 'd'},
    ]
    assert usbids.find_device(devices, '1-1.10')['name'] == 'c'
    assert usbids.find_device(devices, '2-1.1.3')['name'] == 'd'
    assert usbids.find_device(devices, '1-1')['name'] == 'a'
    assert usbids.find_device(devices, '9-9') is None


def test_load_patterns_ignores_blank_and_comment_lines(tmp_path):
    rules = tmp_path / "auto_usbids.txt"
    rules.write_text("# comment\n\nMicrosoft*\n   \nFiiO*\n")
    assert usbids.load_patterns(str(rules)) == ["Microsoft*", "FiiO*"]


def test_lsusb_names_handles_device_with_no_name(monkeypatch):
    fake_output = (
        "Bus 001 Device 002: ID 1234:5678 Some Vendor Some Product\n"
        "Bus 001 Device 003: ID 36b0:3035\n"  # no descriptor name at all
    )
    monkeypatch.setattr(subprocess, 'check_output', lambda *a, **k: fake_output)
    names = usbids._lsusb_names()
    assert names[(1, 2)] == "Some Vendor Some Product"
    assert names[(1, 3)] == ""


def test_lsusb_names_strips_padded_descriptor_names(monkeypatch):
    fake_output = "Bus 001 Device 004: ID 2109:2817 VIA Labs, Inc. USB2.0 Hub             \n"
    monkeypatch.setattr(subprocess, 'check_output', lambda *a, **k: fake_output)
    assert usbids._lsusb_names()[(1, 4)] == "VIA Labs, Inc. USB2.0 Hub"


def test_device_classes_from_interfaces_deduplicated_and_sorted():
    webcam = FakeDevice('1-3', 1, 4, '0d8c', '0014', device_class='ef',
                        interface_classes=('0e', '0e', '01', '01', '03'))
    assert usbids._device_classes(webcam) == ['Audio', 'HID', 'Video']


def test_device_classes_ignores_interfaces_of_devices_behind_a_hub():
    keyboard = FakeDevice('1-2.1', 1, 6, '046d', 'c534', interface_classes=('03',))
    hub = FakeDevice('1-2', 1, 5, '2109', '2817', device_class='09',
                     interface_classes=('09',), children=[keyboard] + keyboard.children)
    assert usbids._device_classes(hub) == ['Hub']


def test_device_classes_falls_back_to_device_class_and_unknown_codes():
    no_interfaces = FakeDevice('1-4', 1, 7, 'aaaa', 'bbbb', device_class='08')
    assert usbids._device_classes(no_interfaces) == ['Storage']
    unknown = FakeDevice('1-5', 1, 8, 'aaaa', 'bbbb', interface_classes=('42',))
    assert usbids._device_classes(unknown) == ['Other']
    bare = FakeDevice('1-6', 1, 9, 'aaaa', 'bbbb')
    assert usbids._device_classes(bare) == []


def test_list_devices_reports_empty_name_and_bound_state(monkeypatch):
    fake_output = "Bus 002 Device 005: ID aaaa:bbbb\n"
    monkeypatch.setattr(subprocess, 'check_output', lambda *a, **k: fake_output)
    fake_devices = [
        FakeDevice('2-1.1.3', 2, 5, 'aaaa', 'bbbb', driver='usbip-host', interface_classes=('03',)),
        FakeDevice('1-1.10', 1, 9, '0001', '0002', driver='usbhid'),
    ]
    monkeypatch.setattr(usbids.pyudev, 'Context', lambda: FakeContext(fake_devices))

    devices = usbids.list_devices()
    by_busid = {d['busid']: d for d in devices}

    assert by_busid['2-1.1.3']['name'] == ''  # no descriptor name: empty, not a crash
    assert by_busid['2-1.1.3']['bound'] is True
    assert by_busid['1-1.10']['bound'] is False
    assert by_busid['1-1.10']['vidpid'] == '0001:0002'
    assert by_busid['2-1.1.3']['classes'] == ['HID']
    assert by_busid['1-1.10']['classes'] == []


def test_bind_treats_already_bound_as_success(monkeypatch):
    def fake_run(cmd, **kwargs):
        assert cmd == ['/usr/sbin/usbip', 'bind', '--busid', '1-1']
        assert kwargs.get('shell', False) is False
        return subprocess.CompletedProcess(cmd, 1, stdout='', stderr='bind_device: error: already bound\n')

    monkeypatch.setattr(subprocess, 'run', fake_run)
    ok, message = usbids.bind('1-1', usbip_path='/usr/sbin/usbip')
    assert ok is True
    assert 'already bound' in message.lower()


def test_unbind_reports_failure(monkeypatch):
    def fake_run(cmd, **kwargs):
        assert cmd == ['/usr/sbin/usbip', 'unbind', '--busid', '1-1']
        return subprocess.CompletedProcess(cmd, 1, stdout='', stderr='unbind_device: error: not bound\n')

    monkeypatch.setattr(subprocess, 'run', fake_run)
    ok, message = usbids.unbind('1-1', usbip_path='/usr/sbin/usbip')
    assert ok is False
    assert 'not bound' in message.lower()


def test_bind_matching_only_binds_devices_that_match(monkeypatch):
    devices = [
        {'busid': '1-1', 'name': 'Microsoft Xbox360 Controller'},
        {'busid': '1-2', 'name': 'Random Mouse'},
    ]
    calls = []

    def fake_bind(busid, usbip_path=None):
        calls.append(busid)
        return True, f"{busid} bound"

    monkeypatch.setattr(usbids, 'find_usbip_binary', lambda: '/usr/sbin/usbip')
    monkeypatch.setattr(usbids, 'bind', fake_bind)

    results = usbids.bind_matching(devices, ["Microsoft* Xbox360 Controller"])

    assert calls == ['1-1']
    assert results == [{'busid': '1-1', 'name': 'Microsoft Xbox360 Controller', 'ok': True, 'message': '1-1 bound'}]


def test_bind_matching_without_usbip_binary(monkeypatch):
    devices = [{'busid': '1-1', 'name': 'Microsoft Xbox360 Controller'}]
    monkeypatch.setattr(usbids, 'find_usbip_binary', lambda: None)

    results = usbids.bind_matching(devices, ["Microsoft*"])

    assert results[0]['ok'] is False
    assert 'not found' in results[0]['message']
