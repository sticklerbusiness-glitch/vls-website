// Reels spielen nur, solange sie zu sehen sind. Bei reduzierter Bewegung bleibt das Standbild.
(function(){
  var still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  var vids = [].slice.call(document.querySelectorAll('video[data-src]'));
  if (!('IntersectionObserver' in window)) { vids.forEach(function(v){ v.src = v.dataset.src; }); return; }
  var io = new IntersectionObserver(function(entries){
    entries.forEach(function(e){
      var v = e.target;
      if (e.isIntersecting) {
        if (!v.src) v.src = v.dataset.src;
        if (!still) { var p = v.play(); if (p && p.catch) p.catch(function(){}); }
      } else if (!v.paused) v.pause();
    });
  }, { rootMargin: '120px' });
  vids.forEach(function(v){ io.observe(v); });
})();
