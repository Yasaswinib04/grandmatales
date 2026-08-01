/* Audio diagnostics.
 *
 * Runs the exact same path the story screen uses, but narrates every step on
 * screen instead of behind a lamplight. The first red line is the fault.
 */
(function () {
  'use strict';

  var root = document.getElementById('audioCheck');
  if (!root) return;

  var dump = document.getElementById('dump');
  var verdict = document.getElementById('verdict');
  var verdictText = document.getElementById('verdictText');
  var unlockBtn = document.getElementById('unlockBtn');

  var lkToken = root.getAttribute('data-lk-token');
  var lkUrl = root.getAttribute('data-lk-url');
  var silentTrack = root.getAttribute('data-silent-track') === '1';

  var notes = [];
  function note(msg) {
    notes.push(msg);
    if (dump) dump.textContent = notes.join('\n');
  }

  function mark(step, ok, detail) {
    var li = document.querySelector('[data-step="' + step + '"]');
    if (li) {
      li.classList.remove('check-ok', 'check-bad');
      li.classList.add(ok ? 'check-ok' : 'check-bad');
      if (detail) li.setAttribute('data-detail', detail);
    }
    note((ok ? 'OK   ' : 'FAIL ') + step + (detail ? ' — ' + detail : ''));
  }

  function say(text) {
    if (verdictText) verdictText.textContent = text;
    if (verdict) verdict.hidden = false;
  }

  var audio = document.createElement('audio');
  audio.autoplay = true;
  audio.setAttribute('playsinline', '');
  document.body.appendChild(audio);

  var room = null;

  function run() {
    var LK = window.LivekitClient;
    mark('lib', !!LK, LK ? 'v' + (LK.version || '?') : 'window.LivekitClient missing');
    if (!LK) return say('The LiveKit script did not load. Everything else is blocked by that.');

    var haveCreds = !!(lkToken && lkUrl);
    mark('creds', haveCreds, haveCreds ? lkUrl : 'no token or server url from Vaani');
    if (!haveCreds) return say('Vaani did not return connection details. That is a server-side problem, not audio.');

    room = new LK.Room();

    room.on(LK.RoomEvent.ParticipantConnected, function (p) {
      mark('agent', true, p.identity || 'joined');
    });

    room.on(LK.RoomEvent.TrackSubscribed, function (track, pub, participant) {
      if (track.kind !== LK.Track.Kind.Audio) return;
      mark('track', true, 'from ' + (participant && participant.identity));
      track.attach(audio);
      audio.play().then(function () {
        mark('playback', true, 'autoplay allowed');
      }).catch(function (e) {
        mark('playback', false, e.name + ' — tap the button below');
        say('The browser blocked playback until you tap. Tap the button, then watch the last two lines.');
      });
      watchForSound();
    });

    room.on(LK.RoomEvent.AudioPlaybackStatusChanged, function () {
      mark('playback', !!room.canPlaybackAudio,
           room.canPlaybackAudio ? 'allowed' : 'blocked by autoplay policy');
    });

    room.on(LK.RoomEvent.Disconnected, function (reason) {
      note('room disconnected: ' + reason);
    });

    room.connect(lkUrl, lkToken).then(function () {
      mark('connect', true, 'room ' + room.name);
      if (typeof room.startAudio === 'function') {
        room.startAudio().catch(function () {});
      }
      if (silentTrack) publishSilence(LK);

      // Give the agent a moment to arrive before calling it missing.
      setTimeout(function () {
        var others = room.remoteParticipants || room.participants;
        var count = others && (others.size !== undefined ? others.size : Object.keys(others).length);
        if (!count) {
          mark('agent', false, 'no one else joined within 12s');
          say('We reached the room but Nannamma never joined it. The agent was not dispatched — check the agent id and that the agent is published.');
        }
      }, 12000);
    }).catch(function (e) {
      mark('connect', false, e && (e.name + ': ' + e.message));
      say('Could not join the room. The token may be expired or the server url wrong.');
    });
  }

  function publishSilence(LK) {
    try {
      var Ctx = window.AudioContext || window.webkitAudioContext;
      var ctx = new Ctx();
      var osc = ctx.createOscillator();
      var gain = ctx.createGain();
      var dest = ctx.createMediaStreamDestination();
      gain.gain.value = 0;
      osc.connect(gain); gain.connect(dest); osc.start();
      var t = dest.stream.getAudioTracks()[0];
      if (t) {
        room.localParticipant.publishTrack(new LK.LocalAudioTrack(t));
        note('published a silent track (no microphone opened)');
      }
    } catch (e) {
      note('silent track failed: ' + e);
    }
  }

  // Playback can be "allowed" and still be silent. Measure the actual signal.
  function watchForSound() {
    try {
      var Ctx = window.AudioContext || window.webkitAudioContext;
      var ctx = new Ctx();
      var src = ctx.createMediaElementSource(audio);
      var analyser = ctx.createAnalyser();
      src.connect(analyser);
      analyser.connect(ctx.destination);   // keep it audible
      var buf = new Float32Array(analyser.fftSize);
      var peak = 0, checks = 0;
      var iv = setInterval(function () {
        analyser.getFloatTimeDomainData(buf);
        for (var i = 0; i < buf.length; i++) peak = Math.max(peak, Math.abs(buf[i]));
        if (++checks >= 25) {
          clearInterval(iv);
          var heard = peak > 0.001;
          mark('sound', heard, 'peak ' + peak.toFixed(4) +
               (heard ? '' : ' — track is connected but carrying silence'));
          say(heard
            ? 'Sound is reaching this browser. If you still hear nothing, check the device volume and that the tab is not muted.'
            : 'Her track is connected but completely silent. She is not speaking — an agent problem, not a browser one.');
        }
      }, 200);
    } catch (e) {
      note('signal probe unavailable: ' + e);
    }
  }

  if (unlockBtn) {
    unlockBtn.addEventListener('click', function () {
      if (room && typeof room.startAudio === 'function') room.startAudio().catch(function () {});
      audio.play().catch(function () {});
      note('manual unlock tapped');
    });
  }

  window.addEventListener('pagehide', function () {
    if (room) { try { room.disconnect(); } catch (e) {} }
  });

  run();
})();
