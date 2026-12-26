/* sotnscene.js - the launcher's backdrop: the title screen's carved rock, as the game draws it, made from the player's disc by
   sotnart.js (nothing shipped). It fills the page behind every menu page, keeping the picture's shape (cropped, never stretched) and
   its pixels square. Same calls as Xenogears Dual's scene.js: SScene.relayout() when the launcher is drawn, sceneSleep() and
   sceneWake() from MainActivity. Before a disc has been read there is no backdrop and the pages keep their own dark blue. */
(function(){
  var el = null;
  function put(){
    if (!window.ART || !ART.back) return;
    if (!el) {
      el = document.createElement('div'); el.id = 'sotnback';
      el.style.cssText = 'position:fixed;inset:0;z-index:0;background:#000 center/cover no-repeat;image-rendering:pixelated';   /* first in <body>: the screens (positioned, later) draw over it */
      document.body.insertBefore(el, document.body.firstChild);
    }
    el.style.backgroundImage = 'url(' + ART.back + ')';
    document.documentElement.classList.add('sscene');
  }
  window.SScene = { relayout: put, refresh: put };
  window.sceneSleep = function(){};
  window.sceneWake = function(){ put(); };
  put();
})();
