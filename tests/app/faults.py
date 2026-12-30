"""Do the tests of the file picker, the search, the wrong-disc guard and a card that goes out (all of them 0.35) notice when the app is broken? Each fault goes into a copy of the app of its own, never into the
source or the build copy, and the test that should notice is run on it: a group of app_test.py, one scene of a group (group/scene), or (page:) a group of tests/scripts/menu_pick_test.py.
  python3 tests/app/faults.py                all of them, four at a time: two to three minutes
  python3 tests/app/faults.py keep copy      only these kinds (keep copy place find guard said card), or faults by name (J5 P12)
First: bash tests/app/build.sh. It ends with 0 only when every fault was noticed. A line that a fault goes into has to be in the file exactly once, so a change there shows here.
What the emulator itself does with a piece of the disc that can't be read (core/ws/patch_core.py) isn't one of these: with a core from before 0.35 (RIG_CORE=...) `cardpull` and `cardpull2` fail."""
import os, shutil, signal, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app import OUT, PKG, ROOT  # noqa: E402
SDK, JAVAC = os.environ.get('RIG_ANDROID_JAR', '/usr/lib/android-sdk/platforms/android-23/android.jar'), '/usr/lib/jvm/java-17-openjdk-amd64/bin/javac'
J, PAGE = 'src/' + PKG.replace('.', '/') + '/', 'assets/menu/index.html'
PICK, MAIN, FIND, CARD = J + 'FilePick.java', J + 'MainActivity.java', J + 'DiscFinder.java', J + 'CardWatch.java'
CORE, SIG = 'jni/psxlink.c', 'jni/cardsig.c'
PART = 'if (f.getName().endsWith(PART) && f.isFile()) f.delete();'
FAULTS = [  # (name, kind, what is wrong then, the file, the line as it is, the line with the fault, who should notice)
    # what may be deleted
    ('J1', 'keep', 'a copy goes though the disc is chosen from it', PICK, 'for (String d : host.discs()) if (same(path, d)) return;', '', 'copykeep'),
    ('J2', 'keep', 'any file goes, not only what the last copy made', PICK, 'if (mine.remove(path)) new File(path).delete();', 'mine.remove(path); new File(path).delete();', 'copykeep'),
    ('J3', 'keep', 'copies from before the last one count as its own', PICK, 'synchronized (mine) { mine.clear(); }', '', 'copykeep'),
    ('J4', 'keep', 'the chosen disc is known only by its path as written', PICK, 'if (a.isEmpty() || b.isEmpty() || a.equals(b)) return a.equals(b);', 'if (true) return a.equals(b);', 'copykeep'),
    ('J6', 'keep', 'the start throws away whole files as well as halves', PICK, PART, 'if (f.getName().endsWith(".iso") && f.isFile() || f.getName().endsWith(PART)) f.delete();', 'copykeep'),
    ('J7', 'keep', 'halves of copies stay for good', PICK, PART, ';', 'copykeep'),
    ('P13', 'keep', 'a copy of another game stays', PAGE, 'if (p.copied && e) App.copyDrop(e.path); ', '', 'pickcopy page:copy'),
    # copying
    ('J20', 'copy', 'a copy that ended too soon counts as whole', PICK, 'if (t.size > 0 && part.length() != t.size) throw new IOException("it ended early");', '', 'pickcopy'),
    ('J21', 'copy', 'the free room is not looked at', PICK, 'if (t.size > 0 && room < t.size + (32 << 20))', 'if (false)', 'pickcopy'),
    ('J22', 'copy', 'a copy goes over another file of its name', PICK, 'for (int k = 2; to.exists(); k++)', 'for (int k = 2; k < 2; k++)', 'pickcopy'),
    # where a picked file is, and what it is
    ('J5', 'place', 'a path counts though the file there has another length', PICK, 'if (!f.isFile() || size > 0 && f.length() != size) return false;', 'if (!f.isFile()) return false;', 'pick'),
    ('J8', 'place', 'the pick is forgotten when Android makes the app anew', MAIN, 'b.putBoolean("picking", picking);', '', 'pickanew'),
    ('J19', 'place', 'the picker opens at the top of the storage, whatever was picked before', PICK, 'id == null ? "primary:" : id);', '"primary:");', 'pickplace'),
    ('J18', 'place', 'a BIOS of any length goes', MAIN, 'if (b == null || b.length != BIOS_SIZE) return false;', 'if (b == null) return false;', 'small'),
    ('J24', 'place', 'a BIOS of any content goes', MAIN, 'if (!(b[1] == 0 && b[2] == 8', 'if (false && !(b[1] == 0 && b[2] == 8', 'small'),
    ('J25', 'place', 'the picker is sent to a folder that is gone (Koudelka Dual 0.17)', PICK, 'if (dir.isDirectory()) return true;', 'if (true) return true;', 'pickplace'),
    ('J26', 'place', 'a pick through Downloads is remembered by its number, which says no place', PICK, 'if (!at.isEmpty()) prefs.edit().putString("pickAt" + DISC, DocPath.file(at)).apply();', '', 'pickplace'),
    # the search
    ('J9', 'find', 'the search leaves the cards out', MAIN, 'roots.addAll(FilePick.storages(MainActivity.this, files.where));', 'roots.add(Environment.getExternalStorageDirectory());', 'find'),
    ('J10', 'find', 'the search goes by names only', FIND, 'if (n < MIN_IMAGE) return -1;', 'if (n >= 0) return -1;', 'find'),
    ('J23', 'find', 'the search has no end on a big card', FIND, 'if (d != null && (dirs >= maxDirs || System.nanoTime() > until))', 'if (false)', 'findbig'),
    ('P14', 'find', 'a found disc is not asked for its own ID', PAGE, 'if (x.blind ? !e.named || ABROAD.test(e.name) : x.id !== DISC_ID)', 'if (false)', 'findmore'),
    ('P15', 'find', 'the search takes the place of a disc that is there', PAGE, 'if (best && (!ok() || got && best.less < got.less))', 'if (best)', 'page:search'),
    # the kinds of file this game's disc comes as
    ('J28', 'find', 'a .bin is chosen by itself, though a .cue beside it has it', FIND, 'for (String s : names) if (ext(s).equals(".cue") && DiscFile.lists(new File(dir, s), f)) return new File(dir, s);', '', 'findcue pickcue'),
    ('J29', 'find', "a .cue that leads to an .iso is chosen, which the emulator can't start", FIND, 'return ext(d.getName()).equals(".iso") ? d : f; }', 'return f; }', 'findiso'),
    ('J30', 'find', "an .iso is chosen though a .cue of its name leads to a .bin: the emulator can't start it", FIND, 'return to.equals(".bin") || to.equals(".img") ? own : f; }', 'return f; }', 'findiso'),
    ('P27', 'find', 'the search ends with an .iso, which has no music, though there is better', PAGE, 'if (got && !got.less) {', 'if (got) {', 'findiso'),
    ('P28', 'find', "it isn't said that an .iso has no music", PAGE, "return /\\.iso$/i.test(n) ? ' AN .ISO", "return /\\.isx$/i.test(n) ? ' AN .ISO", 'findiso page:search'),
    # the wrong-disc guard
    ('P12', 'guard', 'another game\'s disc is chosen', PAGE, 'if (!r.blind && r.id !== DISC_ID) return no(', 'if (false) return no(', 'pick page:guard'),
    ('P16', 'guard', 'a broken .chd passes for a kind that only the emulator can read', PAGE, '.* version [1-4]\\)|', '|', 'pick'),
    # what the page says, and where its pointer is (Koudelka Dual 0.17 had the first three)
    ('P17', 'said', 'a line about a pick is still there at the next visit to the page', PAGE, "if (id !== 's-discs' && cur() === 's-discs') discsLeft(); ", '', 'page:said'),
    ('P18', 'said', 'a line stays though the disc it is about has gone', PAGE, 'load(); saidCheck(); pickedCheck();', 'load(); pickedCheck();', 'page:said pickplace'),
    ('P19', 'said', 'the pointer stays on a row that has gone dim', PAGE, "to = here && cur() === 's-discs' ? discsAt(e) : e;", 'to = e;', 'page:said'),
    ('J27', 'said', 'back in the app, the page shows the disc as it was', MAIN, 'if (menuVisible) { menuJs("discsWake()"); menuJs("sceneWake()"); }', 'if (menuVisible) { menuJs("sceneWake()"); }', 'pickplace'),
    ('J31', 'said', "a whole sentence is gone after Android's short time, two seconds", MAIN, 's != null && s.length() > 40 ? Toast.LENGTH_LONG : Toast.LENGTH_SHORT;', 'Toast.LENGTH_SHORT;', 'permit cardmenu/launcher'),
    # a card that goes out, or comes in
    ('K1', 'card', 'the disc counts as there while its card is on its way out', MAIN, 'return !p.isEmpty() && !CardWatch.going(files.where, new File(p)) && new File(p).isFile(); }', 'return !p.isEmpty() && new File(p).isFile(); }', 'cardmenu/launcher'),
    ('K2', 'card', "Android's signal is caught and nothing is done", CARD, 'while (Native.cardAsked()) asked();', 'while (Native.cardAsked()) { }', 'cardout/paused'),
    ('K3', 'card', "Android's word that a card is going isn't heard", CARD, 'if (vs.isEmpty()) return;', 'if (true) return;', 'cardmenu/launcher'),
    ('K4', 'card', "the place isn't kept as the game is closed", MAIN, 'boolean kept = c.kept = saveOnLeave();', 'boolean kept = c.kept = true;', 'cardout/out_'),
    ('K5', 'card', "a place is said to be kept that wasn't", MAIN, 'boolean kept = c.kept = saveOnLeave();', 'boolean kept = c.kept = saveOnLeave() || true;', 'cardout2/short'),
    ('K6', 'card', 'a game is closed though its disc is elsewhere', MAIN, 'if (running && (held || driveGoes())) closeForCard();', 'if (running) closeForCard();', 'cardstay/other'),
    ('K7', 'card', "the pages' own file of the disc stays open", MAIN, 'private void closeReader() { new Thread(new Runnable() { public void run() { closeDisc1(); } }, "disc-close").start(); }', 'private void closeReader() { }', 'cardmenu/played'),
    ('K8', 'card', 'what the pages read stays open as the card goes', MAIN, 'public void closeFiles() { closeDisc1(); closePick(); for (int i = 0; i < raOpen.length; i++) raClose(i); }', 'public void closeFiles() { }', 'cardread/letters'),
    ('K9', 'card', 'an app that Android ends for a card counts as crashed', CARD, 'private static void mark() { said = true; CrashReport.step(CrashReport.CARD); }', 'private static void mark() { said = true; }', 'cardout/out_'),
    ('K10', 'card', "a signal that's about no card is kept back", CARD, 'Native.cardNot();', '', 'cardstay/nocard'),
    ('K11', 'card', 'a card that stays after all counts as going for good', CARD, '(in(s) ? past < STAYS : "ejecting".equals(s))', '(in(s) || "ejecting".equals(s))', 'cardstay/stays'),
    ('K12', 'card', "Android 6, which can't be asked, counts as having no card on its way", CARD, 'if (past < LONGEST && (m == null || (in(s)', 'if (past < LONGEST && (m != null && (in(s)', 'cardstay/six'),
    ('K13', 'card', "a card that's put in isn't looked through", MAIN, 'if (s == null || !s.also(top)) findDiscs(false);', '', 'cardmenu/found'),
    ('K14', 'card', 'the search goes on in a card on its way out', MAIN, 'if (s != null) for (File top : CardWatch.going(files.where)) s.leave(top);', '', 'cardread/search'),
    ('K15', 'card', 'a copy that broke off with its card is blamed on the file', CARD, 'if (leaving.containsKey(v) || m != null && !in(m.get(v))) return true;', '', 'cardread/copy'),
    ('K16', 'card', 'a word of a card with no folder in it is dropped', CARD, 'if (v == null) try {', 'if (false) try {', 'cardmenu/launcher'),
    ('N1', 'card', "the core keeps the disc's file open after a game", CORE, 'if (g_disk_have && g_disk.set_image_index && g_disk.get_num_images) g_disk.set_image_index(g_disk.get_num_images());', '', 'cardout/out_'),
    ('N2', 'card', "Android's signal ends the app, as it did 0.34", SIG, 'if (sigaction(SIGINT, &a, NULL))', 'if (0)', 'cardout/out_'),
    ('P20', 'card', "the pointer doesn't wait on CONTINUE for the card", PAGE, "const e = at && !tour.on ? document.querySelector('.screen.on [data-key=\"'+at+'\"]') : null; if (e) e.focus({preventScroll:true}); };", '};', 'page:card cardout/out_'),
    ('P21', 'card', "the menu's letters: a read that failed for the card counts as the disc's fault", PAGE, 'if (await discGone(0, d.path)) {', 'if (false) {', 'cardread/letters'),
    ('P22', 'card', "the disc's hash isn't read anew once the card is back", PAGE, 'if (await discGone(slot, path)) delete rh.done[key];', 'if (false) delete rh.done[key];', 'cardread/hashes'),
    ('P23', 'card', "FIND MY DISC looks though the disc is back", PAGE, "if (((S.discs||[])[0]||{}).ok) { pkSay(ALL_THERE); refresh(); return; }", '', 'page:card'),
    ('P24', 'card', "the page doesn't follow the card by itself", PAGE, "window.discsWake = function(){ if (cur() === 's-launch' || cur() === 's-discs') refresh(); };", 'window.discsWake = function(){};', 'page:card cardmenu/launcher'),
    ('P25', 'card', 'a disc is said to be found that went out again', PAGE, 'fd.on = false; load();', 'fd.on = false;', 'page:card'),
    ('P26', 'card', "by itself another copy takes the place of a disc whose card is out", PAGE, 'if (keep && stem(e.name) !== keep) continue;', '', 'page:card cardmenu/twice'),
]


def failed(cmd, env):
    """the first check that fails, and the test is ended there: on a broken app each later one may wait out its time. '' when all of them pass"""
    p = subprocess.Popen(['timeout', '240', 'python3', '-u'] + cmd, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace', start_new_session=True); last = ''
    try:
        for l in p.stdout:
            if l.startswith('FAIL '): return l[5:].strip()
            last = l.strip() or last
        return '' if p.wait() == 0 else last or 'it broke off'
    finally:
        try: os.killpg(p.pid, signal.SIGTERM)            # with the app and the browser it started
        except ProcessLookupError: pass
        p.stdout.close(); p.wait()
def run(f):
    """(noticed by every test that should, what to print)"""
    name, _, what, path, old, new, tests = f; d = '%s/%s' % (TMP, name); t0 = time.time(); os.makedirs(d + '/rig')
    subprocess.run(['cp', '-al', ROOT + '/app', d + '/app'], check=True); p = d + '/app/' + path      # links to the build copy's files, but for the one that is changed
    s = open(p, encoding='utf-8', newline='').read()
    if s.count(old) != 1: return False, '%-4s %s: its line is in %s %d times' % (name, what, path, s.count(old))
    os.remove(p); open(p, 'w', encoding='utf-8', newline='').write(s.replace(old, new)); java, native = path.startswith('src/'), path.startswith('jni/')
    for x in ('sdk.jar',) + (() if native else ('phone', 'lib') if java else ('phone', 'lib', 'app')): os.symlink(OUT + '/' + x, d + '/rig/' + x)
    if native:
        os.symlink(ROOT + '/core', d + '/core'); c = subprocess.run(['bash', ROOT + '/tests/app/build.sh'], env=dict(os.environ, RIG_OUT=d + '/rig', RIG_SRC=d + '/app'), capture_output=True, text=True)
        if c.returncode: return False, '%-4s %s: does not compile: %s' % (name, what, c.stderr[-300:])
    if java:
        os.makedirs(d + '/rig/app'); src = d + '/app/' + J
        c = subprocess.run([JAVAC, '-nowarn', '-Xlint:-options', '--release', '8', '-encoding', 'UTF-8', '-cp', SDK, '-d', d + '/rig/app'] + [src + x for x in os.listdir(src) if x.endswith('.java')], capture_output=True, text=True)
        if c.returncode: return False, '%-4s %s: does not compile: %s' % (name, what, c.stderr[-300:])
    all_, out = True, []
    for t in tests.split():
        g, _, scene = t.partition('/'); c = [ROOT + '/tests/scripts/menu_pick_test.py', g[5:]] if t.startswith('page:') else [ROOT + '/tests/app/app_test.py', g]
        w = failed(c, dict(os.environ, RIG_OUT=d + '/rig', RIG_SRC=d + '/app', SOTNROOT=d, PARTS=scene)); all_ &= bool(w)
        out.append('%s %s%s' % ('noticed by' if w else 'NOT NOTICED by', t, w and ': ' + w[:120]))
    return all_, '%-4s %s  [%.0f s]\n       %s' % (name, what, time.time() - t0, '\n       '.join(out))


if __name__ == '__main__':
    want = [f for f in FAULTS if not sys.argv[1:] or f[0] in sys.argv[1:] or f[1] in sys.argv[1:]]
    TMP = tempfile.mkdtemp(prefix='faults-', dir=OUT); n = 0
    try:
        with ThreadPoolExecutor(4) as x:
            for ok, line in x.map(run, want): n += ok; print(line, flush=True)
    finally: subprocess.run(['chmod', '-R', 'u+rwX', TMP], stderr=subprocess.DEVNULL); shutil.rmtree(TMP, True)
    print('%s: %d of %d faults noticed' % ('ALL NOTICED' if n == len(want) else 'NOT ALL', n, len(want))); sys.exit(n != len(want))
