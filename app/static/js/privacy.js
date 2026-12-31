(function () {
  var NA = window.NA;
  var t = document.getElementById('hist-toggle');
  t.addEventListener('change', function () { NA.api('POST', '/api/settings', { save_history: t.checked }).catch(function () { t.checked = !t.checked; }); });
  document.getElementById('clear-history').addEventListener('click', function () {
    if (!confirm('Delete all saved sessions and messages? This cannot be undone.')) return;
    NA.api('DELETE', '/api/history').then(function (r) {
      document.getElementById('clear-msg').textContent = 'Deleted ' + r.deleted_sessions + ' session(s).';
    }).catch(function (e) { document.getElementById('clear-msg').textContent = e.message; });
  });
  document.getElementById('delete-account').addEventListener('click', function () {
    var pw = document.getElementById('del-pw').value;
    if (!pw) { document.getElementById('del-msg').textContent = 'Enter your password first.'; return; }
    if (!confirm('Permanently delete your account and all data?')) return;
    NA.api('POST', '/api/account/delete', { password: pw }).then(function () { location.href = '/login'; })
      .catch(function (e) { document.getElementById('del-msg').textContent = e.message; });
  });
})();
