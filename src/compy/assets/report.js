// ── Char-level diff for drawer ────────────────────────────────────────────
function escHtml(s) {
  return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
}
function charDiffHtml(a, b) {
  if (a === b) return escHtml(a);
  var n = a.length, m = b.length;
  if (n * m > 80000) { return '<mark class="char-diff">' + escHtml(a) + '</mark>'; }
  var dp = new Int32Array((n+1)*(m+1));
  for (var i = n-1; i >= 0; i--)
    for (var j = m-1; j >= 0; j--)
      dp[i*(m+1)+j] = a[i]===b[j] ? dp[(i+1)*(m+1)+(j+1)]+1
                                   : Math.max(dp[(i+1)*(m+1)+j], dp[i*(m+1)+(j+1)]);
  var html='', inMark=false, ci=0, cj=0;
  while (ci < n || cj < m) {
    if (ci<n && cj<m && a[ci]===b[cj]) {
      if (inMark) { html+='</mark>'; inMark=false; }
      html+=escHtml(a[ci]); ci++; cj++;
    } else if (cj>=m || (ci<n && dp[(ci+1)*(m+1)+cj]>=dp[ci*(m+1)+(cj+1)])) {
      if (!inMark) { html+='<mark class="char-diff">'; inMark=true; }
      html+=escHtml(a[ci]); ci++;
    } else { cj++; }
  }
  if (inMark) html+='</mark>';
  return html;
}

// ── Diff block navigation ─────────────────────────────────────────────────
var allRows = Array.from(document.querySelectorAll('tbody tr'));
var diffBlocks = [], blockStart = -1;
allRows.forEach(function(tr, i) {
  var d = !tr.classList.contains('row-same');
  if (d && blockStart===-1) blockStart=i;
  if (!d && blockStart!==-1) { diffBlocks.push([blockStart,i-1]); blockStart=-1; }
});
if (blockStart!==-1) diffBlocks.push([blockStart,allRows.length-1]);
var currentBlock = -1;

function navigateDiff(dir) {
  if (!diffBlocks.length) return;
  currentBlock = Math.max(0, Math.min(diffBlocks.length-1, currentBlock+dir));
  var tr = allRows[diffBlocks[currentBlock][0]];
  tr.scrollIntoView({behavior:'smooth', block:'center'});
  tr.classList.remove('nav-highlight'); void tr.offsetWidth; tr.classList.add('nav-highlight');
  setTimeout(function(){ tr.classList.remove('nav-highlight'); }, 1100);
  updateNav();
}
function updateNav() {
  document.getElementById('btn-prev').disabled = currentBlock<=0;
  document.getElementById('btn-next').disabled = currentBlock>=diffBlocks.length-1;
  document.getElementById('diff-counter').textContent =
    diffBlocks.length ? (Math.max(currentBlock,0)+1)+' / '+diffBlocks.length : '0 / 0';
}
document.getElementById('btn-prev').addEventListener('click', function(){ navigateDiff(-1); });
document.getElementById('btn-next').addEventListener('click', function(){ navigateDiff(1); });

// ── Stats ─────────────────────────────────────────────────────────────────
var nSame=0, nDiff=0, nIns=0;
allRows.forEach(function(tr){
  if (tr.classList.contains('row-same'))        nSame++;
  else if (tr.classList.contains('row-diff'))   nDiff++;
  else if (tr.classList.contains('row-insert')) nIns++;
});
document.getElementById('st-same').textContent = nSame;
document.getElementById('st-diff').textContent = nDiff;
document.getElementById('st-ins').textContent  = nIns;
document.getElementById('diff-counter').textContent = '0 / '+diffBlocks.length;
if (diffBlocks.length) document.getElementById('btn-next').disabled = false;
updateNav();

// ── Hide identical lines ──────────────────────────────────────────────────
var hideIdentical = false;
document.getElementById('btn-hide-same').addEventListener('click', function(){
  hideIdentical = !hideIdentical;
  allRows.forEach(function(tr){
    if (tr.classList.contains('row-same')) tr.classList.toggle('hidden-same', hideIdentical);
  });
  this.classList.toggle('active', hideIdentical);
  this.textContent = hideIdentical ? 'Show All' : 'Hide Identical';
  buildRuler();
});

// ── Keyboard shortcuts ────────────────────────────────────────────────────
document.addEventListener('keydown', function(e){
  if (e.key==='F7') { e.preventDefault(); navigateDiff(e.shiftKey ? -1 : 1); }
});

// ── Overview ruler ────────────────────────────────────────────────────────
var rulerEl = document.getElementById('ruler');
var canvas  = document.getElementById('ruler-canvas');
var rulerVp = document.getElementById('ruler-vp');

function buildRuler() {
  var h = rulerEl.clientHeight;
  canvas.height=h; canvas.style.height=h+'px';
  var ctx=canvas.getContext('2d');
  ctx.clearRect(0,0,15,h);
  var vis=allRows.filter(function(tr){ return !tr.classList.contains('hidden-same'); });
  var n=vis.length; if (!n) return;
  vis.forEach(function(tr,i){
    var y=Math.floor(i/n*h), dy=Math.max(2,Math.ceil(h/n));
    ctx.fillStyle = tr.classList.contains('row-same') ? '#1c3a1c'
                  : tr.classList.contains('row-insert') ? '#1a2a50' : '#8a5010';
    ctx.fillRect(0,y,15,dy);
  });
}
function updateRulerViewport() {
  var sH=Math.max(1,document.documentElement.scrollHeight);
  var cH=document.documentElement.clientHeight, sY=window.scrollY, h=rulerEl.clientHeight;
  rulerVp.style.top    = sY/sH*h+'px';
  rulerVp.style.height = Math.max(4,cH/sH*h)+'px';
}
rulerEl.addEventListener('click', function(e){
  var vis=allRows.filter(function(tr){ return !tr.classList.contains('hidden-same'); });
  var idx=Math.floor(e.offsetY/rulerEl.clientHeight*vis.length);
  if (vis[idx]) vis[idx].scrollIntoView({behavior:'smooth',block:'center'});
});
window.addEventListener('scroll', updateRulerViewport, {passive:true});
window.addEventListener('resize', function(){ buildRuler(); updateRulerViewport(); });
buildRuler(); updateRulerViewport();

// ── Drawer ────────────────────────────────────────────────────────────────
function openDrawer(project) {
  var lines=PROJECT_LINES[project], meta=PROJECT_META[project];
  document.getElementById('drawer-title').textContent = project;
  var parts=[];
  if (meta.size!=null)  parts.push('<span><span class="mk">Size:</span> '+Number(meta.size).toLocaleString()+' B</span>');
  if (meta.modified)    parts.push('<span><span class="mk">Modified:</span> '+meta.modified+'</span>');
  if (meta.hash)        parts.push('<span><span class="mk">Hash:</span> '+meta.hash+'</span>');
  if (meta.path)        parts.push('<span title="'+escHtml(meta.path)+'" style="max-width:34vw;overflow:hidden;text-overflow:ellipsis"><span class="mk">Path:</span> '+escHtml(meta.path)+'</span>');
  document.getElementById('drawer-meta').innerHTML = parts.join('');
  var body=document.getElementById('drawer-body');
  body.innerHTML='';
  if (!lines||!lines.length) {
    body.innerHTML='<div class="drawer-empty">No content available.</div>';
  } else {
    var frag=document.createDocumentFragment();
    lines.forEach(function(line,i){
      var el=document.createElement('div');
      el.className='file-line '+line.r+' '+line.c;
      var lno=document.createElement('span'); lno.className='file-lineno'; lno.textContent=i+1;
      var txt=document.createElement('span'); txt.className='file-content';
      if (line.t===null) { txt.textContent=''; }
      else if (line.c==='cell-outlier'&&line.m!=null) { txt.innerHTML=charDiffHtml(line.t,line.m); }
      else { txt.textContent=line.t; }
      el.appendChild(lno); el.appendChild(txt); frag.appendChild(el);
    });
    body.appendChild(frag);
  }
  document.getElementById('drawer').classList.add('open');
  document.getElementById('backdrop').classList.add('visible');
  body.scrollTop=0;
}
function closeDrawer() {
  document.getElementById('drawer').classList.remove('open');
  document.getElementById('backdrop').classList.remove('visible');
}
document.getElementById('backdrop').addEventListener('click', closeDrawer);
document.getElementById('drawer-close').addEventListener('click', closeDrawer);
document.addEventListener('keydown', function(e){ if (e.key==='Escape') closeDrawer(); });
document.querySelectorAll('th.col-header').forEach(function(th){
  th.addEventListener('click', function(){ openDrawer(th.dataset.project); });
});
