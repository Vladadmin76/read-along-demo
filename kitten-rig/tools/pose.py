"""Key poses on the 25-bone kitten rig (forward kinematics + 2-bone IK for legs on the floor).

Each pose is stored as LOCAL rotation of every bone relative to its parent (degrees, + = clockwise
on screen, y down) plus the root (pelvis) position and rotation. That is the same data a Rive or
Spine key holds (bone rotation relative to parent), so the poses can be keyed there one-to-one.

Joint limits: cat goniometry (Jaeger et al. 2007, AJVR 68:822), joint angle 180 = straight:
  carpus 22..198, elbow 22..164, shoulder 32..165, tarsus 21.5..167.5, stifle 24..164.
The paw tube is paw+toes in one piece, so the wrist may bend toward the toes up to 70 deg (same
stop as in walk v9) instead of the anatomical 18.

usage (from kitten-rig/):  python3 tools/pose.py   -> poses/*.png, poses/poses.json, poses/sheet.png
"""
import json, math, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont

rig = json.load(open('canon/rig.json'))
IM = {int(k): Image.open(v['file']).convert('RGBA') for k, v in rig.items()}
W, H = 1400, 900
G = 820.0                      # floor line (y)

def P(n): b = rig[str(n)]['bbox']; p = rig[str(n)]['pivot']; return np.array([b[0]+p[0], b[1]+p[1]])
def Tp(n): b = rig[str(n)]['bbox']; p = rig[str(n)]['tip']; return np.array([b[0]+p[0], b[1]+p[1]])
def ang(v): return math.degrees(math.atan2(v[1], v[0]))
def R(d): a = math.radians(d); c, s = math.cos(a), math.sin(a); return np.array([[c, -s], [s, c]])
def wrap(d): return (d + 180) % 360 - 180
def L(n): return float(np.linalg.norm(Tp(n) - P(n)))
def A0(n): return ang(Tp(n) - P(n))           # rest direction of bone axis

# rest-space joints of the torso (same as walk6.py)
HIP = P(14); A = np.array([365., 205.]); B = np.array([480., 192.]); C = np.array([600., 210.])
DN = np.array([895., 265.]); HJ = np.array([999., 187.])
# the skull cut from the video floats ~12 px off the atlas; draw it 8 px left and 5 px down so the
# back of the skull sits on the top of the neck and the head turns about that contact point
HEAD_OFF = (-10.0, 9.0)
rig['1'] = dict(rig['1'], bbox=[rig['1']['bbox'][0] + HEAD_OFF[0], rig['1']['bbox'][1] + HEAD_OFF[1],
                                rig['1']['bbox'][2] + HEAD_OFF[0], rig['1']['bbox'][3] + HEAD_OFF[1]]); JS = np.array([850., 270.]); SH = P(20)

# bone: (parent, attach point in rest space)
TREE = {8: (None, HIP), 7: (8, A), 6: (7, B), 5: (6, C), 4: (5, C), 3: (5, JS), 2: (5, DN), 1: (2, HJ),
        9: (8, P(9)), 10: (9, P(10)), 11: (10, P(11)), 12: (11, P(12)), 13: (12, P(13))}
for a, b, c, par, att in ((14, 15, 16, 8, HIP), (17, 18, 19, 8, HIP), (20, 21, 22, 3, SH), (23, 24, 25, 3, SH)):
    TREE[a] = (par, att); TREE[b] = (a, P(b)); TREE[c] = (b, P(c))
ORDER = [8, 7, 6, 5, 4, 3, 2, 1, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25]
DRAW = [23, 24, 25, 17, 18, 19, 9, 10, 11, 12, 13, 7, 6, 5, 4, 8, 2, 1, 3, 20, 21, 22, 14, 15, 16]

def fk(pose):
    """pose: {'root': [x, y], 'rot': {bone: local deg}, 'shift': {bone: [dx, dy]}} -> world (theta, origin fn)"""
    th, T = {}, {}
    for n in ORDER:
        par, att = TREE[n]; loc = pose['rot'].get(n, 0.0)
        if par is None:
            th[n] = loc; org = np.array(pose['root'], float)
        else:
            th[n] = th[par] + loc; org = T[par](att) + np.array(pose.get('shift', {}).get(n, (0, 0)), float)
        T[n] = (lambda o, a, t: (lambda x: o + R(t) @ (np.asarray(x, float) - a)))(org, att, th[n])
    return th, T

def world_dir(th, n): return A0(n) + th[n]

def ik2(Hp, Tg, l1, l2, knee_sign):
    """two-bone IK; returns world directions (deg) of bone1, bone2. knee_sign +1: knee on the clockwise side"""
    v = Tg - Hp; d = float(np.linalg.norm(v)); d = min(max(d, abs(l1 - l2) + 1e-3), l1 + l2 - 1e-3)
    a = math.degrees(math.atan2(v[1], v[0]))
    phi = math.degrees(math.acos((l1*l1 + d*d - l2*l2) / (2*l1*d)))
    d1 = a - knee_sign*phi; K = Hp + l1*np.array([math.cos(math.radians(d1)), math.sin(math.radians(d1))])
    return d1, ang(Tg - K)

def set_leg(pose, bones, target, paw_dir, knee_sign):
    """put the leg's distal joint (wrist/hock) at target and the paw along paw_dir (world deg)"""
    a, b, c = bones; th, T = fk(pose); Hp = T[TREE[a][0]](TREE[a][1])
    d1, d2 = ik2(Hp, np.array(target, float), L(a), L(b), knee_sign)
    pw = th[TREE[a][0]]
    pose['rot'][a] = wrap(d1 - A0(a) - pw)
    pose['rot'][b] = wrap(d2 - A0(b) - d1 + A0(a))
    pose['rot'][c] = wrap(paw_dir - A0(c) - d2 + A0(b))

def paw_root_for_tip_on_floor(tip_x, paw_dir, n, lift=0.0):
    """wrist/hock position so the paw tube's far end touches the floor at tip_x"""
    r_tip = 13.4; l = L(n); a = math.radians(paw_dir)
    tip = np.array([tip_x, G - r_tip - lift]); return tip - l*np.array([math.cos(a), math.sin(a)])

# ---------------------------------------------------------------- joint check
def joint_report(pose):
    th, T = fk(pose); d = lambda n: world_dir(th, n); out = {}; bad = []
    def interior(u, v): return 180 - abs(wrap(v - u))       # u: parent axis dir, v: child dir
    for side, (a, b, c) in (('near', (14, 15, 16)), ('far', (17, 18, 19))):
        st = wrap(d(b) - d(a)); ta = wrap(d(c) - d(b))
        out[f'stifle_{side}'] = round(180 - abs(st), 1); out[f'tarsus_{side}'] = round(180 - abs(ta), 1)
        if st < 0: bad.append(f'stifle_{side} bends backward')
        if ta > 0 and 180 - abs(ta) < 167.5: pass
        if not 24 <= 180 - abs(st) <= 164: bad.append(f'stifle_{side} {180-abs(st):.0f} out of 24..164')
        if ta > 12.5: bad.append(f'tarsus_{side} overextended')
        if ta < 0 and 180 - abs(ta) < 21.5: bad.append(f'tarsus_{side} {180-abs(ta):.0f} < 21.5')
    for side, (a, b, c) in (('near', (20, 21, 22)), ('far', (23, 24, 25))):
        el = wrap(d(b) - d(a)); ca = wrap(d(c) - d(b))
        scap = T[3](Tp(3)) - T[3](SH); sh = interior(ang(scap) + 180, d(a))
        out[f'shoulder_{side}'] = round(sh, 1); out[f'elbow_{side}'] = round(180 - abs(el), 1)
        out[f'carpus_{side}_bend'] = round(ca, 1)
        if el > 0: bad.append(f'elbow_{side} bends backward')
        if not 22 <= 180 - abs(el) <= 164: bad.append(f'elbow_{side} {180-abs(el):.0f} out of 22..164')
        if not -70 <= ca <= 158: bad.append(f'carpus_{side} {ca:.0f} out of -70..158')
        if not 32 <= sh <= 165: bad.append(f'shoulder_{side} {sh:.0f} out of 32..165')
    for n, lim in ((7, 12), (6, 12), (5, 12), (2, 45), (1, 45), (9, 60), (10, 60), (11, 60), (12, 60), (13, 60)):
        if abs(pose['rot'].get(n, 0)) > lim: bad.append(f'bone {n} local {pose["rot"][n]:.0f} > {lim}')
    return out, bad

def floor_check(pose):
    """lowest point of every bone image must not go below the floor"""
    th, T = fk(pose); low = {}
    for n in ORDER:
        im = IM[n]; a = np.array(im.split()[-1]); ys, xs = np.nonzero(a > 40)
        b = rig[str(n)]['bbox']; pts = np.stack([xs + b[0], ys + b[1]], 1)[::7]
        o = T[n](np.zeros(2)); Rm = R(th[n]); w = (pts @ Rm.T) + o
        low[n] = float(w[:, 1].max())
    return {n: round(v - G, 1) for n, v in low.items() if v > G + 2}

# ---------------------------------------------------------------- render
FONT = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 34)
def render(pose, title, button=None, screen=False):
    th, T = fk(pose); cv = Image.new('RGBA', (W, H), (22, 28, 44, 255)); dr = ImageDraw.Draw(cv)
    dr.rectangle([0, G + 4, W, H], fill=(36, 42, 60, 255)); dr.line([(0, G + 4), (W, G + 4)], fill=(110, 120, 140), width=3)
    if screen: dr.rectangle([900, 20, 1380, 200], outline=(120, 170, 255), width=4); dr.text((1010, 90), 'мультик', font=FONT, fill=(120, 170, 255))
    if button is not None:
        bx, top = button; dr.rectangle([bx - 60, top + 22, bx + 60, G + 4], fill=(70, 80, 100))
        dr.ellipse([bx - 42, top, bx + 42, top + 44], fill=(220, 70, 70))
    for n in DRAW:
        b = rig[str(n)]['bbox']; o = T[n](np.zeros(2)); Rm = R(th[n])
        inv = np.linalg.inv(Rm); off = -inv @ o
        # output(x', y') -> rest(x, y) = inv @ (x' - o); crop = rest - bbox origin
        cv.alpha_composite(IM[n].transform((W, H), Image.AFFINE,
            (inv[0, 0], inv[0, 1], off[0] - b[0], inv[1, 0], inv[1, 1], off[1] - b[1]), resample=Image.BICUBIC))
    dr = ImageDraw.Draw(cv); dr.text((24, 18), title, font=FONT, fill=(255, 225, 120))
    return cv.convert('RGB')

# ---------------------------------------------------------------- poses
ELBOW = 154.0          # standing front leg: elbow almost straight but inside the 164 limit
def set_dir(pose, n, world):
    """local rotation so that bone n points along world direction (deg)"""
    th, T = fk(pose); par = TREE[n][0]
    pose['rot'][n] = wrap(world - A0(n) - (th[par] if par is not None else 0.0))

def tail_on_floor(pose, dirs=(150, 118, 80, 35, 0)):
    """tail goes down from the pelvis and lies forward on the floor; no segment under the floor"""
    for n, dw in zip(range(9, 14), dirs):
        th, T = fk(pose); j = T[n](TREE[n][1]); l = L(n); r = 7.0
        e = j + l*np.array([math.cos(math.radians(dw)), math.sin(math.radians(dw))])
        if e[1] > G - r:                                    # would go through the floor: lay it down
            dy = (G - r) - j[1]; dw = math.degrees(math.asin(max(-1, min(1, dy/l)))) if dy > 0 else 0.0
            dw = dw if dirs[0] < 90 else (dw if n > 10 else 180 - dw)
        set_dir(pose, n, dw)

def front_on_floor(pose, bones, dx, paw_dir=30.0, elbow=ELBOW):
    """front paw flat on the floor, wrist placed so the elbow has the given angle; returns miss (px)"""
    a, b, c = bones; th, T = fk(pose); sh = T[3](SH)
    l1, l2 = L(a), L(b); d = math.sqrt(l1*l1 + l2*l2 - 2*l1*l2*math.cos(math.radians(elbow)))
    wy = paw_root_for_tip_on_floor(0, paw_dir, c)[1]; dy = wy - sh[1]
    miss = dy - d
    wx = sh[0] + dx if miss > 0 else sh[0] + dx
    wrist = np.array([wx, wy]); set_leg(pose, bones, wrist, paw_dir, -1); return miss

def sit_pose(neck=-12, head=40, support=((20, 21, 22), (23, 24, 25)), dx=(12, -20)):
    """sitting: hind legs folded (hock and paw flat on the floor), front legs straight down to the floor.
    torso tilt is solved so the front legs reach the floor with the elbow at ELBOW."""
    lo, hi = -60.0, -10.0
    for _ in range(40):
        body = (lo + hi) / 2
        pose = {'root': [0, 0], 'rot': {n: 0.0 for n in ORDER}, 'shift': {}}
        hock = paw_root_for_tip_on_floor(400, 2.0, 16)
        pose['root'] = [hock[0] + 8, hock[1] - 104]                       # hip almost over the hock
        pose['rot'][8] = body - 14; pose['rot'][7] = 7; pose['rot'][6] = 4; pose['rot'][5] = 3
        pose['rot'][2] = neck; pose['rot'][1] = head
        set_leg(pose, (14, 15, 16), hock, 2.0, +1)
        set_leg(pose, (17, 18, 19), hock + np.array([22, 0]), 2.0, +1)
        th, T = fk(pose); sh = T[3](SH); l1, l2 = L(20), L(21)
        d = math.sqrt(l1*l1 + l2*l2 - 2*l1*l2*math.cos(math.radians(ELBOW)))
        wy = paw_root_for_tip_on_floor(0, 30.0, 22)[1]
        need = math.sqrt(max(d*d - dx[0]**2, 0))
        if wy - sh[1] > need: lo = body          # shoulder too high: tilt less
        else: hi = body
    for bones, x in zip(support, dx): front_on_floor(pose, bones, x)
    tail_on_floor(pose)
    return pose

def sit(): return sit_pose()
def press():
    p = sit_pose(neck=4, head=36, support=((23, 24, 25),), dx=(-4,))
    th, T = fk(p); sh = T[3](SH); bx = sh[0] + 250; top = G - 110
    set_leg(p, (20, 21, 22), np.array([bx - 30, top - 22]), 20.0, -1)      # paw on top of the button
    return p, (bx, top)
def look_up(): return sit_pose(neck=-34, head=22)
def listen(): return sit_pose(neck=14, head=30)

if __name__ == '__main__':
    os.makedirs('poses', exist_ok=True)
    pr, btn = press()
    items = [('sit', '1. Сидит', sit(), {}), ('press', '2. Нажимает кнопку', pr, {'button': btn}),
             ('look_up', '3. Смотрит вверх на мультик', look_up(), {'screen': True}),
             ('listen', '4. Слушает (глаза на шкуре)', listen(), {})]
    data = {'note': 'local rotation per bone, degrees relative to parent, + clockwise (y down); root = pelvis hip joint',
            'rest': 'canon/rig.json', 'poses': {}}
    tiles = []
    for key, title, p, kw in items:
        rep, bad = joint_report(p); fl = floor_check(p)
        print(key, 'BAD:' if bad else 'ok', bad, '| below floor:', fl); print('   ', rep)
        im = render(p, title, **kw); im.save(f'poses/{key}.png'); tiles.append(im)
        data['poses'][key] = {'root': [round(float(v), 1) for v in p['root']],
                              'rot': {str(n): round(float(p['rot'][n]), 2) for n in ORDER}, 'joints': rep}
    json.dump(data, open('poses/poses.json', 'w'), indent=1, ensure_ascii=False)
    tw, thh = W // 2, H // 2; sheet = Image.new('RGB', (tw * 2, thh * 2))
    for i, im in enumerate(tiles): sheet.paste(im.resize((tw, thh), Image.LANCZOS), ((i % 2) * tw, (i // 2) * thh))
    sheet.save('poses/sheet.png'); print('sheet ok')
