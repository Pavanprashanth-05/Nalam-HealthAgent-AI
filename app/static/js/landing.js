/* Switch between Sign in / Create account without a page reload (links still work without JavaScript). */
(function () {
  var tabs = document.querySelectorAll('.tabs a'), forms = document.querySelectorAll('.glass form');
  function show(name) {
    forms.forEach(function (f) { f.hidden = f.dataset.form !== name; });
    tabs.forEach(function (t) { t.setAttribute('aria-selected', t.dataset.tab === name ? 'true' : 'false'); });
    var first = document.querySelector('form[data-form="' + name + '"] input[type=email]'); if (first) first.focus();
  }
  tabs.forEach(function (t) {
    t.addEventListener('click', function (e) { e.preventDefault(); show(t.dataset.tab); try { history.replaceState(null, '', t.getAttribute('href')); } catch (err) { /* ignored when opened from a file */ } });
  });
})();
