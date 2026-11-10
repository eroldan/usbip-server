#!/bin/bash
# This script is run by udev (via systemd, see usbip-autobind@.service) when
# a USB device is connected. $1, if given, is the busid of the device that
# triggered the event, and only that device is (re)bound if it matches a
# rule. With no argument, or with --all, every currently plugged-in device
# matching auto_usbids.txt is bound - used by the web UI's "Apply rules now"
# action.

SCRIPT_PATH=$(dirname "$(realpath "$0")")
cd "$SCRIPT_PATH"

TARGET="${1:---all}"

./bind_usbids.py auto_usbids.txt "$TARGET"

echo 'All done'
