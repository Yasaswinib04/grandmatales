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
  var audio     = document.getElementById('storyAudio');
  var bars      = document.getElementById('storyBars');
  var caption   = document.getElementById('storyCaption');
  var tapWrap   = document.getElementById('tapToHear');
  var tapBtn    = document.getElementById('tapToHearBtn');
  var fill      = document.getElementById('storyProgressFill');
  var timeLeft  = document.getElementById('storyTimeLeft');
  var asleep    = document.getElementById('stateAsleep');
  var wobble    = document.getElementById('storyWobble');
  var troubleBtn = document.getElementById('troubleBtn');
  var sleepBtn  = document.getElementById('letHerSleepBtn');
  var refundNote = document.getElementById('refundNote');
  var sessionId = flow.getAttribute('data-session-id');
  if (!reveal || !settling || !goodnight || !openBtn) return;

  var lkToken     = flow.getAttribute('data-lk-token');
  var lkUrl       = flow.getAttribute('data-lk-url');
  var captionsUrl = flow.getAttribute('data-captions-url');
  var childCanSpeak = flow.getAttribute('data-child-can-speak') === '1';
  var silentTrack   = flow.getAttribute('data-silent-track') === '1';
  var endPhrase     = flow.getAttribute('data-end-phrase') || '';
  var ttlSeconds  = parseInt(flow.getAttribute('data-ttl-seconds'), 10) || 400;
  var quietSeconds = parseInt(flow.getAttribute('data-quiet-seconds'), 10) || 12;

  var room = null;
  var captionSocket = null;
  var audioCtx = null;
  var ended = false;
  var saidGoodnight = false;   // did we hear her closing line, if there is one?
  var spokeAt = 0;             // when she was last heard saying anything
  var quietTimer = null;

  // Compare on letters alone. Punctuation and spacing drift between what the
  // prompt asks for and what the transcriber writes down; the words don't.
  function bare(s) {
    return (s || '').replace(/[\s.,!?;:'"“”‘’…\-—]/g, '');
  }
  var endNeedle = bare(endPhrase);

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
    clearInterval(quietTimer);
  }

  function leaveRoom() {
    // Her voice must never outlive the screen.
    if (captionSocket) { try { captionSocket.close(); } catch (e) {} captionSocket = null; }
    if (room) { try { room.disconnect(); } catch (e) {} room = null; }
    if (audioCtx) { try { audioCtx.close(); } catch (e) {} audioCtx = null; }
    if (audio) { try { audio.pause(); audio.srcObject = null; } catch (e) {} }
  }

  function toGoodnight() {
    if (ended) return;
    ended = true;
    stopTimers();
    leaveRoom();
    reportOutcome('complete');
    show(goodnight, 'night night-warm');
  }

  // The session is over. It counts as told if she actually said something —
  // and, when a closing line is configured, if she reached it.
  function storyStopped() {
    if (ended) return;
    var reachedEnd = endNeedle ? saidGoodnight : spokeAt > 0;
    if (reachedEnd) {
      toGoodnight();
    } else {
      toAsleep('unfinished'); // she never got going — refund, and never say why
    }
  }

  // She stops when the tale is done, not when a clock says so. Once she has
  // been quiet for a while the story is over: move on, and leave the room so
  // nobody is billed for silence.
  function watchForQuiet() {
    clearInterval(quietTimer);
    quietTimer = setInterval(function () {
      if (ended || !spokeAt) return;
      if ((Date.now() - spokeAt) / 1000 >= quietSeconds) {
        clearInterval(quietTimer);
        toGoodnight();
      }
    }, 1000);
  }

  /* ── the lamp: count the tale down, then say goodnight ─────────────── */
  function startStory() {
    show(story, 'night');
    watchForQuiet();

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
      if (elapsed >= ttlSeconds + 3) storyStopped();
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
      startStory();
    }, wait);
  }

  /* ── her voice: join the LiveKit room the agent was dispatched to ──── */

  function attachHerVoice(track) {
    if (!audio) return;
    track.attach(audio);
    var p = audio.play();
    if (p && p.catch) {
      p.catch(function () { if (tapWrap) tapWrap.hidden = false; });
    }
  }

  // LiveKit keeps its own audio elements alongside ours, and browsers block
  // all of it until a gesture unlocks playback. startAudio() is the documented
  // way to do that — without it the track arrives and stays silent.
  function unlockAudio() {
    if (!room || typeof room.startAudio !== 'function') return;
    return room.startAudio()
      .then(function () { if (tapWrap) tapWrap.hidden = true; })
      .catch(function () { if (tapWrap) tapWrap.hidden = false; });
  }

  // Some agents won't begin until they see an inbound audio track. This gives
  // them one that carries digital silence — synthesised in the page, so no
  // microphone is opened and no permission is ever requested. The oscillator
  // runs through a gain of zero: the graph stays alive, the samples are all
  // zero, and there is nothing for speech detection to latch onto.
  function publishSilence(LK) {
    try {
      var Ctx = window.AudioContext || window.webkitAudioContext;
      if (!Ctx || !room) return;
      audioCtx = new Ctx();
      // Started from the child's own tap, so this is allowed to resume.
      if (audioCtx.state === 'suspended') audioCtx.resume().catch(function () {});
      var osc  = audioCtx.createOscillator();
      var gain = audioCtx.createGain();
      var dest = audioCtx.createMediaStreamDestination();
      gain.gain.value = 0;
      osc.connect(gain);
      gain.connect(dest);
      osc.start();
      var mst = dest.stream.getAudioTracks()[0];
      if (!mst) return;
      return room.localParticipant.publishTrack(new LK.LocalAudioTrack(mst))
        .catch(function () { /* she can still tell it unheard */ });
    } catch (e) {
      // Never let the fallback be the reason there's no story.
    }
  }

  function connectRoom() {
    if (!window.LivekitClient || !lkToken || !lkUrl) {
      // No client, no credentials — she can't speak. Say so in her voice.
      toAsleep('unfinished');
      return Promise.resolve();
    }
    var LK = window.LivekitClient;
    room = new LK.Room({ adaptiveStream: true, dynacast: true });

    room.on(LK.RoomEvent.TrackSubscribed, function (track) {
      if (track.kind === LK.Track.Kind.Audio) {
        attachHerVoice(track);
        unlockAudio();
      }
    });

    // The browser tells us when it has blocked, or released, playback.
    room.on(LK.RoomEvent.AudioPlaybackStatusChanged, function () {
      if (tapWrap) tapWrap.hidden = !!room.canPlaybackAudio;
    });
    // The agent leaving, or the room closing, is the story ending — this is
    // the signal we never had before, and it beats guessing from a timer.
    room.on(LK.RoomEvent.ParticipantDisconnected, function () { storyStopped(); });
    room.on(LK.RoomEvent.Disconnected, function () { storyStopped(); });

    return room.connect(lkUrl, lkToken)
      .then(function () {
        // Subscribing to her voice needs no microphone. Publishing one would
        // raise a permission prompt for a child who only listens — and would
        // feed whatever the room happens to say into the story.
        // Unlock playback while the tap that started the story is still
        // fresh — waiting until the track arrives can be a beat too late.
        unlockAudio();
        if (childCanSpeak) {
          return room.localParticipant.setMicrophoneEnabled(true)
            .catch(function () { /* listening-only is still a bedtime story */ });
        }
        if (silentTrack) return publishSilence(LK);
      })
      .catch(function () { toAsleep('unfinished'); });
  }

  /* ── live captions: real events instead of a blind countdown ───────── */

  function openCaptions() {
    if (!captionsUrl || !window.WebSocket) return;
    try {
      captionSocket = new WebSocket(captionsUrl);
    } catch (e) {
      return;
    }
    captionSocket.onmessage = function (ev) {
      var msg;
      try { msg = JSON.parse(ev.data); } catch (e) { return; }

      if (msg.type === 'call_ended') { storyStopped(); return; }

      if (msg.type === 'agent_thinking' && wobble) {
        wobble.hidden = false;
        setTimeout(function () { if (wobble) wobble.hidden = true; }, 2500);
        return;
      }

      // Read-along: show only her finished lines, never the child's.
      if (msg.type === 'transcript' && msg.segment) {
        var seg = msg.segment;
        if (seg.speaker === 'agent' && seg.text) {
          spokeAt = Date.now();   // she's still going
          // Her closing line is how we know the tale was actually told —
          // not cut off by the token ceiling or the duration cap.
          if (endNeedle && bare(seg.text).indexOf(endNeedle) !== -1) {
            saidGoodnight = true;
          }
          if (caption && seg.is_final) {
            caption.textContent = '“' + seg.text + '”';
            caption.hidden = false;
          }
        }
      }
    };
  }

  openBtn.addEventListener('click', function () {
    // Connect while the settling beats play, so by the time the lamp screen
    // appears she is already in the room and clearing her throat.
    connectRoom();
    openCaptions();
    startSettling();
  });

  if (endBtn) endBtn.addEventListener('click', toGoodnight);

  /* ── trouble: a wobble first, then she's dozed off ─────────────────── */

  // Two free stories is all anyone gets, so a session that broke must not
  // spend one. Ask the server for the credit back; the copy on screen only
  // promises it once the server has agreed.
  function reportOutcome(outcome) {
    if (!sessionId) return;
    var body = new FormData();
    body.append('session_id', sessionId);
    body.append('outcome', outcome);
    return fetch('/story-outcome', { method: 'POST', body: body, credentials: 'same-origin' });
  }

  // She never says "the model ran out of tokens". She dozed off.
  function toAsleep(outcome) {
    if (ended) return;
    ended = true;
    stopTimers();
    leaveRoom();
    if (asleep) {
      var p = reportOutcome(outcome || 'reported');
      // The screen promises the credit back. Only keep that promise once the
      // server has actually agreed to it.
      if (p) {
        p.then(function (r) { return r.json(); })
         .then(function (d) {
           if (refundNote && d && d.ok && !d.refunded) {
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
      show(asleep, 'night');
    } else {
      show(goodnight, 'night night-warm');
    }
  }

  // Someone who says it's broken means it. Take them straight to the fix —
  // the wobble is for blips we detect ourselves (agent_thinking), not for
  // swallowing a deliberate click.
  if (troubleBtn) troubleBtn.addEventListener('click', function () { toAsleep('reported'); });

  if (sleepBtn) sleepBtn.addEventListener('click', toGoodnight);

  if (tapBtn) {
    tapBtn.addEventListener('click', function () {
      // A real gesture — the strongest chance the browser will allow sound.
      unlockAudio();
      if (audio) audio.play().catch(function () {});
      if (tapWrap) tapWrap.hidden = true;
    });
  }

  // A closed tab should end the session, not leave her talking to an empty
  // room while the meter runs.
  window.addEventListener('pagehide', leaveRoom);
})();
