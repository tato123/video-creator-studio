"""Turns the flat drawings into lit, focus-matched layers in the camera's view (linear light, 1920x1080, take framing).

For each variant it saves:   A     how much the added objects cover the room (0..1)
                             C     the objects, lit by the room's light plus the added lamps (already multiplied by A)
                             ADD   light added to the room: glow on the wall, haze round the tubes, the tubes themselves
                             WRAP  a blurred copy of that light, used for a faint spill on his outline

Variants:  lights = sign + wall light bar + a soft LED wash low on the left wall
           full   = lights + shelf with swag + plants

  python3 layers.py
"""
import json
import numpy as np, cv2

W, H = 1920, 1080
G = json.load(open('geometry.json')); Hm = np.array(G['H'])
plate = np.load('plate_lin.npy')                                   # the empty room, graded, linear light

FOCUS = 3.0                                                        # the back wall is this soft (Gaussian sigma, px): measured on the door frame
RHO_WALL = np.array([0.035, 0.06, 0.20], np.float32)               # how much of each colour the navy wall sends back
RHO_DOOR = np.array([0.34, 0.19, 0.10], np.float32)
AMB_COLOUR = np.array([1.0, 0.93, 0.84], np.float32)               # colour of the light already in the room, after the grade

def lin(u8): return (u8.astype(np.float32) / 255.0) ** 2.2
def blur(x, s): return cv2.GaussianBlur(x, (0, 0), s) if s > 0 else x

def warp_premult(path):
    im = cv2.imread(path, cv2.IMREAD_UNCHANGED); a = im[..., 3:4].astype(np.float32) / 255
    rgb = lin(im[..., 2::-1]) * a
    w = cv2.warpPerspective(np.dstack([rgb, a]), Hm, (W, H), flags=cv2.INTER_AREA)
    return w[..., :3], w[..., 3]

yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
smooth = lambda v, a, b: np.clip((v - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((v - a) / (b - a), 0, 1))

# where is "wall" (takes light like the wall) -- the amplifier, the desk and the blurred things at the far right are in front of it
amp = smooth(yy - (840 - 0.045 * xx), -6, 6) * (1 - smooth(xx, 315, 330))
desk = smooth(yy, 880, 1010)
right = smooth(xx, 1700, 1790)
wallmask = (1 - 0.8 * amp) * (1 - 0.85 * desk) * (1 - 0.75 * right)
door = (smooth(xx - (1046 - 0.028 * yy), -4, 4) * (1 - smooth(xx - (1520.5 - 0.1135 * yy), -4, 4)) * (1 - smooth(yy, 830, 850)))
rho = RHO_WALL[None, None, :] * (1 - door[..., None]) + RHO_DOOR[None, None, :] * door[..., None]

# lens: corners are darker
r = np.hypot((xx - W / 2) / (W / 2), (yy - H / 2) / (H / 2)) / np.sqrt(2)
vign = np.clip(1 - 0.55 * r ** 2.4, 0.35, 1)

# light already falling on the left wall (for lighting the added objects): wall blue / wall blue reflectance, smoothed
E_exist = np.clip(blur(plate[..., 2], 35) / RHO_WALL[2], 0.012, 0.3)

def build(variant):
    with_objects = variant == 'full'
    em_rgb, em_a = warp_premult('emit.png')                        # tube colour x coverage
    core = blur(em_rgb, FOCUS) * vign[..., None]
    # light the tubes throw on surfaces behind and around them (a sum of wide blurs stands in for the fall-off with distance)
    field = 9.0 * blur(core, 22) + 15.0 * blur(core, 60) + 22.0 * blur(core, 150)
    # an LED strip out of sight behind the desk: soft violet wash low on the left wall
    led = 0.30 * np.exp(-(((xx - 560) / 340) ** 2 + ((yy - 1010) / 260) ** 2) / 2)[..., None] * np.array([0.62, 0.22, 1.0], np.float32)
    E_add = field + led
    wall_add = rho * E_add * wallmask[..., None]
    haze = (1.6 * blur(core, 7) + 0.45 * blur(core, 20) + 0.10 * blur(core, 55)) + 0.02 * led      # glow in the lens and air round the tubes
    tubes = 1 - np.exp(-9.0 * core)                                  # the tubes themselves burn out to white, like on camera
    if with_objects:
        ob_rgb, ob_a = warp_premult('objects.png')
        keep = 1 - amp * (1 - smooth(xx, 300, 330))                 # the plant's pot sits behind the amplifier
        ob_rgb = ob_rgb * keep[..., None]; ob_a = ob_a * keep
        A = np.clip(blur(ob_a, FOCUS), 0, 1); albedo_pm = blur(ob_rgb, FOCUS)
        light = E_exist[..., None] * AMB_COLOUR[None, None, :] * 1.3 + 0.6 * E_add
        C = albedo_pm * light
    else:
        A = np.zeros((H, W), np.float32); C = np.zeros((H, W, 3), np.float32)
    ADD = wall_add * (1 - A[..., None]) + haze + tubes
    WRAP = blur(wall_add + haze + tubes, 28)
    return dict(A=A.astype(np.float16), C=C.astype(np.float16), ADD=ADD.astype(np.float16), WRAP=WRAP.astype(np.float16))

if __name__ == '__main__':
    for v in ('lights', 'full'):
        d = build(v); np.savez('static_%s.npz' % v, **d)
        print(v, {k: '%.3f max' % float(np.asarray(x, np.float32).max()) for k, x in d.items()})
