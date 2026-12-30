/* RetroAchievements' PlayStation hash (Xenogears Dual 0.49, Dual Playbook 13): rcheevos 12.3.0's rc_hash_psx
   (src/rhash/hash_disc.c) worked out here, in the menu page, because the set is asked for by it and only this page can read
   a .chd (link/chd.js). The app keeps the hash per disc file (MainActivity.raHashSet), so each file is read once.
   What rcheevos hashes: SYSTEM.CNF's BOOT file (or PSX.EXE), found in the disc's ISO 9660 directory as rcheevos finds it
   (rc_cd_find_file_sector: the root's sectors as the volume descriptor says, one sector of a subfolder, names compared
   without case), the MD5 of the file's name and then its bytes: as many as its PS-X EXE header says plus the 2048 of the
   header (the folder's size if it has no header), 64 MB at most. User data: 2048 bytes a sector, after a raw sector's 16
   (mode 1) or 24 (mode 2) bytes of header.
   RH.psx(reader(offset, length) -> Promise<Uint8Array>, size) -> Promise<32 hex digits>; throws an Error saying why.
   RH.id(reader, size) -> Promise<the disc's own ID, "SLUS00067">: the boot file's name, for the launcher's disc check (0.35, Koudelka Dual's).
   Runs in the app's WebView and under Node for tests/ra/rahash_test.js (checked there against rcheevos' own C). */
(function(G){
'use strict';
var RH={};

/* ---- MD5 (RFC 1321), fed in pieces ---- */
var K=new Int32Array(64),SH=[7,12,17,22,5,9,14,20,4,11,16,23,6,10,15,21];
for(var i=0;i<64;i++)K[i]=Math.floor(Math.abs(Math.sin(i+1))*4294967296)|0;
function MD5(){this.h=new Int32Array([0x67452301,0xefcdab89|0,0x98badcfe|0,0x10325476]);this.b=new Uint8Array(64);this.n=0;this.len=0;this.w=new Int32Array(16)}
MD5.prototype.block=function(p,o){
 var w=this.w,h=this.h,j,a=h[0],b=h[1],c=h[2],d=h[3],f,g,t,x,s;
 for(j=0;j<16;j++)w[j]=p[o+4*j]|p[o+4*j+1]<<8|p[o+4*j+2]<<16|p[o+4*j+3]<<24;
 for(j=0;j<64;j++){
  if(j<16){f=(b&c)|(~b&d);g=j}else if(j<32){f=(d&b)|(~d&c);g=(5*j+1)&15}else if(j<48){f=b^c^d;g=(3*j+5)&15}else{f=c^(b|~d);g=(7*j)&15}
  t=d;d=c;c=b;x=(a+f+K[j]+w[g])|0;s=SH[(j>>4)*4+(j&3)];b=(b+((x<<s)|(x>>>(32-s))))|0;a=t}
 h[0]=(h[0]+a)|0;h[1]=(h[1]+b)|0;h[2]=(h[2]+c)|0;h[3]=(h[3]+d)|0};
MD5.prototype.update=function(p){
 var i=0,n=p.length;this.len+=n;
 if(this.n){var k=Math.min(64-this.n,n);this.b.set(p.subarray(0,k),this.n);this.n+=k;i=k;if(this.n<64)return this;this.block(this.b,0);this.n=0}
 for(;i+64<=n;i+=64)this.block(p,i);
 if(i<n){this.b.set(p.subarray(i),0);this.n=n-i}
 return this};
MD5.prototype.hex=function(){
 var bits=this.len*8,pad=new Uint8Array((this.n<56?64:128)-this.n),e=pad.length-8,k,j,s='';
 pad[0]=0x80;
 for(k=0;k<4;k++){pad[e+k]=(bits%4294967296>>>(8*k))&255;pad[e+4+k]=(Math.floor(bits/4294967296)>>>(8*k))&255}
 this.update(pad);
 for(j=0;j<4;j++)for(k=0;k<4;k++)s+=((this.h[j]>>>(8*k))&255).toString(16).padStart(2,'0');
 return s};
RH.MD5=MD5;
RH.md5=function(bytes){return new MD5().update(bytes).hex()};
function ascii(b,o,n){var s='';for(var i=0;i<n&&o+i<b.length;i++)s+=String.fromCharCode(b[o+i]);return s}
function bytes(s){var u=new Uint8Array(s.length);for(var i=0;i<s.length;i++)u[i]=s.charCodeAt(i)&255;return u}
function u32(b,o){return (b[o]|b[o+1]<<8|b[o+2]<<16|b[o+3]<<24)>>>0}
function isspace(c){return c===' '||c==='\t'||c==='\n'||c==='\r'||c==='\v'||c==='\f'}
var MAX=64*1024*1024;

/* ---- sectors: a .chd (chd.js), a raw .bin / .img (2352 bytes a sector) or an .iso (2048). sec(n): a sector's user data; raw(n): all 2352
   bytes of it, or null from an .iso, which doesn't keep them ---- */
function user(s){var o=s[15]===1?16:24;return s.subarray(o,o+2048)}   /* raw sector: mode 1's or mode 2's user data */
RH.open=async function(reader,size){
 var head=await reader(0,16),d={};
 if(ascii(head,0,8)==='MComprHD'){
  var C=G.CHD||(typeof require!=='undefined'?require('./chd.js'):null);
  if(!C)throw new Error('No .chd reader.');
  var c=await C.open(reader);d.count=c.frames;d.raw=function(n){return c.sector(n)};
  d.sec=async function(n){return user(await c.sector(n))}}
 else{
  if(ascii(head,0,4)==='FILE')throw new Error('That looks like a .cue file. Pick the .bin file next to it.');
   if(size<100000)throw new Error('This file is too small to be a disc.');
  var sync=head[0]===0&&head[11]===0;for(var i=1;i<11;i++)if(head[i]!==0xFF)sync=false;
  if(sync&&size%2352===0){d.count=size/2352;d.raw=function(n){return reader(n*2352,2352)};d.sec=async function(n){return user(await d.raw(n))}}
  else if(size%2048===0){d.count=size/2048;d.raw=async function(){return null};d.sec=function(n){return reader(n*2048,2048)}}
  else throw new Error('This file is not a disc image (.bin, .iso or .chd).')}
 return d};

/* ---- the game's program: {exe: its name, at: {sector, size}, sec: a sector reader} ---- */
async function boot(reader,size){
 var d=await RH.open(reader,size);
 async function sec(n){if(n<0||n>=d.count)return null;var b=await d.sec(n);return b&&b.length>=2048?b:null}
 /* rc_cd_find_file_sector: {sector, size} of a file (or folder) by its path ("A\B.EXE"), or null */
 async function find(path){
  if(path.charAt(0)==='\\')path=path.slice(1);
  var slash=path.lastIndexOf('\\'),name=path,sector,num=0;
  if(slash>=0){var dir=await find(path.slice(0,slash));if(!dir)return null;sector=dir.sector;name=path.slice(slash+1)}
  else{var pvd=await sec(16);if(!pvd)return null;sector=pvd[158]|pvd[159]<<8|pvd[160]<<16;var lbs=pvd[128]|pvd[129]<<8;
   num=lbs?Math.floor(u32(pvd,166)/lbs):1}
  var b=await sec(sector),p=0,L=name.length,up=name.toUpperCase();
  if(!b)return null;
  for(;;){
   if(p>=2048||!b[p]){if(num>1){num--;b=await sec(++sector);if(b){p=0;continue}}return null}
   if((b[p+32]===L||b[p+33+L]===0x3B)&&ascii(b,p+33,L).toUpperCase()===up)
    return {sector:b[p+2]|b[p+3]<<8|b[p+4]<<16,size:u32(b,p+10)};
   p+=b[p]}}
 /* SYSTEM.CNF's BOOT line, as rc_hash_find_playstation_executable reads it */
 var exe='',at=null,cnf=await find('SYSTEM.CNF');
 if(cnf){
  var cb=await sec(cnf.sector),t='',q;
  for(var i=0;cb&&i<2047&&cb[i];i++)t+=String.fromCharCode(cb[i]);
  for(var p=0;p<t.length;p++){
   if(t.substr(p,4)==='BOOT'){
    q=p+4;while(q<t.length&&isspace(t[q]))q++;
    if(t[q]==='='){
     q++;while(q<t.length&&isspace(t[q]))q++;
     if(t.substr(q,6)==='cdrom:')q+=6;
     while(t[q]==='\\')q++;
     var st=q;while(q<t.length&&!isspace(t[q])&&t[q]!==';')q++;
     exe=t.slice(st,q).slice(0,63);
     at=await find(exe);
     break}}
   while(p<t.length&&t[p]!=='\n')p++}}
 if(!at){at=await find('PSX.EXE');if(at)exe='PSX.EXE'}
 if(!at)throw new Error('Could not find the game\'s boot file on this disc.');
 return {exe:exe,at:at,sec:sec}}
RH.id=async function(reader,size){return (await boot(reader,size)).exe.replace(/^.*\\/,'').replace(/[^A-Za-z0-9]/g,'').toUpperCase()};

/* ---- the hash ---- */
RH.psx=async function(reader,size){
 var k=await boot(reader,size),exe=k.exe,at=k.at,sec=k.sec;
 var b=await sec(at.sector);
 if(!b)throw new Error('Could not read the game\'s boot file.');
 var n=at.size;
 if(ascii(b,0,7)==='PS-X EX')n=u32(b,28)+2048;   /* the header's size leaves the header out */
 if(n>MAX)n=MAX;
 var md5=new MD5().update(bytes(exe)),s=at.sector;
 for(;;){md5.update(b.subarray(0,Math.min(n,2048)));if(n<=2048)break;n-=2048;b=await sec(++s);if(!b)break}
 return md5.hex()};

G.RH=RH;
if(typeof module!=='undefined')module.exports=RH;
})(typeof window!=='undefined'?window:globalThis);
