"""The PEDALS, FX, SAMPLER, SEQ and SONG screens: the dock, swiping and tapping between them, the sound's wiring (a true bypass until something is on), the saved settings.

    python3 pocket/build.py && python pocket/tests/fx.py      (needs: pip install selenium, Chrome; no firmware needed: it runs Tether, which is built in)
SHOT=/some/folder saves a screenshot of the device and of each screen.
"""
import functools, http.server, json, os, threading, time
from selenium import webdriver

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(type("Q", (http.server.SimpleHTTPRequestHandler,), {"log_message": lambda *a: None}), directory=ROOT))
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = "http://127.0.0.1:%d/index.html" % srv.server_address[1]
o = webdriver.ChromeOptions()
for a in ("--headless=new", "--autoplay-policy=no-user-gesture-required", "--mute-audio", "--lang=en-US"): o.add_argument(a)
o.add_experimental_option("prefs", {"intl.accept_languages": "en-US"})
d = webdriver.Chrome(options=o)
# the errors, and every connection between audio nodes (so a test can see where the emulator's sound goes)
d.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {"source": """
window.__errs = []; addEventListener('error', e => __errs.push(String(e.message))); addEventListener('unhandledrejection', e => __errs.push('promise: ' + (e.reason && e.reason.message || e.reason)));
window.__links = new Set(); let n = 0; const id = x => x.__id || (x.__id = ++n), kind = x => x instanceof AudioDestinationNode ? 'dest' : x instanceof AudioNode ? x.constructor.name + id(x) : 'param';
const c = AudioNode.prototype.connect, dc = AudioNode.prototype.disconnect;
AudioNode.prototype.connect = function (to) { __links.add(id(this) + ':' + this.constructor.name + '>' + kind(to)); return c.apply(this, arguments); };
AudioNode.prototype.disconnect = function (to) { for (const l of [...__links]) if (l.startsWith(id(this) + ':') && (!to || l.endsWith('>' + kind(to)))) __links.delete(l); return dc.apply(this, arguments); };
"""})
js = d.execute_script
shot = lambda name: os.environ.get("SHOT") and d.save_screenshot(os.path.join(os.environ["SHOT"], name + ".png"))
def size(w, h):
    d.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {"width": w, "height": h, "deviceScaleFactor": 2, "mobile": w < 900}); time.sleep(0.4)
def load():
    d.get(URL); time.sleep(1.5)
def click(sel): js("document.querySelector(arguments[0]).click()", sel); time.sleep(0.4)
def tap(sel):  # the live pads answer to a touch, not to a click
    js("const e = document.querySelector(arguments[0]); e.dispatchEvent(new PointerEvent('pointerdown', {pointerId: 9, bubbles: true})); dispatchEvent(new PointerEvent('pointerup', {pointerId: 9}))", sel); time.sleep(0.3)
def swipe(sel, dx):  # a finger drawn across an element
    js("""const e = document.querySelector(arguments[0]), r = e.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2, f = (t, X) => e.dispatchEvent(new PointerEvent(t, {pointerId: 7, bubbles: true, clientX: X, clientY: y}));
      f('pointerdown', x); f('pointermove', x + arguments[1] / 2); f('pointermove', x + arguments[1]); f('pointerup', x + arguments[1]);""", sel, dx); time.sleep(0.5)
pane = lambda: js("return document.querySelector('#xp').classList.contains('open') ? +document.querySelector('#xp').dataset.pane : 0")
# the controls of a screen: every one inside the window and big enough for a finger
def fits(root, why):
    bad = js("""const R = document.querySelector('#rack').getBoundingClientRect(), inRack = (e) => { const r = e.getBoundingClientRect(); return r.left >= R.left && r.right <= R.right; }; // (the board slides sideways: what is past its edges is not checked)
      return [...document.querySelectorAll(arguments[0] + ' button, ' + arguments[0] + ' .kn, ' + arguments[0] + ' .knob')].filter(e => e.offsetParent && getComputedStyle(e).visibility !== 'hidden' && !(e.closest('#rack') && !inRack(e))).map(e => [e, e.getBoundingClientRect()])
      .filter(([e, r]) => r.width < 30 || r.height < 30 || r.left < -1 || r.top < -1 || r.right > innerWidth + 1 || r.bottom > innerHeight + 1).map(([e, r]) => (e.id || e.textContent) + ' ' + Math.round(r.width) + 'x' + Math.round(r.height))""", root)
    assert bad == [], "%s: controls too small or outside the window: %s" % (why, bad)
    if root == "#xp": assert js("return [...document.querySelectorAll('#xp section, #xp .xpWell')].filter(x => x.offsetParent && getComputedStyle(x).visibility !== 'hidden').every(x => x.scrollHeight <= x.clientHeight + 1 && x.scrollWidth <= x.clientWidth + 1)"), why + ": something in it would scroll"
sink = lambda: sorted(l.split(">")[0].split(":")[1] for l in js("return [...__links]") if l.endswith(">dest"))  # who is wired to the speakers
emu_to = lambda: sorted(l.split(">")[1] for l in js("return [...__links]") if ":AudioWorkletNode>" in l)  # where the emulator's sound goes
try:
    size(844, 390); load()
    assert js("return __errs") == [], js("return __errs")
    assert js("return [...document.querySelectorAll('button, select')].filter(b => !b.title).map(b => b.id || b.textContent)") == []
    assert js("return document.querySelector('#xp').inert") and pane() == 0
    # EXP, in the bar: drawn small, but a finger finds it over the whole height of the bar
    assert js("const r = document.querySelector('#xpOpen').getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2; return r.width >= 30 && [-19, 0, 19].every(dy => document.elementFromPoint(x, y + dy)?.id === 'xpOpen')"), "EXP is hard to tap"; shot("1-device")
    # tapping: the dock opens each screen, the tabs and BACK move between them
    assert js("return [...document.querySelectorAll('#xpDock button, .xpTabs button')].map(b => b.textContent).join()") == "EXP,PEDALS,LIVE FX,SAMPLER,SEQ,SONG"
    click("#xpOpen"); assert pane() == 1; click("#tabFx"); assert pane() == 2 and not js("return document.querySelector('#xp').inert"); fits("#xp", "FX"); shot("2-fx")
    live = js("return [...document.querySelectorAll('#fxPads .xpad')].map(p => p.dataset.live)")
    assert len(live) == 24 and len(set(live)) == 24 and {"o1", "o2", "uni", "fif", "choir", "alien", "mega", "flo", "fhi", "drv", "fln", "g8"} <= set(live), live
    assert js("return document.querySelector('#fxPads').getBoundingClientRect().height") < 330
    click("#tabPed"); assert pane() == 1; fits("#xp", "PEDALS"); shot("3-pedals")
    # the units are drawn side by side in the order of the chain: pedals with their knobs, footswitch and jacks, an amp with its grille; the board slides, not the page
    units = lambda: js("return [...document.querySelectorAll('#rack .unit')].map(u => u.dataset.u)")
    assert units() == ["od", "amp", "cho", "dly"], units()
    assert js("const u = document.querySelector('#rack [data-u=od]'); return u.classList.contains('off') && u.querySelectorAll('.jack').length === 2 && !!u.querySelector('.fs') && u.querySelector('.plate').textContent === 'OVERDRIVE' && u.querySelectorAll('.knob svg').length") == 3
    assert js("const u = document.querySelector('#rack [data-u=amp]'); return u.classList.contains('box') && !!u.querySelector('.grill') && u.querySelectorAll('.knob').length") == 5
    js("document.querySelector('#rack').scrollLeft = 9999"); fits("#xp", "the end of the board"); click("#rackAdd"); assert not js("return document.querySelector('#xpBoard').hidden"); click("#bdOpen")
    # the pedal board: BOARD, in the bar, opens and closes it; tap turns a unit on, a drag moves it in the order
    assert js("return document.querySelector('#xpBoard').hidden")
    click("#bdOpen"); assert not js("return document.querySelector('#xpBoard').hidden") and js("return document.querySelectorAll('#bdGrid .sq').length") == 24; fits("#xp", "the board"); shot("3b-board")
    before = js("return fxInfo().rack.order")
    def drag(i, j, steps=4):
        js("""const g = document.querySelector('#bdGrid'), a = g.querySelector('.sq[data-i="' + arguments[0] + '"]').getBoundingClientRect(), b = g.querySelector('.sq[data-i="' + arguments[1] + '"]').getBoundingClientRect(),
          x0 = a.left + a.width / 2, y0 = a.top + a.height / 2, x1 = b.left + b.width / 2, y1 = b.top + b.height / 2, f = (t, x, y) => g.dispatchEvent(new PointerEvent(t, {pointerId: 11, bubbles: true, clientX: x, clientY: y}));
          const down = new PointerEvent('pointerdown', {pointerId: 11, bubbles: true, clientX: x0, clientY: y0}); g.querySelector('.sq[data-i="' + arguments[0] + '"]').dispatchEvent(down);
          for (let k = 1; k <= arguments[2]; k++) g.dispatchEvent(new PointerEvent('pointermove', {pointerId: 11, bubbles: true, clientX: x0 + (x1 - x0) * k / arguments[2], clientY: y0 + (y1 - y0) * k / arguments[2]}));
          f('pointerup', x1, y1);""", i, j, steps); time.sleep(0.3)
    def sqtap(i):  # a finger: down, up, and the click that follows
        js("""const q = document.querySelector('#bdGrid .sq[data-i="' + arguments[0] + '"]'), r = q.getBoundingClientRect(), o = {pointerId: 12, bubbles: true, clientX: r.left + 5, clientY: r.top + 5};
          q.dispatchEvent(new PointerEvent('pointerdown', o)); q.dispatchEvent(new PointerEvent('pointerup', o)); q.click();""", i); time.sleep(0.3)
    drag(3, 12)  # OVERDRIVE (4th) to the 13th place
    after = js("return fxInfo().rack.order")
    assert after[12] == before[3] and after[:3] == before[:3] and sorted(after) == sorted(before) and after != before, (before, after)
    assert json.loads(js("return localStorage.getItem('fm1.rack')"))["order"] == after
    drag(12, 3); assert js("return fxInfo().rack.order") == before  # and back
    sqtap(3)  # a tap turns it on or off
    assert js("return fxInfo().rack.u.od.on") is True
    sqtap(3); assert js("return fxInfo().rack.u.od.on") is False and "od" not in js("return fxInfo().rack.show")
    sqtap(3); assert "od" in js("return fxInfo().rack.show"); sqtap(3)  # on, it is put on the board; off here, taken away
    drag(1, 1); assert js("return fxInfo().rack.order") == before  # a drop on itself changes nothing
    click("#bdOpen"); assert units() == ["amp", "cho", "dly"] and js("return document.querySelector('#xpBoard').hidden")
    js("localStorage.removeItem('fm1.rack')"); d.refresh(); time.sleep(1.5); click("#xpOpen")
    click("#xpBack"); assert pane() == 0
    click("#xpOpen"); assert pane() == 1; click("#xpOpen"); assert pane() == 0
    click("#xpOpen"); click("#tabSong"); click("#xpBack"); click("#xpOpen"); assert pane() == 5; click("#tabPed"); click("#xpBack")  # the dock opens the last screen seen
    # swiping: left from the dock opens FX, left again goes to PEDALS, right goes back and back out
    swipe("#xpDock", -120); assert pane() == 1, pane()
    swipe("#xp .xpbar", -120); assert pane() == 2
    swipe("#xp .xpbar", 120); assert pane() == 1
    swipe("#xp .xpbar", 120); assert pane() == 0
    # nothing is stored until a unit is switched on, and the power-on sound goes straight to the speakers
    assert js("return localStorage.getItem('fm1.rack')") is None
    js("document.querySelector('#power').click()")
    for _ in range(40):
        time.sleep(0.5)
        if emu_to(): break
    assert "dest" in emu_to(), emu_to()
    assert js("return fxInfo().active") is False and emu_to().count("dest") == 1 and not [t for t in emu_to() if t.startswith("GainNode")], "not a bypass: %s" % emu_to()
    # a pedal on: the sound is now wired into the chain and no longer to the speakers directly
    click("#xpOpen"); click("#tabPed"); click("#rack [data-u=od] .fs")
    assert js("return fxInfo().chain") == ["od"] and js("return fxInfo().active") is True
    assert "dest" not in emu_to() and any(t.startswith("GainNode") for t in emu_to()), emu_to()
    assert js("return document.querySelector('#xpLed').textContent").startswith("ACTIVE") and js("return document.querySelector('#xpOpen').classList.contains('lit')")
    assert js("return JSON.parse(localStorage.getItem('fm1.rack')).u.od.on") is True
    # a knob moves, a live FX pad plays (HOLD: only while held), the unit moves later in the chain
    js("""const k = document.querySelector('#rack [data-u=od] .knob'), r = k.getBoundingClientRect(), f = (t, y) => k.dispatchEvent(new PointerEvent(t, {pointerId: 3, bubbles: true, clientX: r.left + 5, clientY: y}));
      k.setPointerCapture = () => {}; f('pointerdown', r.top + 40); f('pointermove', r.top); f('pointerup', r.top);""")
    assert js("return fxInfo().rack.u.od.level") > 0.5, js("return fxInfo().rack.u.od.level")
    click("#tabFx"); click("#fxLatch"); assert js("return fxInfo().rack.latch") is False
    js("""const p = document.querySelector('[data-live=lofi]'); p.dispatchEvent(new PointerEvent('pointerdown', {pointerId: 5, bubbles: true}));""")
    assert js("return fxInfo().chain") == ["od", "lofi"], js("return fxInfo().chain")
    js("dispatchEvent(new PointerEvent('pointerup', {pointerId: 5}))"); assert js("return fxInfo().chain") == ["od"]
    click("#fxLatch"); tap("[data-live=echo]"); assert js("return fxInfo().chain") == ["od", "echo"]; shot("4-fx-on")
    # MIX: at 100 all the sound goes through the live effects, lower part of it goes past them; it is kept
    js("const m = document.querySelector('#fxMix'); m.value = 40; m.oninput(); m.onchange()"); assert js("return JSON.parse(localStorage.getItem('fm1.rack')).mix") == 0.4 and js("return document.querySelector('#fxMixV').textContent") == "40%"
    js("const m = document.querySelector('#fxMix'); m.value = 100; m.oninput(); m.onchange()")
    tap("[data-live=lofi]"); click("#fxOff"); assert js("return fxInfo().chain") == ["od"]  # BYPASS ALL leaves the pedals
    for id in ("o1", "o2", "uni", "choir", "drv", "g8"): tap("[data-live=%s]" % id); assert id in js("return fxInfo().chain"), id; tap("[data-live=%s]" % id)
    assert js("return fxInfo().chain") == ["od"]
    # the octave pads change the sound (worklet, offline): a 440 Hz tone has 220 rising zero crossings in half a second, an octave up about 440, down about 110
    def crossings(id):
        return d.execute_async_script("""const done = arguments[arguments.length - 1], id = arguments[0], oc = new OfflineAudioContext(1, 44100, 44100);
          FXE.load(oc).then(ok => { const e = FXE.build(oc, ok), s = oc.createOscillator(); s.frequency.value = 440; s.connect(e.in); e.out.connect(oc.destination); s.start();
            e.sync(FXE.defaults(), new Set(id ? [id] : [])); oc.startRendering().then(b => { const o = b.getChannelData(0); let n = 0; for (let i = 22051; i < 44100; i++) if (o[i - 1] < 0 && o[i] >= 0) n++; done([ok, n]); }); });""", id)
    ok, up = crossings("o1"); _, down = crossings("o2")
    assert ok and 380 < up < 500 and 80 < down < 140, (ok, up, down)
    # MIX in the audio: at 0 a tone comes out of the live effects as it went in, at 100 it does not
    def mixed(mix):
        return d.execute_async_script("""const done = arguments[arguments.length - 1], oc = new OfflineAudioContext(1, 44100, 44100), run = (live) => {
            const oc = new OfflineAudioContext(1, 44100, 44100), e = FXE.build(oc, false), s = oc.createOscillator(), rack = FXE.defaults(); rack.mix = arguments[0]; s.frequency.value = 3000; s.connect(e.in); e.out.connect(oc.destination); s.start(); e.sync(rack, new Set(live));
            return oc.startRendering().then(b => Math.sqrt(b.getChannelData(0).slice(22050).reduce((a, v) => a + v * v, 0) / 22050)); };
          Promise.all([run([]), run(['lp'])]).then(([a, b]) => done(b / a));""", mix)
    assert abs(mixed(0) - 1) < 0.02 and mixed(1) < 0.7, (mixed(0), mixed(1))
    click("#tabPed"); click("#rack [data-u=amp] .fs")
    assert js("return fxInfo().chain") == ["amp", "od"] or js("return fxInfo().chain") == ["od", "amp"], js("return fxInfo().chain")
    assert js("return document.querySelector('#chainText').textContent").startswith("IN ▸"); shot("5-pedals-on")
    # the audio itself: the engine, in an offline context, with OVERDRIVE on, does not return the input unchanged
    r = js("""const oc = new OfflineAudioContext(1, 8820, 44100), e = FXE.build(oc, false), s = oc.createOscillator(), g = oc.createGain();
      g.gain.value = 0.4; s.frequency.value = 220; s.connect(g); g.connect(e.in); e.out.connect(oc.destination); s.start();
      const rack = FXE.defaults(); rack.u.od.on = true; rack.u.od.drive = 1; e.sync(rack, new Set());
      const ref = oc.createGain(); const out = (await oc.startRendering()).getChannelData(0);
      let sum = 0, mx = 0; for (let i = 4410; i < 8820; i++) { sum += out[i] * out[i]; mx = Math.max(mx, Math.abs(out[i])); }
      return [Math.sqrt(sum / 4410), mx];""") if False else d.execute_async_script("""const done = arguments[arguments.length - 1];
      const oc = new OfflineAudioContext(1, 8820, 44100), e = FXE.build(oc, false), s = oc.createOscillator(), g = oc.createGain();
      g.gain.value = 0.4; s.frequency.value = 220; s.connect(g); g.connect(e.in); e.out.connect(oc.destination); s.start();
      const rack = FXE.defaults(); rack.u.od.on = true; rack.u.od.drive = 1; e.sync(rack, new Set());
      oc.startRendering().then(b => { const out = b.getChannelData(0); let sum = 0; for (let i = 4410; i < 8820; i++) sum += out[i] * out[i]; done(Math.sqrt(sum / 4410)); });""")
    assert abs(r - 0.4 / 2 ** 0.5) > 0.03, "the overdrive left the sound as it was: rms %s" % r
    # everything off again: the wiring returns to the speakers
    for id in ("od", "amp"):
        js("const r = JSON.parse(localStorage.getItem('fm1.rack')); r.u[arguments[0]].on = false; localStorage.setItem('fm1.rack', JSON.stringify(r))", id)
    d.refresh(); time.sleep(1.5)
    assert js("return fxInfo().chain") == [] and js("return __errs") == [], js("return __errs")
    # what is read back is checked: a hostile saved rack is cleaned, not trusted
    js("""localStorage.setItem('fm1.rack', JSON.stringify({order: ['od', 'od', '<img>', 5], latch: 'x', u: {od: {on: 'yes', drive: 1e9, level: -4}, '<b>': {on: true}, gate: {on: true, thr: 'NaN'}}, show: ['cho', 'cho', '<img>', 7], mix: 9}))""")
    d.refresh(); time.sleep(1.5)
    r = js("return fxInfo().rack")
    assert js("return __errs") == [] and r["order"][0] == "od" and len(r["order"]) == 24 and len(set(r["order"])) == 24 and "<b>" not in r["u"], r
    assert r["u"]["od"]["on"] is False and r["u"]["od"]["drive"] == 1 and r["u"]["od"]["level"] == 0 and r["u"]["gate"]["on"] is True and r["u"]["gate"]["thr"] == -60 and r["show"] == ["cho"] and r["mix"] == 1, r
    js("localStorage.setItem('fm1.rack', JSON.stringify({u: {fuzz: {on: true}}}))"); d.refresh(); time.sleep(1.5)
    assert js("return __errs") == [] and js("return fxInfo().rack.show") == ["fuzz"]  # settings from before the board was drawn: what is on is on it
    js("localStorage.setItem('fm1.rack', '{not json')"); d.refresh(); time.sleep(1.5)
    assert js("return __errs") == [] and js("return fxInfo().rack.order.length") == 24
    # the ?worker=1 trial connects its sound through another object: the same wiring there
    js("localStorage.removeItem('fm1.rack')"); d.get(URL + "?worker=1"); time.sleep(1.5)
    js("document.querySelector('#power').click()")
    for _ in range(40):
        time.sleep(0.5)
        if "dest" in [l.split(">")[1] for l in js("return [...__links]") if ":AudioWorkletNode>" in l]: break
    assert emu_to().count("dest") == 1 and js("return fxInfo().active") is False, emu_to()
    click("#xpOpen"); click("#tabPed"); click("#rack [data-u=od] .fs")
    assert "dest" not in emu_to() and js("return fxInfo().chain") == ["od"], emu_to()
    click("#rack [data-u=od] .fs"); assert "od" in units() and emu_to().count("dest") == 1 and js("return fxInfo().active") is False, emu_to()
    assert js("return __errs") == [], js("return __errs")
    # SAMPLER and SEQ: a bar recorded at 240 BPM lasts one second and four beats, is kept on the device, plays on its steps, and a MIDI clock leads the sequencer
    js("localStorage.setItem('fm1.seq', JSON.stringify({bpm: 240, len: 1, main: true}))"); d.get(URL); time.sleep(1.5)
    assert js("return sqInfo().pads.every(p => !p)") and not js("return document.querySelector('#railRec').hidden")
    click("#xpOpen"); click("#tabSmp"); assert pane() == 3; fits("#xp", "SAMPLER"); shot("8-sampler")
    click("#smpRec"); assert "on first" in js("return document.querySelector('#toast').textContent")  # nothing to record while the FM-1 is off
    click("#tabSeq"); assert pane() == 4; fits("#xp", "SEQ"); shot("9-seq")
    assert js("return document.querySelectorAll('#seqGrid .head').length") == 8 and js("return document.querySelectorAll('#seqGrid .st').length") == 128
    click("#xpBack"); js("document.querySelector('#power').click()")
    for _ in range(40):
        time.sleep(0.5)
        if "dest" in emu_to(): break
    time.sleep(1)
    click("#railRec"); assert js("return sqInfo().take")
    time.sleep(0.2); assert any(t.startswith("AudioWorkletNode") for t in emu_to()), "the recorder does not hear the emulator: %s" % emu_to()
    for _ in range(20):
        time.sleep(0.3)
        if not js("return sqInfo().take"): break
    pd = js("return sqInfo().pads[0]")
    assert not any(t.startswith("AudioWorkletNode") for t in emu_to()), emu_to()  # unwired once it ends
    assert pd and pd["beats"] == 4 and pd["bpm"] == 240 and abs(pd["frames"] - pd["sr"]) <= 2 and pd["fw"], pd
    click("#railRec"); time.sleep(0.2); assert js("return sqInfo().take") and js("return sqInfo().SQ.sel") == 1  # pad 1 is full: the next empty one
    click("#railRec"); time.sleep(1.5); assert not js("return sqInfo().take") and js("return sqInfo().pads[1].beats") >= 1
    d.refresh(); time.sleep(1.5)
    assert js("return sqInfo().pads.filter(Boolean).length") == 2, js("return sqInfo().pads")  # kept in IndexedDB
    js("document.querySelector('#power').click()")
    for _ in range(40):
        time.sleep(0.5)
        if "dest" in emu_to(): break
    # banks: 48 pads, one bank of eight at a time; SEQ shows the same bank
    assert js("return sqInfo().pads.length") == 48 and js("return document.querySelectorAll('#smpPads .xpad').length") == 8
    assert js("return [...document.querySelectorAll('#smpBanks button')].map(b => b.classList.contains('full'))") == [True] + [False] * 5
    click('#smpPads [data-bank="3"]'); assert js("return +document.querySelector('#smpPads .xpad').dataset.i") == 24
    assert js("return sqInfo().SQ.bank") == 3 and js("return document.querySelector('#seqGrid .head').dataset.i") == "24"
    click('#smpPads [data-bank="0"]'); assert js("return document.querySelector('#smpPads .xpad').textContent") == "A1"
    # PLAY is on every screen (in the bar, or in the panel), with the tempo beside it
    click("#xpOpen")
    for t in ("Ped", "Fx", "Smp", "Seq", "Song"):
        click("#tab" + t); assert js("return [...document.querySelectorAll('#smpPlay, #seqPlay, #songPlay')].filter(b => b.offsetWidth && getComputedStyle(b).visibility !== 'hidden').length") == 1, t
    click("#tabSmp"); assert js("return ['#smpLooper', '#seqKey', '#seqKnob'].every(i => document.querySelector(i).closest('#paneSmp'))")
    click("#tabSeq"); assert js("return ['#smpLooper', '#seqKey', '#seqKnob'].every(i => document.querySelector(i).closest('#paneSeq'))"); click("#xpBack")
    # REC ON PLAY: REC waits for the firmware's PLAY, and records from there
    click("#smpOnPlay"); assert js("return sqInfo().SQ.onPlay") is True
    click('#smpPads .xpad[data-i="2"]'); click("#smpRec"); time.sleep(0.8)
    assert js("return sqInfo().take") and "PLAY" in js("return document.querySelector('#smpInfo').textContent") and not js("return sqInfo().pads[2]")
    js("setKey(12, true); setKey(12, false)")
    for _ in range(30):
        time.sleep(0.2)
        if not js("return sqInfo().take"): break
    assert js("return sqInfo().pads[2] && sqInfo().pads[2].beats") == 4, js("return sqInfo().pads[2]")
    click("#smpOnPlay")
    # LOOPER: a pad loops in time from the next beat and stops on the next beat; the clock it started stops with the last loop
    click("#xpOpen"); click("#tabSmp"); click("#smpLooper"); assert js("return sqInfo().SQ.looper") is True; fits("#xp", "SAMPLER with the looper")
    click('#smpPads .xpad[data-i="0"]'); time.sleep(0.7); i = js("return sqInfo()")
    assert i["on"] and i["what"] == "loops" and i["loops"] == [[0, True, False]] and i["playing"][0], i
    click('#smpPads .xpad[data-i="0"]'); time.sleep(0.7); i = js("return sqInfo()")
    assert i["loops"] == [] and not i["on"], i
    click("#smpSync"); click('#smpPads .xpad[data-i="1"]'); time.sleep(0.1)
    assert js("return sqInfo().SQ.syncBar") is True and js("return sqInfo().loops") == [[1, True, False]]  # the clock starts on a bar: at once
    click("#smpLooper"); time.sleep(1.3); assert js("return sqInfo().loops") == [] and not js("return sqInfo().on")  # LOOPER off ends its loops on the bar
    click("#smpSync")
    click("#tabSeq"); click('#seqGrid .st[data-i="0"][data-k="0"]'); assert js("return sqInfo().SQ.steps[0][0]") is True
    click('#seqGrid .head[data-i="1"]'); assert js("return sqInfo().SQ.mode[1]") == "loop"
    click("#seqPlay"); time.sleep(1); i = js("return sqInfo()")
    assert i["on"] and not i["ext"] and i["n"] >= 12, i  # 240 BPM: sixteen steps a second
    assert js("return document.querySelectorAll('#seqGrid .st.now').length") == 8
    js("for (let k = 0; k < 40; k++) setTimeout(() => sqClock(0xf8), k * 20)"); time.sleep(1)  # a clock at 125 BPM (20 ms a tick)
    i = js("return sqInfo()")
    assert i["ext"] and 110 < i["SQ"]["bpm"] < 140, i
    time.sleep(0.8); assert not js("return sqInfo().ext") and js("return sqInfo().on")  # the clock stopped coming: its own clock again
    js("sqClock(0xfc)"); assert not js("return sqInfo().on")
    js("sqClock(0xfa)"); assert js("return sqInfo().on && sqInfo().ext"); js("sqClock(0xfc)")
    # SONG: a square is filled from the list, a tap plays it and moves its sign round, the song plays in order and goes back at its loop sign
    click("#tabSong"); assert pane() == 5; fits("#xp", "SONG"); shot("10-song")
    assert js("return document.querySelectorAll('#songGrid button').length") == 48
    click('#songGrid button[data-j="0"]'); assert not js("return document.querySelector('#songPick').hidden"); fits("#xp", "the song's list"); shot("11-song-list")
    js("document.querySelector('#songPickList button').click()"); assert js("return sqInfo().SQ.song[0]") == 0 and js("return document.querySelector('#songPick').hidden")
    js("sqInfo().SQ.steps[0][0] = true")  # (a step on: the pattern has something to record)
    click('#songGrid button[data-j="5"]'); n = js("return sqInfo().pads.filter(Boolean).length")
    js("[...document.querySelectorAll('#songPickList button')].find(b => b.textContent.startsWith('SEQ →')).click()"); time.sleep(1.5)
    bi = js("return sqInfo().SQ.song[5]"); bp = js("return sqInfo().pads[%d]" % bi)
    assert js("return sqInfo().pads.filter(Boolean).length") == n + 1 and bp["beats"] == 4 and abs(bp["frames"] - 16 * 15 / bp["bpm"] * bp["sr"]) < 2, bp  # one bar at the tempo (this test firmware is silent)
    # CROP: drag across the first beat of that pad, slide, and one beat is left
    js("document.querySelector('#songPick').hidden = true; sqInfo().SQ.song[5] = -1")
    click("#tabSmp"); js("document.querySelector('#smpPads [data-bank=\"%d\"]').click(); document.querySelector('#smpPads .xpad[data-i=\"%d\"]').click()" % (bi // 8, bi))
    js("const c = document.querySelector('#smpWave'), r = c.getBoundingClientRect(); c.dispatchEvent(new PointerEvent('pointerdown', {clientX: r.left + 3, clientY: r.top + 9, pointerId: 9})); c.dispatchEvent(new PointerEvent('pointerup', {pointerId: 9}))")
    assert "1" in js("return document.querySelector('#smpCrop').textContent"), js("return [document.querySelector('#smpCrop').textContent, sqInfo().SQ.sel, document.querySelector('#smpWave').clientWidth, xp]")
    click("#smpCrop"); js("const s = document.querySelector('#sureSlide'); s.value = 100; s.onchange()")
    assert js("return sqInfo().pads[%d].beats" % bi) == 1
    js("const s = document.querySelector('#sureSlide'); document.querySelector('#smpClear').click(); s.value = 100; s.onchange()")
    assert js("return sqInfo().pads[%d]" % bi) is None
    click("#tabSong")
    click('#songGrid button[data-j="1"]'); js("[...document.querySelectorAll('#songPickList button')].find(b => b.textContent.startsWith('SEQ')).click()")
    assert js("return sqInfo().SQ.song.slice(0, 3)") == [0, 48, -1]
    click('#songGrid button[data-j="0"]'); click('#songGrid button[data-j="1"]'); click('#songGrid button[data-j="1"]')
    assert js("return sqInfo().SQ.mark.slice(0, 2)") == [-1, 1] and js("return document.querySelectorAll('#songGrid .mk')[1].textContent") == ":‖ ×1"
    click("#songPlay"); seen = []
    for _ in range(120):  # (the MIDI clock above left the tempo near 125 BPM: about two seconds a square)
        i = js("return sqInfo()")
        if i["cur"] >= 0 and (not seen or seen[-1] != i["cur"]): seen.append(i["cur"])
        if not i["on"]: break
        time.sleep(0.1)
    assert seen == [0, 1, 0, 1] and not js("return sqInfo().on"), seen  # pad 1 and the pattern, twice, then the end
    js("""const b = document.querySelector('#songGrid button[data-j="1"]'); b.dispatchEvent(new PointerEvent('pointerdown', {pointerId: 4, bubbles: true}));"""); time.sleep(0.8)
    js("""const b = document.querySelector('#songGrid button[data-j="1"]'); b.dispatchEvent(new PointerEvent('pointerup', {pointerId: 4, bubbles: true})); b.click();""")
    assert not js("return document.querySelector('#songPick').hidden") and js("return sqInfo().SQ.mark[1]") == 1  # a hold opens the list, and is not a tap
    js("[...document.querySelectorAll('#songPickList button')].find(b => b.textContent === 'EMPTY').click()")
    assert js("return sqInfo().SQ.song[1]") == -1 and js("return sqInfo().SQ.mark[1]") == 0
    size(844, 360); fits("#xp", "SONG, a short phone"); click("#tabSeq"); fits("#xp", "SEQ, a short phone"); click("#tabSmp"); fits("#xp", "SAMPLER, a short phone"); size(844, 390)
    js("document.querySelector('#power').click()"); assert not js("return sqInfo().on")
    # what is read back is checked: a hostile fm1.seq and pad are cleaned, not trusted
    js("""localStorage.setItem('fm1.seq', JSON.stringify({bpm: 1e9, len: 3, sel: 99, mode: ['<img>', 'loop'], steps: [[1, true, '<b>']], song: [9, 'x', 3, 8], mark: [7, -1, '1']}))""")
    d.refresh(); time.sleep(1.5)
    i = js("return sqInfo()")
    assert js("return __errs") == [] and i["SQ"]["bpm"] == 240 and i["SQ"]["len"] == 2 and i["SQ"]["sel"] == 0 and i["SQ"]["mode"][:2] == ["step", "loop"] and i["SQ"]["steps"][0][:3] == [False, True, False] and i["SQ"]["song"][:4] == [-1, -1, 3, 48] and i["SQ"]["mark"][:3] == [0, -1, 0], i["SQ"]
    js("localStorage.removeItem('fm1.seq')")
    # Spanish, and a desktop window
    js("localStorage.setItem('fm1.lang', 'es'); localStorage.removeItem('fm1.rack')"); d.get(URL); time.sleep(1.5)
    assert "Atrás" not in js("return document.querySelector('#xpBack').title") and "Volver" in js("return document.querySelector('#xpBack').title")
    assert js("return [...document.querySelectorAll('#xp button, #xpDock button')].filter(b => !b.title).length") == 0
    click("#xpOpen"); click("#tabFx"); assert "pad" in js("return document.querySelector('#toast').textContent"), js("return document.querySelector('#toast').textContent")
    size(1280, 720); click("#tabSeq"); fits("#xp", "SEQ on a desktop window"); click("#tabSmp"); fits("#xp", "SAMPLER on a desktop window"); click("#tabSong"); fits("#xp", "SONG on a desktop window"); click("#tabFx"); fits("#xp", "FX on a desktop window"); shot("6-fx-desktop"); click("#tabPed"); fits("#xp", "PEDALS on a desktop window"); shot("7-pedals-desktop")
    size(844, 360); fits("#xp", "PEDALS, a short phone"); click("#tabFx"); fits("#xp", "FX, a short phone")
    # the Android app (class native) has the dock too (tests/native.py checks its sound path)
    js("document.documentElement.classList.add('native')"); assert js("return getComputedStyle(document.querySelector('#xpDock')).display") != "none"
    assert js("return __errs") == [], js("return __errs")
    print("fx: ok")
finally:
    d.quit()
