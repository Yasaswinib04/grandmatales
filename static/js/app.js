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

  /* ── waitlist: send it to a friend ────────────────────────────────── */
  // Falls back to the wa.me href in the markup when the Web Share sheet
  // isn't available, so the button always does something.
  var shareBtn = document.getElementById('shareBtn');
  if (shareBtn && navigator.share) {
    shareBtn.addEventListener('click', function (e) {
      e.preventDefault();
      navigator.share({
        title: 'Granny Tales — Kathalu by Nannamma',
        text: shareBtn.getAttribute('data-share-text'),
        url: shareBtn.getAttribute('data-share-url')
      }).catch(function () { window.open(shareBtn.href, '_blank', 'noopener'); });
    });
  }

  /* ── story flow: reveal → settling → story → goodnight ────────────── */
  var flow = document.getElementById('storyFlow');
  if (!flow) return;

  var page      = document.querySelector('.page');
  var reveal    = document.getElementById('stateReveal');
  var settling  = document.getElementById('stateSettling');
  var story     = document.getElementById('stateStory');
  var goodnight = document.getElementById('stateGoodnight');
  var openBtn   = document.getElementById('openStoryBtn');
  var endBtn    = document.getElementById('endStoryBtn');
  var line      = document.getElementById('settleLine');
  var sub       = document.getElementById('settleSub');
  var frame     = document.getElementById('vaaniFrame');
  var fill      = document.getElementById('storyProgressFill');
  var timeLeft  = document.getElementById('storyTimeLeft');
  var asleep    = document.getElementById('stateAsleep');
  var wobble    = document.getElementById('storyWobble');
  var troubleBtn = document.getElementById('troubleBtn');
  var sleepBtn  = document.getElementById('letHerSleepBtn');
  var refundNote = document.getElementById('refundNote');
  var sessionId = flow.getAttribute('data-session-id');
  if (!reveal || !settling || !goodnight || !openBtn) return;

  var sessionUrl = flow.getAttribute('data-session-url');
  var embedMode  = flow.getAttribute('data-embed-mode') || 'iframe';
  var ttlSeconds = parseInt(flow.getAttribute('data-ttl-seconds'), 10) || 400;

  // Latency is always an action — she is never "loading", she is doing
  // something physical. Three beats on rotation so a long wait keeps moving.
  var BEATS = [
    ['Nannamma is pulling<br>her chair closer…', 'She clears her throat. She always does.'],
    ['She’s looking for<br>her glasses…',        'They’re on her head. They are always on her head.'],
    ['She’s turning up<br>the lamp…',            'Just enough to see your face.']
  ];

  var beatTimer = null;
  var settleTimer = null;
  var tickTimer = null;

  var states = [reveal, settling, story, goodnight, asleep].filter(Boolean);

  function show(section, pageClass) {
    states.forEach(function (s) { s.hidden = s !== section; });
    if (page) {
      page.classList.remove('night', 'night-warm', 'settling-bg');
      if (pageClass) pageClass.split(' ').forEach(function (c) { page.classList.add(c); });
    }
    section.classList.add('fade-in');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  function stopTimers() {
    clearInterval(beatTimer);
    clearTimeout(settleTimer);
    clearInterval(tickTimer);
  }

  function toGoodnight() {
    stopTimers();
    // Let her window go quiet — otherwise her voice outlives the screen.
    if (frame) frame.removeAttribute('src');
    show(goodnight, 'night night-warm');
  }

  /* ── the lamp: count the tale down, then say goodnight ─────────────── */
  function startStory() {
    show(story, 'night');

    var started = Date.now();
    tickTimer = setInterval(function () {
      var elapsed = (Date.now() - started) / 1000;
      var pct = Math.min(100, (elapsed / ttlSeconds) * 100);
      if (fill) fill.style.width = pct + '%';

      if (timeLeft) {
        var remaining = Math.max(0, ttlSeconds - elapsed);
        var mins = Math.ceil(remaining / 60);
        timeLeft.textContent = remaining <= 45
          ? 'she’s nearly at the end…'
          : 'about ' + mins + ' minute' + (mins === 1 ? '' : 's') + ' left';
      }

      // The session dies at the TTL; move to goodnight ourselves a moment
      // later so the screen never sits on a dead frame.
      if (elapsed >= ttlSeconds + 3) toGoodnight();
    }, 1000);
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

    var wait = parseInt(flow.getAttribute('data-settle-ms'), 10) || 4200;
    settleTimer = setTimeout(function () {
      clearInterval(beatTimer);
      if (embedMode === 'iframe' && frame) startStory();
      else show(goodnight, 'night night-warm');
    }, wait);
  }

  openBtn.addEventListener('click', function () {
    if (embedMode === 'iframe' && frame) {
      // Load her session while the settling beats play, so by the time the
      // lamp screen appears she is already connected and talking.
      if (!frame.getAttribute('src')) frame.setAttribute('src', sessionUrl);
      startSettling();
    } else {
      // The <a target="_blank"> opens from the user's own gesture, so we never
      // fight a popup blocker. We only swap what our tab is showing.
      setTimeout(startSettling, 200);
    }
  });

  if (endBtn) endBtn.addEventListener('click', toGoodnight);

  /* ── trouble: a wobble first, then she's dozed off ─────────────────── */

  // Two free stories is all anyone gets, so a session that broke must not
  // spend one. Ask the server for the credit back; the copy on screen only
  // promises it once the server has agreed.
  function askForRefund() {
    if (!sessionId) return;
    var body = new FormData();
    body.append('session_id', sessionId);
    fetch('/story-broke', { method: 'POST', body: body, credentials: 'same-origin' })
      .then(function (r) { return r.json(); })
      .then(function (d) {
        if (refundNote && d && d.ok && !d.refunded) {
          // Already refunded once — don't promise it twice.
          refundNote.innerHTML = 'She’ll start again from the beginning.';
        }
      })
      .catch(function () {
        if (refundNote) {
          refundNote.innerHTML = 'She’ll start again from the beginning.<br>' +
            'If this cost you a story, write to us and we’ll put it back.';
        }
      });
  }

  function toAsleep() {
    stopTimers();
    if (frame) frame.removeAttribute('src');
    if (asleep) {
      askForRefund();
      show(asleep, 'night');
    } else {
      toGoodnight();
    }
  }

  if (troubleBtn) {
    troubleBtn.addEventListener('click', function () {
      // Show the wobble first — a blip shouldn't take over the screen.
      if (wobble && wobble.hidden) {
        wobble.hidden = false;
        wobble.classList.add('fade-in');
        setTimeout(function () { if (wobble) wobble.hidden = true; }, 4000);
        return;
      }
      toAsleep();
    });
  }

  if (sleepBtn) sleepBtn.addEventListener('click', toGoodnight);
})();
