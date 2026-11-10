#!/usr/bin/python3

import sys

from usbids import list_devices, load_patterns, bind_matching


def main():
    """
    Bind USB devices that match glob patterns in a rules file.

    Usage: bind_usbids.py rulesfile.txt [busid|--all]

    With a busid, only that device is considered (used by udev/systemd
    when a single device is plugged in). With no argument, or --all,
    every currently attached device matching a rule is bound (used for
    the web UI's "apply rules now" action).
    """
    if len(sys.argv) not in (2, 3):
        print(f"Usage: {sys.argv[0]} rulesfile.txt [busid|--all]")
        sys.exit(1)

    patterns_file = sys.argv[1]
    target = sys.argv[2] if len(sys.argv) == 3 else '--all'

    patterns = load_patterns(patterns_file)
    devices = list_devices()

    if target != '--all':
        devices = [d for d in devices if d['busid'] == target]
        if not devices:
            print(f"[INFO] Device {target} not found (already unplugged?)")
            return

    results = bind_matching(devices, patterns)

    if not results:
        suffix = '' if target == '--all' else f' for {target}'
        print(f"[INFO] No matching device{suffix}")
        return

    for r in results:
        status = 'OK' if r['ok'] else 'FAILED'
        print(f"[{status}] bind {r['busid']} ({r['name']}): {r['message']}")

    sys.exit(0 if all(r['ok'] for r in results) else 1)


if __name__ == '__main__':
    main()
