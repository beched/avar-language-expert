// Headless smoke test: shim a DOM, run the app + exercises in one scope.
const fs = require('fs');
const path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'index.html'), 'utf8');
const appdata = html.match(/<script id="appdata"[^>]*>([\s\S]*?)<\/script>/)[1];
const main = html.match(/<script>([\s\S]*?)<\/script>\s*<\/body>/)[1];

function mkEl(id) {
  return {
    id, _html: '', style: {}, dataset: {}, textContent: '', value: '', firstChild: null,
    classList: { add(){}, remove(){}, toggle(){}, contains(){return false;} },
    get innerHTML(){return this._html;}, set innerHTML(v){this._html=String(v);},
    appendChild(){}, insertBefore(){}, addEventListener(){}, removeAttribute(){},
    setAttribute(){}, focus(){}, remove(){}, querySelectorAll(){return withForEach([]);},
    querySelector(){return mkEl('q');}, onclick:null,
  };
}
function withForEach(a){ a.forEach = Array.prototype.forEach.bind(a); return a; }
const store = {};
const doc = {
  getElementById: id => id === 'appdata' ? { textContent: appdata } : mkEl(id),
  querySelectorAll: () => withForEach([mkEl('a'), mkEl('b')]),
  querySelector: () => mkEl('q'),
  createElement: () => mkEl('c'),
  body: { classList: { add(){}, remove(){}, toggle(){}, contains(){return false;} }, appendChild(){}, insertBefore(){}, firstChild:null },
};
global.document = doc;
global.window = global;
global.scrollTo = () => {};
global.localStorage = { getItem: k => store[k] || null, setItem: (k,v)=>store[k]=v, removeItem: k=>delete store[k] };
global.navigator = { serviceWorker: { register: () => Promise.resolve() }, userAgent: 'node-test', platform: 'test', maxTouchPoints: 0, standalone: false };
global.addEventListener = () => {};
global.matchMedia = () => ({ matches: false });
global.Audio = class { play(){return Promise.resolve();} pause(){} };
global.confirm = () => false; global.alert = () => {};
global.location = { reload(){} };
global.__errors = [];
global.__T = (label, fn) => { try { fn(); } catch (e) { global.__errors.push(label + ': ' + e.message); } };

const exercise = `
;(function(){
  var T = globalThis.__T;
  ['home','lessons','drill','cards','ref'].forEach(t => T('go '+t, () => go(t)));
  DATA.lessons.forEach(l => T('openLesson '+l.id, () => openLesson(l.id)));
  DATA.lessons.forEach(l => T('exercises '+l.id, () => {
    Object.keys(EXS).forEach(k => delete EXS[k]); openLesson(l.id);
    Object.keys(EXS).forEach(eid => { const x = EXS[eid];
      if (x.t === 'build') {            // pick the right tiles in order -> must be judged correct
        const used = new Set(); x.picked = tokens(x.ans).map(t => { const k = x.pool.findIndex((p, i) => !used.has(i) && p === t);
          if (k < 0) throw new Error('tile missing: ' + t + ' in ' + x.ans); used.add(k); return k; });
        if (normPhrase(x.picked.map(k => x.pool[k]).join(' ')) !== normPhrase(x.ans)) throw new Error('build mismatch ' + x.ans);
        buildCheck(eid); if (!x.done) throw new Error('build not done');
      } else if (x.t === 'type') {
        if (!normPhrase(x.ans)) throw new Error('empty type answer');
        if (normPhrase(x.ans.replace(/Ӏ/g, 'I')) !== normPhrase(x.ans)) throw new Error('palochka variant not accepted: ' + x.ans);
      } else if (x.t === 'match') {
        x.pairs.forEach((p, k) => { matchTap(eid, 'l', k); matchTap(eid, 'r', k); });
        if (!x.done || x.miss) throw new Error('match failed ' + JSON.stringify(x.pairs));
      }
    });
  }));
  Object.keys(GEN).forEach(g => T('GEN.'+g, () => {
    for (var i=0;i<50;i++){ var r = g==='vocab'?GEN.vocab(allVocab()):GEN[g]();
      if(!r || r.av==null || r.ru==null) throw new Error('bad result '+JSON.stringify(r)); }
  }));
  DATA.lessons.filter(l=>l.drill).forEach(l => T('drill '+l.id, () => {
    drillMount('main', l.drill, 'L:'+l.id, l.t);
    for(var i=0;i<10;i++){ drillShow('main'); drillGrade('main', Math.random()<0.5?1:0); }
    drillMode('main', true); drillCheck('main'); drillNew('main'); drillMode('main', false);
  }));
  T('translit', () => { ['гӀеч','кӀудияб','цӀар','дун вачӀана'].forEach(w=>{ if(typeof translit(w)!=='string') throw new Error('translit'); }); });
  T('streak/day', () => { recDay(); if(typeof streak()!=='number') throw new Error('streak'); });
  T('onboard', () => { maybeOnboard(); pickGender('f'); pickGender('m'); });
  T('pron', () => { if(!pron('гӀеч').includes('ipa')) throw new Error('pron'); });
  T('cards', () => { renderCards(); buildDeck(); showCard(); flipCard(); gradeCard(1); gradeCard(0); gradeCard(2); });
  T('arab meaning filter', () => {
    ['=','≠',''].forEach(v => { arabSemSet(v); buildDeck();
      if(!deck.length) throw new Error('empty arab deck for '+v);
      if(v && deck.some(w=>w.sem!==v)) throw new Error('filter leak '+v);
      showCard(); flipCard(); });
    for(var i=0;i<50;i++){ if(GEN.arabsame().sem!=='=') throw new Error('arabsame leak'); }
    arabSemSet(''); arabTopSet(); buildDeck();
    if(!deck.length || deck.some(w=>!(w.arank<=1000))) throw new Error('top-1000 filter');
    arabTopSet();
    var all=(DATA.arab.bands||[]).flatMap(b=>b.words);
    if(!all.some(w=>w.cog&&w.cog.length)) throw new Error('no same-root links');
    cmSet('all');
  });
  ['alpha','phr','voc','gram'].forEach(rt => T('ref '+rt, () => { refTab=rt; renderRef(); }));
  T('vocSearch', () => { refTab='voc'; renderRef(); vocSearch(); });
  T('word lists', () => {
    cviewSet('list');
    ['all','arab:0','colors'].concat((DATA.freq||[]).map(L=>'freq:'+L.id)).forEach(m => { cmSet(m);
      if(!ROWS.lsres || !ROWS.lsres.list.length) throw new Error('empty list '+m); });
    cmSet('arab:0'); arabSemSet('≠'); if(ROWS.lsres.list.some(w=>w.sem!=='≠')) throw new Error('list ignores sem filter');
    arabSemSet(''); toggleRow('lsres',0); if(!ROWS.lsres.open.has(0)) throw new Error('row did not open'); moreRows('lsres');
    // any palochka spelling finds the word, also through a synonym or a related form
    [['гIурччинаб','гӀурччинаб'],['г1урччинаб','гӀурччинаб'],['гьабсагIат','сагӀат'],['سَاعَة','сагӀат'],['ساعة','сагӀат'],['علم','гӀелму'],['عالم','гӀалим']].forEach(([q,av]) => {
      if(!wordFilter(everyWord(),q).some(w=>w.av===av)) throw new Error('search '+q+' misses '+av); });
    if(wordFilter(everyWord(),'зелёный')[0].av!=='гӀурччинаб') throw new Error('exact match not first');
    if(wordFilter(everyWord(),'кал').some(w=>w.av==='кӀал')) throw new Error('palochka dropped: кал finds кӀал');
    if(wordFilter(everyWord(),'ilm').length>20) throw new Error('Latin i/l stripped from transliteration search');
    // hand-picked synonyms from lexicon.py reach the theme cards and the all-words list
    var syn=w=>(w&&w.alts||[]).map(a=>typeof a==='string'?a:a.av);
    if(!syn(DATA.themes.find(t=>t.id==='time').words.find(w=>w.ru==='утро')).includes('рогьел')) throw new Error('theme lost hand-picked synonym');
    if(!syn(everyWord().find(w=>w.ru==='утро'&&w.av==='радал')).includes('рогьел')) throw new Error('all-words list lost synonyms');
    lsQ=''; cviewSet('cards'); cmSet('all');
  });
  T('toggles', () => { toggleIpa(); toggleGender(); toggleGender(); toggleIpa(); });
  T('finishLesson', () => finishLesson(DATA.lessons[0].id));
  T('drillJump', () => drillJump('L:'+DATA.lessons[1].id, DATA.lessons[1].t));
})();
`;

try { eval(main + exercise); }
catch (e) { console.error('BOOT/RUN ERROR:', e.message); process.exit(1); }

if (global.__errors.length) { console.error('RUNTIME ERRORS:\n' + global.__errors.join('\n')); process.exit(1); }
console.log('ALL OK — no runtime errors across views, generators, drills, cards, reference.');
