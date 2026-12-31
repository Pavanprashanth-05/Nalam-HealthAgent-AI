/* Moving ECG line (canvas). Pure JS, no libraries. Respects prefers-reduced-motion (draws one still frame). */
(function () {
  var cv = document.getElementById('ecg'); if (!cv) return;
  var ctx = cv.getContext('2d'), W = 0, H = 0, dpr = 1;
  var still = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  function g(x, mu, s) { var d = x - mu; return Math.exp(-(d * d) / (2 * s * s)); }
  // one heartbeat, phase 0..1: P wave, Q dip, R spike, S dip, T wave
  function beat(p) { return 0.10 * g(p, .18, .025) - 0.12 * g(p, .30, .008) + 1.0 * g(p, .335, .007) - 0.28 * g(p, .37, .01) + 0.22 * g(p, .60, .045); }
  function resize() {
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    W = window.innerWidth; H = window.innerHeight;
    cv.width = W * dpr; cv.height = H * dpr; ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }
  function line(t, cy, amp, period, speed, width, alpha, dot) {
    var off = t * speed, grad = ctx.createLinearGradient(0, 0, W, 0);
    grad.addColorStop(0, 'rgba(43,255,136,0)'); grad.addColorStop(.45, 'rgba(43,255,136,' + (alpha * .55) + ')'); grad.addColorStop(1, 'rgba(120,255,180,' + alpha + ')');
    ctx.beginPath();
    var dotY = cy, dotX = W * 0.74;
    for (var x = 0; x <= W; x += 2) {
      var ph = (((x + off) / period) % 1 + 1) % 1, y = cy - beat(ph) * amp;
      if (Math.abs(x - dotX) < 1.5) dotY = y;
      x === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
    }
    ctx.strokeStyle = grad; ctx.lineWidth = width; ctx.lineJoin = 'round'; ctx.shadowColor = 'rgba(43,255,136,.9)'; ctx.shadowBlur = 16; ctx.stroke();
    if (dot) {
      ctx.shadowBlur = 28; ctx.fillStyle = '#C8FFE0'; ctx.beginPath(); ctx.arc(dotX, dotY, 4 + Math.sin(t / 160) * 0.8, 0, 6.2832); ctx.fill();
    }
    ctx.shadowBlur = 0;
  }
  function frame(ts) {
    ctx.clearRect(0, 0, W, H);
    var period = Math.max(360, W / 3.4);
    line(ts, H * 0.40, H * 0.20, period, 0.16, 2.6, 1, true);        // main line
    line(ts, H * 0.80, H * 0.07, period * 1.4, 0.10, 1.4, 0.28, false); // faint second line
    if (!still) requestAnimationFrame(frame);
  }
  resize(); window.addEventListener('resize', function () { resize(); if (still) frame(0); });
  requestAnimationFrame(frame);
})();
