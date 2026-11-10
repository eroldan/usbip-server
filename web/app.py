from flask import Flask, render_template, request, redirect, url_for, flash
import os
import subprocess
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
for _candidate in ('/opt/usbip-server', os.path.normpath(os.path.join(_HERE, '..', 'templates'))):
    if os.path.isdir(_candidate) and _candidate not in sys.path:
        sys.path.insert(0, _candidate)

import usbids


app = Flask(__name__)
app.secret_key = 'your_secret_key'  # Needed for flash messages

RULES_PATH = os.path.join(os.path.dirname(__file__), '..', 'auto_usbids.txt')


def _load_rules_content():
    if os.path.exists(RULES_PATH):
        with open(RULES_PATH, 'r', encoding='utf-8') as f:
            return f.read()
    return ''


def _exported_devices_text():
    try:
        lines = subprocess.check_output(['usbip', 'list', '--remote', 'localhost'], text=True).splitlines()
        return '\n'.join(lines[3:])
    except Exception as e:
        return f"Error: {e}"


def _flash_bind_result(verb_ok, verb_fail, busid, name, ok, message):
    verb = verb_ok if ok else verb_fail
    flash(f"{verb} {busid} ({name or busid}): {message}", 'success' if ok else 'danger')


@app.route("/", methods=["GET", "POST"])
def home():
    content = _load_rules_content()

    if request.method == 'POST':
        if 'save' in request.form:
            content = request.form.get('editor', '')
            with open(RULES_PATH, 'w', encoding='utf-8') as f:
                f.write(content)
            flash('File saved successfully!', 'success')

        elif 'apply_now' in request.form:
            patterns = usbids.load_patterns(RULES_PATH) if os.path.exists(RULES_PATH) else []
            results = usbids.bind_matching(usbids.list_devices(), patterns)
            if not results:
                flash('No plugged-in device currently matches the rules.', 'info')
            for r in results:
                _flash_bind_result('Bound', 'Failed to bind', r['busid'], r['name'], r['ok'], r['message'])

        elif 'add_line' in request.form:
            busid = request.form.get('add_busid', '')
            content = request.form.get('editor', '')
            dev = usbids.find_device(usbids.list_devices(), busid)
            if dev is None:
                flash(f'Unknown device {busid} (unplugged?)', 'danger')
            elif not dev['name']:
                flash(f"Device {busid} has no name reported by lsusb; add a rule manually.", 'danger')
            else:
                if content and not content.endswith('\n'):
                    content += '\n'
                content += dev['name']
                content = content.rstrip('\n') + '\n'
                flash(f"Added rule for {dev['name']}", 'success')

        elif 'bind_device' in request.form or 'unbind_device' in request.form:
            busid = request.form.get('busid', '')
            dev = usbids.find_device(usbids.list_devices(), busid)
            if dev is None:
                flash(f'Unknown device {busid} (unplugged?)', 'danger')
            elif 'bind_device' in request.form:
                ok, message = usbids.bind(dev['busid'])
                _flash_bind_result('Bound', 'Failed to bind', dev['busid'], dev['name'], ok, message)
            else:
                ok, message = usbids.unbind(dev['busid'])
                _flash_bind_result('Unbound', 'Failed to unbind', dev['busid'], dev['name'], ok, message)

        # 'update_data' (Refresh) and anything else falls through to a fresh render below

    devices = usbids.list_devices()
    right_panel_output = _exported_devices_text()

    return render_template('home.html', content=content, devices=devices,
                            right_panel_output=right_panel_output)


if __name__ == "__main__":
    app.run()
