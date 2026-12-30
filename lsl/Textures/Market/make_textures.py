"""Generate the market stall textures (same art and method as the HUD's).

    python make_textures.py                # writes every PNG next to this script
    python make_textures.py market_sign    # just the named ones

Shapes, colours and the Chrome screenshot step come from ../HUD/make_textures.py.
See BUILD.md for where each texture goes.
"""
import importlib.util
import os

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location('hud_textures', os.path.join(HERE, '..', 'HUD', 'make_textures.py'))
hud = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hud)
page, logo_mark, fish_svg = hud.page, hud.logo_mark, hud.fish_svg
BLUE, DEEP, NAVY, SKY, WHITE, CORAL, AMBER = hud.BLUE, hud.DEEP, hud.NAVY, hud.SKY, hud.WHITE, hud.CORAL, hud.AMBER

BANDS = 15   # odd, so both edges are coral; the awning and valance must match


def board():
    return page(1024, 614, f'''<div style="position:absolute;inset:0;background:linear-gradient(180deg,{BLUE},{DEEP} 55%,{NAVY})"></div>
<div style="position:absolute;inset:8px;border:5px solid rgba(255,255,255,0.9);border-radius:22px"></div>''')


def screen():
    return page(1024, 576, f'''<div style="position:absolute;inset:0;background:linear-gradient(180deg,{DEEP},{NAVY});
display:flex;flex-direction:column;align-items:center;justify-content:center;line-height:1">{logo_mark(210, WHITE, SKY)}
<div style="font-size:92px;font-weight:700;color:{WHITE};margin-top:6px">Touch to shop</div>
<div style="font-size:38px;font-weight:500;color:{SKY};margin-top:22px">Wear your OSFishing HUD</div></div>''')


def wood():
    planks = ''
    for i, c in enumerate(['#C98F55', '#BE8248', '#D09A61', '#C38A50']):
        grain = ''.join(f'<div style="position:absolute;left:0;right:0;top:{t}px;height:3px;background:rgba(96,54,20,{a})"></div>'
                        for t, a in ((24 + i * 5, .16), (58 - i * 4, .11), (92 + i * 3, .15)))
        planks += f'''<div style="position:absolute;left:0;width:512px;top:{i * 128}px;height:128px;background:{c};
box-shadow:inset 0 5px 0 rgba(255,235,205,.30),inset 0 -6px 0 rgba(84,46,16,.55)">{grain}</div>'''
    return page(512, 512, planks)


def awning():
    h = 1020 / BANDS
    return page(256, 1020, ''.join(
        f'<div style="position:absolute;left:0;right:0;top:{i * h}px;height:{h}px;background:{WHITE if i % 2 else CORAL}"></div>'
        for i in range(BANDS)))


def valance():
    w = 1920 / BANDS
    return page(1920, 146, ''.join(
        f'<div style="position:absolute;top:0;left:{i * w}px;width:{w}px;height:142px;border-radius:0 0 64px 64px;'
        f'background:linear-gradient(180deg,rgba(8,42,102,.22),rgba(8,42,102,0) 40%),{WHITE if i % 2 else CORAL}"></div>'
        for i in range(BANDS)))


def sign():
    return page(1024, 256, f'''<div style="position:absolute;inset:6px;box-sizing:border-box;border-radius:122px;background:{WHITE};
border:12px solid {BLUE};box-shadow:0 0 0 5px rgba(8,42,102,.35);display:flex;align-items:center;justify-content:center;gap:26px;line-height:1">
{logo_mark(170, BLUE, DEEP)}<span style="font-size:158px;font-weight:700;color:{DEEP};letter-spacing:-2px">Market</span>
<span style="display:inline-flex">{fish_svg(AMBER, NAVY, size=132, flip=True)}</span></div>''')


def button():
    return page(1024, 256, f'''<div style="position:absolute;inset:6px;box-sizing:border-box;border-radius:122px;
background:linear-gradient(180deg,#FF7A70,{CORAL} 50%,#D63C3A);border:12px solid {WHITE};display:flex;align-items:center;justify-content:center;
font-size:116px;font-weight:700;color:{WHITE};letter-spacing:3px;box-shadow:0 0 0 5px rgba(8,42,102,.35)">TOUCH TO SHOP</div>''')


TEXTURES = {
    'market_board': (1024, 614, board()),
    'market_screen': (1024, 576, screen()),
    'market_wood': (512, 512, wood()),
    'market_awning': (256, 1020, awning()),
    'market_valance': (1920, 146, valance()),
    'market_sign': (1024, 256, sign()),
    'market_button': (1024, 256, button()),
}

if __name__ == '__main__':
    hud.HERE, hud.SRC, hud.TEXTURES = HERE, os.path.join(HERE, 'src'), TEXTURES
    hud.main()
