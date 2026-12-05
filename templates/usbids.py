#!/usr/bin/python3
"""Shared helpers for enumerating and binding/unbinding USB devices.

Used by ls_usbids.py, bind_usbids.py and the web app so that device
discovery, name resolution and binding logic live in exactly one place
instead of being re-parsed from human-readable text in several scripts.
"""

import fnmatch
import os
import subprocess

import pyudev


def _lsusb_names():
    """Map (busnum, devnum) -> device name reported by lsusb.

    A device with no descriptor name (lsusb prints nothing after the
    VID:PID) is mapped to '' rather than being skipped.
    """
    try:
        lines = subprocess.check_output(['/usr/bin/lsusb'], text=True).splitlines()
    except (subprocess.CalledProcessError, OSError):
        return {}

    names = {}
    for line in lines:
        # Format: Bus 001 Device 003: ID 36b0:3035 RDMCTMZT CIDOO QK61
        parts = line.split(None, 6)
        if len(parts) < 6:
            continue
        try:
            bus = int(parts[1])
            dev = int(parts[3].rstrip(':'))
        except ValueError:
            continue
        # Some descriptors are padded with trailing spaces; strip them so the
        # name matches rules (which load_patterns() strips too).
        name = parts[6].strip() if len(parts) > 6 else ''
        names[(bus, dev)] = name
    return names


# USB base class codes -> coarse, human-friendly category labels.
# https://www.usb.org/defined-class-codes
CLASS_LABELS = {
    0x01: 'Audio',
    0x02: 'Comm',
    0x03: 'HID',
    0x05: 'Physical',
    0x06: 'Imaging',
    0x07: 'Printer',
    0x08: 'Storage',
    0x09: 'Hub',
    0x0a: 'Comm',
    0x0b: 'Smart card',
    0x0d: 'Security',
    0x0e: 'Video',
    0x0f: 'Health',
    0x10: 'Video',
    0x11: 'Billboard',
    0xdc: 'Diagnostic',
    0xe0: 'Wireless',
    0xfe: 'App specific',
    0xff: 'Vendor',
}

# Device-level class codes meaning "look at the interfaces instead".
_DEFER_TO_INTERFACES = (0x00, 0xef)


def _class_label(raw):
    """Map a raw class attribute (bytes like b'03') to a label, or None."""
    if not raw:
        return None
    try:
        code = int(raw.decode() if isinstance(raw, bytes) else raw, 16)
    except ValueError:
        return None
    if code in _DEFER_TO_INTERFACES:
        return None
    return CLASS_LABELS.get(code, 'Other')


def _device_classes(device):
    """Return the sorted, de-duplicated category labels of a USB device.

    Most devices declare their class per interface (bDeviceClass 00), and
    composite devices have several (a webcam is typically Video + Audio),
    so the interfaces' bInterfaceClass are collected. Interfaces are the
    udev children whose sys_name is '<busid>:<config>.<interface>'.
    """
    labels = set()
    prefix = device.sys_name + ':'
    for child in device.children:
        if child.sys_name.startswith(prefix):
            label = _class_label(child.attributes.get('bInterfaceClass'))
            if label:
                labels.add(label)
    if not labels:
        label = _class_label(device.attributes.get('bDeviceClass'))
        if label:
            labels.add(label)
    return sorted(labels)


def list_devices():
    """Return currently attached USB devices as a list of dicts.

    Each dict has: busid, busnum, devnum, vidpid, name, bound, classes.
    'name' is '' when lsusb reports no descriptor name. 'bound' is True
    when the device is currently bound to the usbip-host driver.
    'classes' is a sorted list of category labels such as ['Audio', 'HID'].
    """
    context = pyudev.Context()
    lsusb_names = _lsusb_names()

    devices = []
    for device in context.list_devices(subsystem='usb', DEVTYPE='usb_device'):
        busnum = device.attributes.asint('busnum')
        devnum = device.attributes.asint('devnum')
        vendor_id = device.attributes.get('idVendor')
        product_id = device.attributes.get('idProduct')
        vendor_id = vendor_id.decode() if vendor_id else '????'
        product_id = product_id.decode() if product_id else '????'

        devices.append({
            'busid': device.sys_name,
            'busnum': busnum,
            'devnum': devnum,
            'vidpid': f"{vendor_id}:{product_id}",
            'name': lsusb_names.get((busnum, devnum), ''),
            'bound': device.driver == 'usbip-host',
            'classes': _device_classes(device),
        })
    return devices


def find_device(devices, busid):
    """Return the device dict in `devices` whose busid matches, or None."""
    for dev in devices:
        if dev['busid'] == busid:
            return dev
    return None


def load_patterns(filename):
    """Load glob patterns from a rules file, ignoring blanks and comments."""
    with open(filename, 'r', encoding='utf-8') as f:
        return [line.strip() for line in f if line.strip() and not line.startswith('#')]


def matches(name, patterns):
    """Case-insensitive glob match of a device name against rule patterns."""
    name_lower = (name or '').lower()
    return any(fnmatch.fnmatch(name_lower, pat.lower()) for pat in patterns)


def find_usbip_binary():
    for path in ('/usr/sbin/usbip', '/usr/bin/usbip'):
        if os.path.isfile(path):
            return path
    return None


def bind(busid, usbip_path=None):
    """Bind (export) the device at busid. Returns (ok, message)."""
    usbip_path = usbip_path or find_usbip_binary()
    if not usbip_path:
        return False, 'usbip binary not found'
    result = subprocess.run([usbip_path, 'bind', '--busid', busid],
                             capture_output=True, text=True, check=False)
    output = (result.stdout + result.stderr).strip()
    if result.returncode == 0 or 'already bound' in output.lower():
        return True, output or f'{busid} bound'
    return False, output or f'failed to bind {busid}'


def unbind(busid, usbip_path=None):
    """Unbind (stop exporting) the device at busid. Returns (ok, message)."""
    usbip_path = usbip_path or find_usbip_binary()
    if not usbip_path:
        return False, 'usbip binary not found'
    result = subprocess.run([usbip_path, 'unbind', '--busid', busid],
                             capture_output=True, text=True, check=False)
    output = (result.stdout + result.stderr).strip()
    if result.returncode == 0:
        return True, output or f'{busid} unbound'
    return False, output or f'failed to unbind {busid}'


def bind_matching(devices, patterns):
    """Bind every device in `devices` whose name matches `patterns`.

    Returns a list of dicts: busid, name, ok, message - one per device
    that was attempted. Devices that don't match any pattern are skipped
    entirely.
    """
    usbip_path = find_usbip_binary()
    results = []
    for dev in devices:
        if not matches(dev['name'], patterns):
            continue
        if usbip_path:
            ok, message = bind(dev['busid'], usbip_path)
        else:
            ok, message = False, 'usbip binary not found'
        results.append({'busid': dev['busid'], 'name': dev['name'], 'ok': ok, 'message': message})
    return results
