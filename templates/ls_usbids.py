#!/usr/bin/python3

from usbids import list_devices


def main():
    """Print a human-readable table of currently attached USB devices."""
    devices = list_devices()

    print(f"{'BusID (sysfs)':<10} {'Bus/Device':<15} {'VID:PID':<15} {'Name'}")
    print("-" * 70)

    for dev in devices:
        busdev = f"Bus {dev['busnum']:03d} Device {dev['devnum']:03d}"
        print(f"{dev['busid']:<10} {busdev:<15} {dev['vidpid']:<15} {dev['name']}")


if __name__ == "__main__":
    main()
