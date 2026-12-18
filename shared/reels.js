// Reels laden erst nach dem Rest der Seite und spielen nur, solange sie zu sehen sind.
// Bis dahin zeigt jedes Handy sein scharfes Standbild. Bei reduzierter Bewegung oder Datensparmodus bleibt es beim Standbild.
(function(){
  var still = matchMedia('(prefers-reduced-motion: reduce)').matches ||
              (navigator.connection && navigator.connection.saveData);
  var vids = [].slice.call(document.querySelectorAll('video[data-src]'));
  if (still || !vids.length) return;
  function start(){
    if (!('IntersectionObserver' in window)) { vids.forEach(function(v){ v.src = v.dataset.src; }); return; }
    var io = new IntersectionObserver(function(entries){
      entries.forEach(function(e){
        var v = e.target;
        if (e.isIntersecting) {
          if (!v.src) v.src = v.dataset.src;
          var p = v.play(); if (p && p.catch) p.catch(function(){});
        } else if (!v.paused) v.pause();
      });
    }, { rootMargin: '200px' });
    vids.forEach(function(v){ io.observe(v); });
  }
  if (document.readyState === 'complete') start(); else addEventListener('load', start);
})();
