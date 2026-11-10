# usbip-server

A free, open-source alternative to VirtualHere: turn a Linux box (a Raspberry Pi 4 works great) into a network USB gateway that automatically exports your devices over USB/IP, with a small web UI to manage the rules.

![Web UI Screenshot](./docs/usbip-web-screenshot.png)

The repository contains an Ansible [playbook](playbook.yaml) that installs the required usbip tools for your Linux distribution, deploys the bundled web tool and sets up systemd services. The [`one-line-installer.sh`](one-line-installer.sh) script provides a quick way to set up Ansible and run the playbook locally. You can also use the Ansible playbook directly if you prefer.

# TL;DR Install
```
curl https://raw.githubusercontent.com/eroldan/usbip-server/main/one-line-installer.sh | bash
```

# Requirements
1. Linux distribution is Debian, Ubuntu, Raspbian, Fedora, Rocky, Centos. Other systemd based distributions can be added easily.

# Personal use case
I use [Moonlight](https://moonlight-stream.org/)/[Sunshine](https://github.com/LizardByte/Sunshine) to stream Windows games which require special controllers. Created this repo to easily deploy a Raspberry Pi 4 as a USB gateway that quickly exports devices which I can network attach later in the Windows machine running the game.

The USB/IP driver for Windows is [usbip-win2](https://github.com/vadimgrn/usbip-win2).

# Rules
There are rules to automatically export matching USB device names. These rules trigger at the time a USB device is plugged in, and for devices already plugged in at boot. Rules are plain glob patterns (one per line, `#` comments and blank lines ignored), matched case-insensitively against the device name reported by `lsusb`, e.g.:
```
Microsoft* Xbox360 Controller
FiiO Electronics*
```

# Web UI
```
http://yourserver:5000
```
- Edit the rules in the text area and press **Save**.
- Press **Apply rules now** after saving to immediately bind every currently plugged-in device that matches, without replugging it or rebooting.
- Press **+** next to a plugged-in device to append its name as a new rule.
- Each plugged-in device also shows whether it's currently bound (exported) and a **Bind**/**Unbind** button to export or stop exporting it on the spot, independently of the rules.
- The bottom panel lists devices currently exported over USB/IP (`usbip list --remote localhost`).

# Security
Not secure, by design, for a trusted LAN only:
- The USB/IP protocol itself has no authentication or encryption.
- The web app has no authentication and runs its commands as root (this may be remedied with entries in `/etc/sudoers` and wrapping commands in `sudo`).
- **Never expose ports 5000 (web UI) or 3240 (usbipd) to the internet.** Keep this on a LAN or VPN you trust.

# Debug
```
udevadm control --log-priority=debug
journalctl -u usbipd -f
journalctl -u usbip-autobind@* -f
journalctl -u usbip-web -f
```

# FAQ
- Q: Why exported devices show weird "unknown vendor : unknown product" instead of descriptive names?
- A: Because usbip don't fetch the description attributes of the device, just uses the vendor & product ids (eg "328f:0073" ) to pick a name from the listings stored in `/usr/share/hwdata/usb.ids` or `/var/lib/usbutils/usb.ids`

# Status
Tested on Fedora, Rocky Linux and CentOS. The playbook also targets Debian, Ubuntu, Raspbian and Raspberry Pi OS using the same codepath, but those haven't been verified as thoroughly.
