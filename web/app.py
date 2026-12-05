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


# Rules are edited one at a time, but stored in the same plain-text file the
# udev autobind job reads. Each rule is addressed by its line number in that
# file, so comments and blank lines around it are preserved untouched. A rule
# line is what usbids.load_patterns() treats as one: not blank, not starting
# with '#'.

def _is_rule_line(line):
    return bool(line.strip()) and not line.startswith('#')


def _read_rule_file_lines():
    return _load_rules_content().splitlines()


def _write_rule_file_lines(lines):
    """Atomically replace the rules file, so autobind never sees a partial file."""
    tmp_path = RULES_PATH + '.tmp'
    with open(tmp_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n' if lines else '')
    os.replace(tmp_path, RULES_PATH)


def _list_rules():
    """Return the rules as [{'line': n, 'pattern': str}] in file order."""
    return [{'line': n, 'pattern': line.strip()}
            for n, line in enumerate(_read_rule_file_lines()) if _is_rule_line(line)]


def _clean_pattern(raw):
    """Validate a user-supplied pattern. Returns (pattern, error)."""
    pattern = (raw or '').strip()
    if not pattern:
        return None, 'A rule cannot be empty.'
    if pattern.startswith('#'):
        return None, "A rule cannot start with '#' (that would make it a comment)."
    if '\n' in pattern or '\r' in pattern:
        return None, 'A rule must be a single line.'
    return pattern, None


def _add_rule(raw):
    pattern, error = _clean_pattern(raw)
    if error:
        flash(error, 'danger')
        return
    if any(r['pattern'] == pattern for r in _list_rules()):
        flash(f'Rule already exists: {pattern}', 'info')
        return
    _write_rule_file_lines(_read_rule_file_lines() + [pattern])
    flash(f'Added rule: {pattern}', 'success')


def _locate_rule(lines, line_no, original):
    """Return the index of the rule the user saw, or None if the file changed."""
    try:
        n = int(line_no)
    except (TypeError, ValueError):
        return None
    if 0 <= n < len(lines) and _is_rule_line(lines[n]) and lines[n].strip() == original:
        return n
    return None


def _edit_rule(line_no, original, raw):
    pattern, error = _clean_pattern(raw)
    if error:
        flash(error, 'danger')
        return
    lines = _read_rule_file_lines()
    n = _locate_rule(lines, line_no, original)
    if n is None:
        flash('The rules changed since this page was loaded; nothing was edited. Try again.', 'danger')
        return
    if pattern == original:
        return
    if any(r['pattern'] == pattern for r in _list_rules()):
        flash(f'Rule already exists: {pattern}', 'info')
        return
    lines[n] = pattern
    _write_rule_file_lines(lines)
    flash(f'Updated rule: {original} \u2192 {pattern}', 'success')


def _remove_rule(line_no, original):
    lines = _read_rule_file_lines()
    n = _locate_rule(lines, line_no, original)
    if n is None:
        flash('The rules changed since this page was loaded; nothing was removed. Try again.', 'danger')
        return
    del lines[n]
    _write_rule_file_lines(lines)
    flash(f'Removed rule: {original}', 'success')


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
    if request.method == 'POST':
        form = request.form
        if 'rule_add' in form:
            _add_rule(form.get('pattern'))

        elif 'rule_edit' in form:
            _edit_rule(form.get('line'), form.get('original', ''), form.get('pattern'))

        elif 'rule_remove' in form:
            _remove_rule(form.get('line'), form.get('original', ''))

        elif 'apply_now' in form:
            patterns = usbids.load_patterns(RULES_PATH) if os.path.exists(RULES_PATH) else []
            results = usbids.bind_matching(usbids.list_devices(), patterns)
            if not results:
                flash('No plugged-in device currently matches the rules.', 'info')
            for r in results:
                _flash_bind_result('Bound', 'Failed to bind', r['busid'], r['name'], r['ok'], r['message'])

        elif 'rule_from_device' in form:
            busid = form.get('busid', '')
            dev = usbids.find_device(usbids.list_devices(), busid)
            if dev is None:
                flash(f'Unknown device {busid} (unplugged?)', 'danger')
            elif not dev['name']:
                flash(f"Device {busid} has no name reported by lsusb; add a rule manually.", 'danger')
            else:
                _add_rule(dev['name'])

        elif 'bind_device' in form or 'unbind_device' in form:
            busid = form.get('busid', '')
            dev = usbids.find_device(usbids.list_devices(), busid)
            if dev is None:
                flash(f'Unknown device {busid} (unplugged?)', 'danger')
            elif 'bind_device' in form:
                ok, message = usbids.bind(dev['busid'])
                _flash_bind_result('Bound', 'Failed to bind', dev['busid'], dev['name'], ok, message)
            else:
                ok, message = usbids.unbind(dev['busid'])
                _flash_bind_result('Unbound', 'Failed to unbind', dev['busid'], dev['name'], ok, message)

        # 'update_data' (Refresh) and anything else falls through to a fresh render below

    devices = usbids.list_devices()
    rules = _list_rules()
    for rule in rules:
        rule['matches'] = sum(1 for d in devices if usbids.matches(d['name'], [rule['pattern']]))
    right_panel_output = _exported_devices_text()

    return render_template('home.html', rules=rules, devices=devices,
                            right_panel_output=right_panel_output)


if __name__ == "__main__":
    app.run()
