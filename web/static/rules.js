// Inline editing of auto-export rules. Each rule is a small form whose
// pattern input is read-only until "Edit" (or a double-click) unlocks it;
// Enter saves, Escape or "Cancel" restores the original value. "Remove"
// asks for confirmation. Saving and removing are plain form POSTs.
(function () {
    var forms = document.querySelectorAll('.rule-form');

    Array.prototype.forEach.call(forms, function (form) {
        var input = form.querySelector('input[name="pattern"]');
        var original = form.querySelector('input[name="original"]').value;
        var btn = function (role) { return form.querySelector('[data-role="' + role + '"]'); };

        function setEditing(on) {
            input.readOnly = !on;
            input.classList.toggle('is-editable', on);
            form.classList.toggle('is-editing', on);
            btn('save').hidden = !on;
            btn('cancel').hidden = !on;
            btn('edit').hidden = on;
            btn('remove').hidden = on;
            if (on) {
                input.focus();
                input.setSelectionRange(input.value.length, input.value.length);
            } else {
                input.value = original;
            }
        }

        btn('edit').addEventListener('click', function () { setEditing(true); });
        btn('cancel').addEventListener('click', function () { setEditing(false); });
        input.addEventListener('dblclick', function () { if (input.readOnly) setEditing(true); });

        input.addEventListener('keydown', function (e) {
            if (e.key === 'Escape' && !input.readOnly) {
                e.preventDefault();
                setEditing(false);
            } else if (e.key === 'Enter' && input.readOnly) {
                // Not editing: don't let Enter implicitly submit the form.
                e.preventDefault();
            }
        });

        btn('remove').addEventListener('click', function (e) {
            if (!window.confirm('Remove rule "' + original + '"?')) e.preventDefault();
        });
    });
})();
