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


@app.route("/", methods=["GET", "POST"])
def home():
    file_path = os.path.join(os.path.dirname(__file__), '..', 'auto_usbids.txt')
    content = ''
    output_lines = []
    data_cmd = ['/opt/usbip-server/ls_usbids.py']

    if request.method == 'POST':
        # Save action (only when Save button is pressed)
        if 'editor' in request.form and 'save' in request.form:
            content = request.form.get('editor', '')
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)
            flash('File saved successfully!', 'success')
            # Re-run data_cmd for fresh output
            try:
                output_lines = subprocess.check_output(data_cmd, text=True).splitlines()
            except Exception as e:
                output_lines = [f"Error: {e}"]
        # Bind every plugged-in device that currently matches a saved rule
        elif 'apply_now' in request.form:
            if os.path.exists(file_path):
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                patterns = usbids.load_patterns(file_path)
            else:
                patterns = []
            results = usbids.bind_matching(usbids.list_devices(), patterns)
            if not results:
                flash('No plugged-in device currently matches the rules.', 'info')
            for r in results:
                verb = 'Bound' if r['ok'] else 'Failed to bind'
                flash(f"{verb} {r['busid']} ({r['name'] or r['busid']}): {r['message']}",
                      'success' if r['ok'] else 'danger')
            try:
                output_lines = subprocess.check_output(data_cmd, text=True).splitlines()
            except Exception as e:
                output_lines = [f"Error: {e}"]
        # Update data_cmd output
        elif 'update_data' in request.form:
            if os.path.exists(file_path):
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
            try:
                output_lines = subprocess.check_output(data_cmd, text=True).splitlines()
            except Exception as e:
                output_lines = [f"Error: {e}"]
        # Add line to editor (append, do not remove from data)
        elif 'add_line' in request.form:
            add_line = request.form.get('add_line')
            content = request.form.get('editor', '')
            # Ensure content ends with a single newline before appending
            if content and not content.endswith('\n'):
                content += '\n'
            elif not content:
                content = ''
            content += ' '.join(add_line.split()[6:])  #+ '\n'
            content = content.rstrip('\n') + '\n'  # Ensure only one newline at the end
            # Always update output_lines for UI refresh
            print(f"Adding line raw: {add_line}")
            print(f"content: {content}")
            try:
                output_lines = subprocess.check_output(data_cmd, text=True).splitlines()
            except Exception as e:
                output_lines = [f"Error: {e}"]
        else:
            # Fallback: just reload
            if os.path.exists(file_path):
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
            try:
                output_lines = subprocess.check_output(data_cmd, text=True).splitlines()
            except Exception as e:
                output_lines = [f"Error: {e}"]
    else:
        # GET: load file and data_cmd output
        if os.path.exists(file_path):
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
        try:
            output_lines = subprocess.check_output(data_cmd, text=True).splitlines()
        except Exception as e:
            output_lines = [f"Error: {e}"]

    # Join output lines for hidden field
    output_lines_str = '\n'.join(output_lines)

    # Get output for the right panel
    try:
        right_panel_output = '\n'.join(subprocess.check_output(['usbip', 'list', '--remote', 'localhost'], text=True).splitlines()[3:])
    except Exception as e:
        right_panel_output = f"Error: {e}"

    return render_template('home.html', content=content, output_lines=output_lines, output_lines_str=output_lines_str, right_panel_output=right_panel_output)



if __name__ == "__main__":
    app.run()
