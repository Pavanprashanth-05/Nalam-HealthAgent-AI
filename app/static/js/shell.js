(function () {
  var btn = document.getElementById('rail-toggle'), rail = document.getElementById('rail');
  if (btn && rail) btn.addEventListener('click', function () {
    var open = rail.classList.toggle('open'); btn.setAttribute('aria-expanded', open ? 'true' : 'false');
  });
})();
