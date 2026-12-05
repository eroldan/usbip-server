// Client-side filtering of the plugged-in device list: a case-insensitive
// regex over name/busid/VID:PID, plus type chips (a device is shown if it
// has any of the selected types). State is kept in localStorage so it
// survives the full-page reload after every Bind/Unbind/Save/Refresh.
(function () {
    var STORE_KEY = 'usbip-device-filter';
    var input = document.getElementById('device-filter');
    var list = document.getElementById('device-list');
    if (!input || !list) return;

    var items = Array.prototype.slice.call(list.querySelectorAll('.device'));
    var chips = Array.prototype.slice.call(document.querySelectorAll('#class-chips .chip'));
    var counter = document.getElementById('device-count');
    var noMatch = document.getElementById('no-match');

    function selectedClasses() {
        return chips
            .filter(function (c) { return c.getAttribute('aria-pressed') === 'true'; })
            .map(function (c) { return c.dataset.class; });
    }

    function save() {
        try {
            localStorage.setItem(STORE_KEY, JSON.stringify({ text: input.value, classes: selectedClasses() }));
        } catch (e) { /* storage disabled: filtering still works */ }
    }

    function load() {
        try {
            var s = JSON.parse(localStorage.getItem(STORE_KEY) || '{}');
            input.value = s.text || '';
            var wanted = s.classes || [];
            chips.forEach(function (c) {
                c.setAttribute('aria-pressed', wanted.indexOf(c.dataset.class) >= 0 ? 'true' : 'false');
            });
        } catch (e) { /* ignore corrupt state */ }
    }

    function apply() {
        var re = null;
        var text = input.value.trim();
        input.classList.remove('is-invalid');
        input.removeAttribute('title');
        if (text) {
            try {
                re = new RegExp(text, 'i');
            } catch (e) {
                // Invalid regex (e.g. while still typing "[") - flag it and
                // don't filter by text until it becomes valid again.
                input.classList.add('is-invalid');
                input.title = e.message;
            }
        }

        var wanted = selectedClasses();
        var shown = 0;
        items.forEach(function (li) {
            var okText = !re || re.test(li.dataset.search);
            var okClass = !wanted.length || li.dataset.classes.split('|').some(function (c) {
                return wanted.indexOf(c) >= 0;
            });
            var visible = okText && okClass;
            li.hidden = !visible;
            if (visible) shown++;
        });

        var filtering = !!re || wanted.length > 0;
        counter.textContent = filtering ? shown + ' / ' + items.length : String(items.length);
        noMatch.hidden = shown > 0;
        save();
    }

    input.addEventListener('input', apply);
    input.addEventListener('keydown', function (e) {
        if (e.key === 'Escape') { input.value = ''; apply(); }
    });
    chips.forEach(function (c) {
        c.addEventListener('click', function () {
            c.setAttribute('aria-pressed', c.getAttribute('aria-pressed') === 'true' ? 'false' : 'true');
            apply();
        });
    });

    load();
    apply();
})();
