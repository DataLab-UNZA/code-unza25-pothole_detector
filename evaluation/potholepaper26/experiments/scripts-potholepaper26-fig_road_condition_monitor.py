"""Figure 3: Road Condition Monitor screenshots (session 24, December 14, 2026; replaces the session 15 script).
Run in the cloud workspace (Playwright with Chromium): python3 this.py  ->  fig-potholepaper26-road_condition_monitor.jpg
(a) overview with all six trips (1440x900 at 2x); (b) popup of detection #1: the list item is clicked, then its selected
marker at (909, 527), so check this panel after any app change; (c) phone layout (390x844); (d) Statistics page."""
import asyncio
from playwright.async_api import async_playwright
from PIL import Image, ImageDraw, ImageFont
U = 'https://datalab.unza.zm/apps/road-condition/'


async def shots():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox'])
        pg = await b.new_page(viewport={'width': 1440, 'height': 900}, device_scale_factor=2)
        await pg.goto(U, wait_until='networkidle', timeout=120000); await pg.wait_for_timeout(5000)
        await pg.screenshot(path='a.png')
        pg2 = await b.new_page(viewport={'width': 1440, 'height': 1000}, device_scale_factor=2)
        await pg2.goto(U, wait_until='networkidle', timeout=120000); await pg2.wait_for_timeout(4000)
        await pg2.get_by_text('#1', exact=True).first.click(); await pg2.wait_for_timeout(6000)
        await pg2.mouse.click(909, 527); await pg2.wait_for_timeout(5000)
        assert await pg2.locator('.leaflet-popup').count(), 'popup did not open: check the marker position'
        await pg2.screenshot(path='b_full.png')
        ctx = await b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        pg3 = await ctx.new_page(); await pg3.goto(U, wait_until='networkidle', timeout=120000); await pg3.wait_for_timeout(5000)
        await pg3.screenshot(path='c.png')
        pg4 = await b.new_page(viewport={'width': 1440, 'height': 1000}, device_scale_factor=2)
        await pg4.goto(U + 'stats/', wait_until='networkidle', timeout=120000); await pg4.wait_for_timeout(5000)
        await pg4.screenshot(path='d.png')
        await b.close()


def compose():
    W, G = 2880, 40
    a = Image.open('a.png').convert('RGB'); b = Image.open('b_full.png').convert('RGB').crop((760, 112, 2880, 1520))
    c = Image.open('c.png').convert('RGB'); d = Image.open('d.png').convert('RGB').crop((320, 150, 2560, 1335))
    H = round((W - G) / (b.width / b.height + c.width / c.height))
    b = b.resize((round(b.width * H / b.height), H), Image.LANCZOS); c = c.resize((W - G - b.width, H), Image.LANCZOS)
    d = d.resize((W, round(d.height * W / d.width)), Image.LANCZOS)
    tot = a.height + G + H + G + d.height; out = Image.new('RGB', (W, tot), 'white')
    out.paste(a, (0, 0)); out.paste(b, (0, a.height + G)); out.paste(c, (b.width + G, a.height + G)); out.paste(d, (0, a.height + 2 * G + H))
    dr = ImageDraw.Draw(out); f = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 72)
    for t, x, y in [('(a)', 0, a.height - 100), ('(b)', 0, a.height + G + H - 100), ('(c)', b.width + G, a.height + G + H - 100), ('(d)', 0, tot - 100)]:
        w = dr.textlength(t, font=f); dr.rectangle((x, y, x + w + 40, y + 100), fill='black'); dr.text((x + 20, y + 8), t, fill='white', font=f)
    out.save('fig-potholepaper26-road_condition_monitor.jpg', quality=88)


asyncio.run(shots())
compose()
