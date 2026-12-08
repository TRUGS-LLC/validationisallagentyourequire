"""Browser check of the built page: all three views, swipe, profile builder, no overflow.
Needs: pip install playwright && playwright install chromium
Run:   python3 tools/check_views.py   (after python3 tools/build.py)"""
import asyncio, json, sys
from urllib.parse import urlparse
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
from ref_validator import TrugValidator
from trl_check import check
from playwright.async_api import async_playwright

URL = (ROOT / 'site/index.html').as_uri()
SENTENCES = set((ROOT / 'site/sentences.txt').read_text(encoding='utf-8').splitlines())


async def main():
    fails = []
    async with async_playwright() as p:
        b = await p.chromium.launch(**({"executable_path": __import__("os").environ["CHROME"]} if __import__("os").environ.get("CHROME") else {}))
        for w, scheme in [(1280, 'light'), (390, 'dark')]:
            pg = await b.new_page(viewport={'width': w, 'height': 900}, color_scheme=scheme)
            errs = []
            blocked = []
            async def restrict(route):
                host = urlparse(route.request.url).hostname
                if host and host not in {'fonts.googleapis.com', 'fonts.gstatic.com'}:
                    blocked.append(route.request.url)
                    await route.abort()
                else:
                    await route.continue_()
            await pg.route('**/*', restrict)
            pg.on('pageerror', lambda e: errs.append(str(e)))
            await pg.goto(URL); await pg.wait_for_timeout(800)
            if await pg.evaluate('document.documentElement.scrollWidth') > w:
                fails.append(f'horizontal overflow at {w}px')
            await pg.click('#dep'); await pg.wait_for_timeout(400)
            # profile builder emits a valid TRUG
            await pg.click('#tJson')
            if not TrugValidator(json.loads(await pg.evaluate("document.querySelector('#out').dataset.raw"))).validate():
                fails.append('profile builder TRUG invalid')
            # Invalid identifiers and collisions must not emit a profile graph.
            for agent_id, resource_id in [('_', 'trugs_notes'), ('profile', 'trugs_notes'),
                                           ('claude', 'profile'), ('claude', 'claude'),
                                           ('claude', 'gwen')]:
                await pg.fill('#fid', agent_id)
                await pg.fill('#fres', resource_id)
                if await pg.locator('#out').text_content():
                    fails.append(f'invalid profile emitted for {agent_id}, {resource_id}')
                if not await pg.locator('#ferr').text_content():
                    fails.append(f'profile error missing for {agent_id}, {resource_id}')
            await pg.fill('#fid', 'claude')
            await pg.fill('#fres', 'trugs_notes')
            # TRL view: every sentence line parses
            await pg.evaluate("document.querySelector('nav [data-view=trl]').click()"); await pg.wait_for_timeout(300)
            for line in (await pg.evaluate("document.querySelector('#plaintext').textContent")).splitlines():
                if not line.endswith('.') or line.startswith(('http', 'file:', 'pip ', 'trug')):
                    continue
                try:
                    check(line)
                    if line not in SENTENCES:
                        fails.append(f'TRL view line missing from sentences.txt: {line}')
                except Exception as e:
                    fails.append(f'TRL view line: {line} -> {e}')
            # JSON view: valid TRUG
            await pg.click('#plain [data-view=json]'); await pg.wait_for_timeout(300)
            g = json.loads(await pg.evaluate("document.querySelector('#plaintext').textContent"))
            if not TrugValidator(g).validate():
                fails.append('JSON view TRUG invalid')
            await pg.click('#plain [data-view=human]')
            fails += [f'page error: {e}' for e in errs]
            fails += [f'unexpected request: {url}' for url in blocked]
            print(f'{w}px {scheme}: nodes {len(g["nodes"])}, edges {len(g["edges"])}')
        await b.close()
    print('FAIL\n' + '\n'.join(fails) if fails else 'PASS: all views')
    sys.exit(1 if fails else 0)

asyncio.run(main())
