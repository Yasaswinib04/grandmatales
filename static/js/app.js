(function () {
  var card = document.getElementById('storyReady');
  if (!card) return;
  var btn = document.getElementById('openStoryBtn');
  var settling = document.getElementById('settlingState');
  var after = document.getElementById('afterState');
  if (!btn || !settling || !after) return;

  btn.addEventListener('click', function () {
    // Native <a target="_blank"> opens the tab from the user gesture,
    // so we don't fight popup blockers. We just swap the visible state.
    setTimeout(function () {
      settling.hidden = true;
      after.hidden = false;
      window.scrollTo({ top: 0, behavior: 'smooth' });
    }, 250);
  });
})();
