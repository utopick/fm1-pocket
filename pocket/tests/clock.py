"""FM-1 CLOCK: with the emulated USB cable, SEQ follows the MIDI clock, start and stop a firmware sends over it.

    python3 pocket/build.py && python pocket/tests/clock.py ../fm1-firmwares/x0x/<version>.fwsc
(needs: pip install selenium, Chrome, and a firmware that sends its clock over USB when its PLAY is pressed: x0x does)
"""
import functools, http.server, os, sys, threading, time
from selenium import webdriver
from selenium.webdriver.common.by import By

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
fwsc = os.path.abspath(sys.argv[1])
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(type("Q", (http.server.SimpleHTTPRequestHandler,), {"log_message": lambda *a: None}), directory=ROOT))
threading.Thread(target=srv.serve_forever, daemon=True).start()
o = webdriver.ChromeOptions()
for a in ("--headless=new", "--autoplay-policy=no-user-gesture-required", "--mute-audio", "--lang=en-US"): o.add_argument(a)
o.add_experimental_option("prefs", {"intl.accept_languages": "en-US"})  # (the page speaks the browser's language: this reads its English)
d = webdriver.Chrome(options=o)
d.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {"source": "window.__errs = []; addEventListener('error', e => __errs.push(String(e.message)));"})
js = d.execute_script
slide = lambda: js("const s = document.querySelector('#sureSlide'); s.value = 100; s.onchange()")
play = lambda: (js("setKey(12, true)"), time.sleep(0.15), js("setKey(12, false)"))
try:
    d.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {"width": 844, "height": 390, "deviceScaleFactor": 1, "mobile": True})
    d.get("http://127.0.0.1:%d/index.html" % srv.server_address[1]); time.sleep(1.5)
    js("localStorage.setItem('fm1.fwclock', '1')")  # (as the FM-1 CLOCK button stores it; with the FM-1 off it needs no restart)
    d.find_element(By.ID, "file").send_keys(fwsc); time.sleep(0.5)
    js("document.querySelector('#power').click()"); time.sleep(8)  # it boots and enumerates on the cable
    assert not js("return sqInfo().on")
    play(); time.sleep(2)
    i = js("return sqInfo()")
    assert i["fwClock"] and i["on"] and i["ext"] and i["src"] == "fw" and 40 <= i["SQ"]["bpm"] <= 240 and i["n"] > 4, i
    lcd = js("return document.querySelector('#seqInfo').textContent")  # the tempo it shows is the one it hears (within a few BPM: it moves as ticks come)
    assert "FM-1 CLOCK" in lcd and abs(float(lcd.split(" BPM")[0]) - i["SQ"]["bpm"]) < 8, lcd
    play(); time.sleep(1)
    assert not js("return sqInfo().on"), "the firmware's STOP did not stop SEQ"
    # without the cable nothing comes: the sequencer stays still when PLAY is pressed
    js("document.querySelector('#smpFwClock').click()"); slide(); time.sleep(8)
    assert not js("return sqInfo().fwClock")
    play(); time.sleep(1.5); assert not js("return sqInfo().on"); play()
    assert js("return __errs") == [], js("return __errs")
    print("clock: ok, %.1f BPM from the firmware" % i["SQ"]["bpm"])
finally:
    d.quit()
