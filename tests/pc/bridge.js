// tests/pc: put into each of the app's pages by fake/Wire.java, before the page's own scripts, when it runs in a frame of the window (front.html)
(function(){
 var W=%WEB%,J=%JAVA%,D=Math.fround(%DENSITY%),H=%HOME%[0],T=performance.timeOrigin+performance.now();
 // the device's density, to the last bit of its 32: 2.30625 for 2.3062500953674316 is enough to move letters by a dot
 Object.defineProperty(window,'devicePixelRatio',{configurable:true,get:function(){return D}});
 // a WebView's scroll bars lie over the page and take no room; a PC's browser would push the page aside for them
 document.head.appendChild(document.createElement('style')).textContent='::-webkit-scrollbar{display:none}';
 // the app's Java objects; a call waits for its answer, as in a WebView
 function call(i,m,a){var x=new XMLHttpRequest();x.open('POST','/js/'+W+'/'+i+'/'+m,false);x.send(JSON.stringify(a,function(k,v){return v===undefined?{undefined:1}:v}));
  if(x.status!==200)throw new Error(i+'.'+m+': '+x.responseText);var r=JSON.parse(x.responseText);return r.u?undefined:r.v}
 Object.keys(J).forEach(function(i){var o={};J[i].forEach(function(m){o[m]=function(){return call(i,m,[].slice.call(arguments))}});window[i]=o});
 // what the app runs in the page
 function next(){fetch('/ev/'+W+'?'+T).then(function(r){return r.text().then(function(t){return[r.status,t]})}).then(function(q){if(q[0]!==200||q[1]==='null')return;
  JSON.parse(q[1]).forEach(function(s){try{(0,eval)(s)}catch(e){setTimeout(function(){throw e})}});next()}).catch(function(){setTimeout(next,300)})}
 next();
 // the phone's own files, by the way that leads to them here
 function there(u){return /^file:\/\/\//.test(u||'')&&decodeURI(u).indexOf('file://'+H+'/')===0?'/home/'+encodeURI(decodeURI(u).slice(8+H.length)):null}
 new MutationObserver(function(l){l.forEach(function(m){(m.type==='attributes'?[m.target]:[].slice.call(m.addedNodes)).forEach(function(n){if(!n.querySelectorAll)return;
  [n].concat([].slice.call(n.querySelectorAll('img'))).forEach(function(e){var u=e.tagName==='IMG'&&there(e.getAttribute('src'));if(u)e.src=u})})})}).observe(document,{childList:true,subtree:true,attributes:true,attributeFilter:['src']});
 // keys belong to the app, wherever the mouse was last
 ['keydown','keyup'].forEach(function(t){window.addEventListener(t,function(e){if(!/^(INPUT|TEXTAREA)$/.test((e.target||{}).tagName||'')&&parent.rigKey&&parent.rigKey(e)){e.preventDefault();e.stopImmediatePropagation()}},true)});
 var on=false;['pointerdown','pointermove','pointerup','pointercancel'].forEach(function(t){window.addEventListener(t,function(e){if(t==='pointerdown')on=true;else if(!on)return;if(t==='pointerup'||t==='pointercancel')on=false;
  parent.rigFinger&&parent.rigFinger(W,{pointerdown:'down',pointermove:'move',pointerup:'up',pointercancel:'cancel'}[t],e.clientX,e.clientY)},true)});
 window.addEventListener('error',function(e){parent.rigError&&parent.rigError('page '+W+': '+e.message+' ('+String(e.filename).replace(/.*\//,'')+':'+e.lineno+')')});
})();
