#!/usr/bin/env python3
"""Checks that Embiggen and Scape Text still work, in a phone-sized Chrome.

    python3 tools/claude/check.py

Serves the repo at /embiggen/ like the website does, tries both apps, and checks
the icons, link previews and offline copies. Exits with 1 if anything fails.
Needs Google Chrome and the Python packages playwright and pillow.
"""
import functools
import http.server
import json
import re
import sys
import threading
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
SITE = 'https://dannyhand.us'
results = []


class Handler(http.server.SimpleHTTPRequestHandler):
    """Serves the repo under /embiggen/, quietly."""

    def translate_path(self, path):
        """Maps /embiggen/... to the repo, and everything else to nowhere."""
        inside = path.startswith('/embiggen/')
        return super().translate_path(path[len('/embiggen'):] if inside else '/not-found')

    def log_message(self, *args):
        """Keeps requests out of the output."""


def check(name, ok, info=''):
    """Records one result and prints it."""
    results.append(bool(ok))
    print(('  ok    ' if ok else '  FAIL  ') + name + ('' if ok or info == '' else f'   [{info}]'))


class Phone:
    """One app opened in a fresh phone-sized browser, with shortcuts for using it."""

    def __init__(self, browser, url, errors, touch=False, script=None, service_worker=False):
        """Opens the app. script runs before the page's own code."""
        self.context = browser.new_context(viewport={'width': 390, 'height': 800}, has_touch=touch,
                                           service_workers='allow' if service_worker else 'block')
        if script:
            self.context.add_init_script(script)
        self.page = self.context.new_page()
        self.requests = []
        self.page.on('request', lambda request: self.requests.append(request.url))
        self.page.on('pageerror', lambda error: errors.append(str(error)))
        self.page.goto('about:blank')    # so that leaving the page by mistake goes somewhere
        self.page.goto(url)
        self.wait(400)

    def __enter__(self):
        """Lets `with` close the browser page afterward."""
        return self

    def __exit__(self, *args):
        """Closes the page."""
        self.context.close()

    def wait(self, ms):
        """Waits some milliseconds."""
        self.page.wait_for_timeout(ms)

    def run(self, script):
        """Runs JavaScript on the page and returns the result."""
        return self.page.evaluate(script)

    def later(self, script):
        """Runs JavaScript just after this call, so it may leave the page."""
        self.run(f'setTimeout(() => {{ {script} }}, 0)')
        self.wait(500)

    def key(self, name, wait=60):
        """Presses a key."""
        self.page.keyboard.press(name)
        self.wait(wait)

    def show(self, text):
        """Types text and opens big mode."""
        self.page.fill('#text', text)
        self.page.click('#go')
        self.wait(450)

    def close(self):
        """Closes big mode with Esc."""
        self.key('Escape', 250)

    @property
    def big(self):
        """True while big mode is open."""
        return self.run("document.getElementById('big').classList.contains('open')")

    @property
    def word(self):
        """The text big mode is showing."""
        return self.run("document.getElementById('word').textContent")

    @property
    def here(self):
        """True while the browser is still on the app's page."""
        return '/embiggen/' in self.page.url

    def screens(self):
        """Steps through big mode and returns the text of every screen."""
        seen = [self.word]
        while True:
            self.key('ArrowRight')
            if self.word == seen[-1]:
                return seen
            seen.append(self.word)


def check_big_mode(open_app):
    """Splitting text into screens, and moving between them."""
    with open_app() as app:
        app.show('One. Two! Three?')
        check('sentences become screens', app.screens() == ['One.', 'Two!', 'Three?'])
        app.key('ArrowLeft')
        check('left arrow goes back', app.word == 'Two!')
        app.close()
        check('Esc closes', not app.big)
        for text, want in (('It is $3.50 at dannyhand.us now. Bye', ['It is $3.50 at dannyhand.us now.', 'Bye']),
                           ('Line one\nLine two', ['Line one', 'Line two']), ('?!', ['?!'])):
            app.show(text)
            screens = app.screens()
            check(f'splits {text!r}', screens == want, screens)
            app.close()


def check_back_button(open_app):
    """The Android back button, and closing twice by accident."""
    with open_app() as app:
        app.show('Hi')
        app.later('history.back()')
        check('back closes big mode', app.here and not app.big)
        app.show('Hi')
        app.page.click('#closeBigL')
        app.wait(300)
        check('left X closes', not app.big)
        app.show('Hi')
        app.later("document.getElementById('closeBig').click(); document.getElementById('closeBig').click()")
        check('closing twice stays on the page', app.here, app.page.url)
    with open_app() as app:
        app.page.click('#gear')
        app.page.click('#bg')
        app.later('history.back()')
        check('back closes the color picker', app.here and not app.run("document.getElementById('cp').classList.contains('open')"))


def check_settings(open_app, key):
    """Auto-advance and the color picker. key is the app's localStorage prefix."""
    with open_app() as app:
        app.page.click('#gear')
        app.page.click('#autoplay')
        app.key('Control+a')
        app.page.keyboard.type('0.5', delay=30)
        check('0.5 can be typed for auto-advance', app.page.input_value('#autoplay') == '0.5')
        app.show('A. B.')
        app.wait(500)
        check('auto-advance moves on', app.word == 'B.')
        app.close()
        app.page.click('#bg')
        app.page.fill('#cpHex', '#123456')
        app.page.click('#cpDone')
        app.wait(200)
        check('picked color is saved', app.run(f"JSON.parse(localStorage.getItem('{key}.prefs')).bg") == '#123456')


def check_controls(open_app):
    """Touch and keyboard use of big mode, and keeping the screen on."""
    with open_app(touch=True) as app:
        app.show('A. B. C.')
        app.wait(2900)    # until the controls fade
        box = app.page.locator('#fs').bounding_box()
        spot = (box['x'] + box['width'] / 2, box['y'] + box['height'] / 2)
        app.page.touchscreen.tap(*spot)
        app.wait(400)
        check('a tap on faded controls is just a tap', app.word == 'B.' and not app.run('!!document.fullscreenElement'))
        app.page.touchscreen.tap(*spot)
        app.wait(500)
        check('visible Fullscreen button works', app.run('!!document.fullscreenElement'))
    with open_app() as app:
        app.page.fill('#text', 'Hi')
        app.page.focus('#text')
        app.key('Control+Enter', 400)
        app.page.keyboard.type('zz')
        check("typing in big mode doesn't change the text", app.big and app.page.input_value('#text') == 'Hi')
        app.page.focus('#closeBig')
        app.key('Enter', 300)
        check('Enter presses the focused X', not app.big)
    lock = """window.locks = []; Object.defineProperty(navigator, 'wakeLock', { value: { request: async () => {
      locks.push('on'); return { released: false, async release() { this.released = true; locks.push('off'); } }; } } });"""
    with open_app(script=lock) as app:
        app.show('Hi')
        during = app.run('locks.join()')
        app.close()
        check('screen stays on only in big mode', (during, app.run('locks.join()')) == ('on', 'on,off'))


def check_saved(open_app, key):
    """Saved texts, and starting with damaged storage."""
    with open_app() as app:
        app.page.fill('#text', 'Keep me')
        app.page.click('#save')
        app.page.reload()
        app.wait(300)
        check('saved text survives a reload', app.page.locator('.saved li').count() == 1)
        app.page.click('.saved .txt')
        app.wait(300)
        check('saved text opens', app.big)
        app.close()
        app.page.click('.saved .del')
        check('saved text can be deleted', app.page.locator('.saved li').count() == 0)
    damage = f"try {{ localStorage.setItem('{key}.saved', 'null'); localStorage.setItem('{key}.prefs', '{{}}'); }} catch (e) {{}}"
    with open_app(script=damage) as app:
        app.show('x')
        check('damaged storage is survived', app.big)


def check_embiggen(open_app):
    """Settings only Embiggen has."""
    with open_app() as app:
        app.page.click('#gear')
        app.page.click('label.switch:has(#mirror)')
        app.page.click('label.switch:has(#caps)')
        app.show('hey')
        flipped = app.run("getComputedStyle(document.getElementById('stage')).transform") == 'matrix(-1, 0, 0, 1, 0, 0)'
        check('mirror and all caps', app.word == 'HEY' and flipped)
        app.close()
        app.page.click('#reset')
        check('reset', not app.page.is_checked('#mirror'))


def check_scape(open_app):
    """Chat prefixes, emoji and the font of Scape Text."""
    color = "document.getElementById('word').style.color"
    with open_app() as app:
        for text, word, want in (('cyan:shake:yo', 'yo', 'rgb(0, 255, 255)'), ('#ff8800:wave:hi', 'hi', 'rgb(255, 136, 0)'),
                                 ('scroll:red:gf', 'gf', 'rgb(255, 0, 0)'), ('constructor: hi', 'constructor: hi', 'rgb(255, 255, 0)')):
            app.show(text)
            check(f'shows {text!r}', (app.word, app.run(color)) == (word, want), (app.word, app.run(color)))
            app.close()
        app.show('red:shake:One. Two.')
        app.key('ArrowRight')
        check('a prefix carries on', app.run(color) == 'rgb(255, 0, 0)')
        app.close()
        app.show('hi 🇺🇸 👨‍👩‍👧')
        letters = app.run("[...document.querySelectorAll('#word .c')].map(c => c.textContent)")
        check('emoji stay whole', letters == ['h', 'i', '🇺🇸', '👨‍👩‍👧'], letters)
        check('RuneScape font loads', 'font loaded' in app.run("document.getElementById('fontStatus').textContent"))


def check_offline(open_app):
    """Both apps without a connection, after opening only this one."""
    with open_app(service_worker=True) as app:
        app.wait(1500)
        app.context.set_offline(True)
        titles = []
        for path in ('/embiggen/', '/embiggen/rs/'):
            app.page.goto(app.page.url.split('/embiggen/')[0] + path)
            titles.append(app.page.title())
        check('both apps open offline', titles == ['Embiggen', 'Scape Text'], titles)


def check_pictures(open_app, folder, base):
    """Icons and link previews named in the page and manifest: do they exist, at the size given?"""
    with open_app() as app:
        meta = app.run("""Object.fromEntries([...document.querySelectorAll('meta[property], meta[name]')]
          .map(m => [m.getAttribute('property') || m.name, m.content]))""")
        icons = app.run("[...document.querySelectorAll('link[rel~=icon], link[rel=apple-touch-icon]')].map(l => l.getAttribute('href'))")
        loaded = app.run("""async icons => (await Promise.all(icons.map(async src => {
          const image = new Image(); image.src = src; try { await image.decode(); return image.naturalWidth > 0; } catch (e) { return false; }
        }))).every(Boolean)""".replace('async icons =>', f'(async icons =>') + f')({json.dumps(icons)})')
    check('page icons load', len(icons) == 3 and loaded, icons)
    image = meta.get('og:image', '')
    check('link preview address is complete', image == SITE + base + 'og-image.png' and meta.get('og:url') == SITE + base, image)
    size = (int(meta.get('og:image:width', 0)), int(meta.get('og:image:height', 0)))
    check('link preview has the size it says', Image.open(folder / 'og-image.png').size == size == (1200, 630))
    for icon in json.loads((folder / 'manifest.webmanifest').read_text())['icons']:
        picture = Image.open(folder / icon['src'])
        solid = picture.convert('RGBA').getchannel('A').getextrema()[0] == 255
        want_solid = icon['purpose'] != 'monochrome'
        check(f"manifest icon {icon['src']} ({icon['purpose']})", 'x'.join(map(str, picture.size)) == icon['sizes'] and solid == want_solid)


def check_code():
    """Duplicate pages in step, and a comment on every named function."""
    for page, copy in (('index.html', 'embiggen.html'), ('rs/index.html', 'rs/embiggen-rs.html')):
        check(f'{copy} is the same as {page}', (ROOT / page).read_bytes() == (ROOT / copy).read_bytes())
    function = re.compile(r'\s*((async )?function \w+\(|const \w+ = (async )?(\([^)]*\)|\w+) =>)')
    for name in ('index.html', 'rs/index.html', 'sw.js'):
        lines = (ROOT / name).read_text(encoding='utf-8').splitlines()
        bare = [line.strip() for above, line in zip(lines, lines[1:]) if function.match(line) and not above.strip().startswith('//')]
        check(f'every function in {name} has a comment', not bare, bare)


def main():
    """Runs all the checks on both apps."""
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Handler, directory=str(ROOT)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    host = f'http://localhost:{server.server_port}'
    print('Code')
    check_code()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome')
        for name, folder, base, key, own in (('Embiggen', ROOT, '/embiggen/', 'embiggen', check_embiggen),
                                             ('Scape Text', ROOT / 'rs', '/embiggen/rs/', 'scapetext', check_scape)):
            print(name)
            errors = []
            open_app = functools.partial(Phone, browser, host + base, errors)
            check_big_mode(open_app)
            check_back_button(open_app)
            check_settings(open_app, key)
            check_controls(open_app)
            check_saved(open_app, key)
            own(open_app)
            check_offline(open_app)
            check_pictures(open_app, folder, base)
            with open_app() as app:
                outside = [url for url in app.requests if url.startswith('http') and not url.startswith(host)]
            check('no requests to other sites', not outside, outside)
            check('no script errors', not errors, errors)
        browser.close()
    print(f'{sum(results)} of {len(results)} passed')
    sys.exit(0 if all(results) else 1)


if __name__ == '__main__':
    main()
