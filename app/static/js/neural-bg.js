/* Background for the consultation page: slowly drifting glowing nodes joined by thin lines. */
(function () {
  var cv = document.getElementById('net'); if (!cv) return;
  var ctx = cv.getContext('2d'), W, H, dpr, pts = [];
  var still = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  function resize() {
    dpr = Math.min(window.devicePixelRatio || 1, 2); W = innerWidth; H = innerHeight;
    cv.width = W * dpr; cv.height = H * dpr; ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    var n = Math.round(Math.min(70, Math.max(26, (W * H) / 24000)));
    pts = []; for (var i = 0; i < n; i++) pts.push({ x: Math.random() * W, y: Math.random() * H, vx: (Math.random() - .5) * .22, vy: (Math.random() - .5) * .22, r: 1 + Math.random() * 1.8, c: Math.random() < .5 ? '94,230,255' : '139,124,255' });
  }
  function draw() {
    ctx.clearRect(0, 0, W, H);
    for (var i = 0; i < pts.length; i++) {
      var a = pts[i];
      if (!still) { a.x += a.vx; a.y += a.vy; if (a.x < -20) a.x = W + 20; if (a.x > W + 20) a.x = -20; if (a.y < -20) a.y = H + 20; if (a.y > H + 20) a.y = -20; }
      for (var j = i + 1; j < pts.length; j++) {
        var b = pts[j], dx = a.x - b.x, dy = a.y - b.y, d = Math.sqrt(dx * dx + dy * dy);
        if (d < 150) { ctx.strokeStyle = 'rgba(' + a.c + ',' + (0.22 * (1 - d / 150)) + ')'; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke(); }
      }
      ctx.fillStyle = 'rgba(' + a.c + ',.85)'; ctx.shadowColor = 'rgba(' + a.c + ',.9)'; ctx.shadowBlur = 10;
      ctx.beginPath(); ctx.arc(a.x, a.y, a.r, 0, 6.2832); ctx.fill(); ctx.shadowBlur = 0;
    }
    if (!still) requestAnimationFrame(draw);
  }
  resize(); addEventListener('resize', function () { resize(); if (still) draw(); }); draw();
})();
