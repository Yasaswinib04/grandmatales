(function () {
  'use strict';

  /* ── landing: "Hear her voice first" ──────────────────────────────── */
  var hearBtn = document.getElementById('hearBtn');
  var hearPanel = document.getElementById('hearPanel');
  if (hearBtn && hearPanel) {
    hearBtn.addEventListener('click', function () {
      var open = !hearPanel.hidden;
      hearPanel.hidden = open;
      hearBtn.setAttribute('aria-expanded', String(!open));
      if (!open) hearPanel.classList.add('fade-in');
    });
  }

  /* ── story flow: reveal → settling → goodnight ────────────────────── */
  var flow = document.getElementById('storyFlow');
  if (!flow) return;

  var page      = document.querySelector('.page');
  var reveal    = document.getElementById('stateReveal');
  var settling  = document.getElementById('stateSettling');
  var goodnight = document.getElementById('stateGoodnight');
  var openBtn   = document.getElementById('openStoryBtn');
  var line      = document.getElementById('settleLine');
  var sub       = document.getElementById('settleSub');
  if (!reveal || !settling || !goodnight || !openBtn) return;

  // Latency is always an action — she is never "loading", she is doing
  // something physical. Three beats on rotation so a long wait keeps moving.
  var BEATS = [
    ['Nannamma is pulling<br>her chair closer…', 'She clears her throat. She always does.'],
    ['She’s looking for<br>her glasses…',     'They’re on her head. They are always on her head.'],
    ['She’s turning up<br>the lamp…',         'Just enough to see your face.']
  ];

  var beatTimer = null;
  var settleTimer = null;

  function show(section, pageClass) {
    [reveal, settling, goodnight].forEach(function (s) { s.hidden = s !== section; });
    if (page) {
      page.classList.remove('night', 'night-warm', 'settling-bg');
      if (pageClass) pageClass.split(' ').forEach(function (c) { page.classList.add(c); });
    }
    section.classList.add('fade-in');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  function startSettling() {
    show(settling, 'settling-bg');

    var i = 0;
    beatTimer = setInterval(function () {
      i = (i + 1) % BEATS.length;
      if (line) line.innerHTML = BEATS[i][0];
      if (sub) sub.textContent = BEATS[i][1];
      if (line) { line.classList.remove('fade-in'); void line.offsetWidth; line.classList.add('fade-in'); }
    }, 2600);

    var wait = parseInt(flow.getAttribute('data-settle-ms'), 10) || 7000;
    settleTimer = setTimeout(function () {
      clearInterval(beatTimer);
      show(goodnight, 'night night-warm');
    }, wait);
  }

  openBtn.addEventListener('click', function () {
    // The <a target="_blank"> opens from the user's own gesture, so we never
    // fight a popup blocker. We only swap what our tab is showing.
    setTimeout(startSettling, 200);
  });
})();
