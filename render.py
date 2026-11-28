#!/usr/bin/env python3
"""Kimagine Reel maker.

Turns product photos into a branded vertical Reel (1080x1920, 30fps) with music:
  0.0-1.4s   logo intro: the Kimagine stacked-layers mark builds up, name slides in
  1.4s-end   the photo(s) on a rounded card with slow zoom, gentle float and sparkles,
             product title and "3D printed in Leeds" / "Made to order" labels slide in
  last 1.8s  end card: logo, kimagine.co.uk, "Shop now - link in bio"
One photo = 10 seconds.

Usage: render.py out.mp4 track.mp3 "title" photo1.jpg [photo2.jpg ...]
Several photos are shown one after another (slide transition); each extra photo adds about 2.2s.
"""
import math, random, subprocess, sys, os
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

W, H, FPS = 1080, 1920, 30
INK = (23, 24, 28)
ORANGE = (255, 91, 55)
COBALT = (35, 64, 232)
CREAM = (250, 246, 238)
HERE = os.path.dirname(os.path.abspath(__file__))
DISPLAY = os.path.join(HERE, 'assets', 'display.ttf')
BODY = os.path.join(HERE, 'assets', 'body.ttf')


def font(path, size):
    return ImageFont.truetype(path, size)


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def prog(t, start, end):
    return clamp((t - start) / (end - start))


def ease_out_cubic(x):
    return 1 - (1 - x) ** 3


def ease_in_out(x):
    return 0.5 - 0.5 * math.cos(math.pi * x)


def ease_out_back(x, s=1.6):
    x -= 1
    return x * x * ((s + 1) * x + s) + 1


def rounded_mask(size, radius):
    m = Image.new('L', size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, size[0] - 1, size[1] - 1], radius=radius, fill=255)
    return m


def text_size(draw, txt, fnt):
    b = draw.textbbox((0, 0), txt, font=fnt)
    return b[2] - b[0], b[3] - b[1], b


def logo_mark(scale, t_build):
    """Kimagine mark: 4 stacked rounded bars (ink, orange, cobalt, ink). t_build 0..1 animates them dropping in."""
    bars = [(62, 124, CREAM), (166, 82, ORANGE), (330, 82, COBALT), (496, 82, CREAM)]  # width, height, colour (top to bottom)
    gap = 21
    total_h = sum(b[1] for b in bars) + gap * 3
    wmax = max(b[0] for b in bars)
    img = Image.new('RGBA', (int(wmax * scale) + 4, int(total_h * scale) + 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    y = 0
    order = [3, 2, 1, 0]  # bottom bar lands first
    for idx, (bw, bh, col) in enumerate(bars):
        k = order.index(idx)
        p = ease_out_back(prog(t_build, k * 0.18, k * 0.18 + 0.45)) if t_build < 1 else 1
        if p > 0:
            drop = (1 - p) * -260 * scale
            x0 = (wmax - bw) / 2 * scale
            y0 = y * scale + drop
            d.rounded_rectangle([x0, y0, x0 + bw * scale, y0 + bh * scale], radius=20 * scale, fill=col + (255,))
        y += bh + gap
    return img


def main():
    out, track, title = sys.argv[1], sys.argv[2], sys.argv[3].strip()
    photo_paths = sys.argv[4:]
    random.seed(7)
    n_ph = max(1, len(photo_paths))
    DUR = min(18.0, 10.0 + 2.2 * (n_ph - 1))
    N = int(FPS * DUR)
    END = DUR - 1.8          # end card starts
    CARD_IN, CARD_OUT = 1.3, END - 0.1

    CW, CH = 900, 1125
    photos, bgs, cards = [], [], []
    for pth in photo_paths:
        ph = ImageOps.exif_transpose(Image.open(pth)).convert('RGB')
        b = ImageOps.fit(ph, (int(W * 1.15), int(H * 1.15)), Image.LANCZOS).filter(ImageFilter.GaussianBlur(40))
        bgs.append(Image.blend(b, Image.new('RGB', b.size, INK), 0.45))
        cards.append(ImageOps.fit(ph, (int(CW * 1.25), int(CH * 1.25)), Image.LANCZOS, centering=(0.5, 0.45)))
    card_mask = rounded_mask((CW, CH), 48)
    shadow = Image.new('RGBA', (CW + 160, CH + 160), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle([80, 95, 80 + CW, 95 + CH], radius=56, fill=(0, 0, 0, 150))
    shadow = shadow.filter(ImageFilter.GaussianBlur(34))
    seg = (CARD_OUT - CARD_IN) / n_ph   # time each photo is on screen
    TR = 0.5                            # slide transition length

    f_brand = font(DISPLAY, 116)
    f_brand_small = font(DISPLAY, 58)
    f_pill = font(BODY, 44)
    f_title = font(DISPLAY, 70)
    f_url = font(DISPLAY, 84)
    f_cta = font(BODY, 46)

    sparks = [dict(x=random.uniform(0, W), y=random.uniform(0, H), r=random.uniform(3, 9),
                   sp=random.uniform(40, 110), ph=random.uniform(0, 6.28), col=random.choice([(255, 236, 200), (255, 210, 150), (255, 255, 255)]))
              for _ in range(46)]
    mark_small = logo_mark(0.16, 1)

    def render_card(k, t, local_t):
        """Rounded photo card k with Ken Burns zoom, shadow, float and tilt (RGBA)."""
        src = cards[k]
        z = 1.0 + 0.14 * ease_in_out(clamp(local_t / max(seg, 0.1)))
        sw_, sh_ = src.size
        cw, ch = sw_ / (1.25 * z), sh_ / (1.25 * z)
        cx = sw_ / 2 + math.sin(t * 0.5 + k) * 18
        cy = sh_ / 2 - local_t * 6
        crop = src.crop((int(cx - cw / 2), int(cy - ch / 2), int(cx + cw / 2), int(cy + ch / 2))).resize((CW, CH), Image.BILINEAR)
        card = Image.new('RGBA', (CW + 160, CH + 160), (0, 0, 0, 0))
        card.alpha_composite(shadow)
        cr = crop.convert('RGBA')
        cr.putalpha(card_mask)
        card.alpha_composite(cr, (80, 80))
        return card

    ff = subprocess.Popen([
        'ffmpeg', '-v', 'error', '-y',
        '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
        '-stream_loop', '-1', '-i', track,
        '-filter_complex', f'[1:a]atrim=0:{DUR},afade=t=in:d=0.3,afade=t=out:st={DUR - 2}:d=2,asetpts=PTS-STARTPTS[a]',
        '-map', '0:v', '-map', '[a]', '-t', str(DUR),
        '-c:v', 'libx264', '-profile:v', 'high', '-preset', 'slow', '-crf', '17', '-pix_fmt', 'yuv420p',
        '-c:a', 'aac', '-b:a', '192k', '-ar', '44100', '-movflags', '+faststart', out
    ], stdin=subprocess.PIPE)

    for i in range(N):
        t = i / FPS
        frame = Image.new('RGB', (W, H), INK)

        # ---------- background drift (visible from 1.0s) ----------
        bp = t / DUR
        kk = int(clamp((t - CARD_IN) / seg, 0, n_ph - 0.001)) if t > CARD_IN else 0
        bw, bh = bgs[kk].size
        ox = int((bw - W) * (0.3 + 0.4 * bp))
        oy = int((bh - H) * (0.5 - 0.3 * bp))
        bg = bgs[kk].crop((ox, oy, ox + W, oy + H))
        if kk + 1 < n_ph:
            tb = prog(t, CARD_IN + seg * (kk + 1) - TR, CARD_IN + seg * (kk + 1))
            if tb > 0:
                bg = Image.blend(bg, bgs[kk + 1].crop((ox, oy, ox + W, oy + H)), tb)
        bg_alpha = prog(t, 1.0, 1.6) * (1 - prog(t, END - 0.1, END + 0.4))
        if bg_alpha > 0:
            frame = Image.blend(frame, bg, bg_alpha)
        draw = ImageDraw.Draw(frame)

        # ---------- intro (0 - 1.6s) ----------
        if t < 1.7:
            fade = 1 - prog(t, 1.25, 1.6)
            layer = Image.new('RGBA', (W, H), (0, 0, 0, 0))
            mk = logo_mark(0.62, prog(t, 0.05, 0.95))
            layer.alpha_composite(mk, (int((W - mk.width) / 2), 600))
            ld = ImageDraw.Draw(layer)
            tp = ease_out_cubic(prog(t, 0.55, 1.0))
            tw, th, tb = text_size(ld, 'KIMAGINE', f_brand)
            ld.text(((W - tw) / 2 - tb[0], 1060 + (1 - tp) * 60 - tb[1]), 'KIMAGINE', font=f_brand, fill=CREAM + (int(255 * tp),))
            sw, sh, sb = text_size(ld, '3D PRINTED IN LEEDS', f_pill)
            sp_ = ease_out_cubic(prog(t, 0.75, 1.15))
            ld.text(((W - sw) / 2 - sb[0], 1210 + (1 - sp_) * 40 - sb[1]), '3D PRINTED IN LEEDS', font=f_pill, fill=ORANGE + (int(255 * sp_),))
            if fade < 1:
                a = layer.getchannel('A').point(lambda v: int(v * fade))
                layer.putalpha(a)
            frame.paste(layer, (0, 0), layer)

        # ---------- product card(s) ----------
        if CARD_IN <= t < END + 0.5:
            pin = ease_out_back(prog(t, CARD_IN, CARD_IN + 0.7), 1.2)
            pout = ease_in_out(prog(t, END - 0.1, END + 0.4))
            scale = (0.72 + 0.28 * pin) * (1 - 0.25 * pout)
            alpha = clamp(prog(t, CARD_IN, CARD_IN + 0.3)) * (1 - pout)
            k = int(clamp((t - CARD_IN) / seg, 0, n_ph - 0.001))
            local_t = t - CARD_IN - k * seg
            float_y = math.sin(t * 1.6) * 10
            angle = math.sin(t * 0.9) * 1.2
            layers = []  # (card, x_offset, alpha)
            nxt_start = CARD_IN + seg * (k + 1)
            if k + 1 < n_ph and t > nxt_start - TR:
                tr = ease_in_out(prog(t, nxt_start - TR, nxt_start))
                layers.append((render_card(k, t, local_t), -tr * 1100, 1 - tr * 0.6))
                layers.append((render_card(k + 1, t, 0), (1 - tr) * 1100, 1.0))
            else:
                layers.append((render_card(k, t, local_t), 0, 1.0))
            for card, xoff, la in layers:
                sc_w, sc_h = int(card.width * scale), int(card.height * scale)
                card = card.resize((sc_w, sc_h), Image.BILINEAR).rotate(angle, resample=Image.BICUBIC, expand=True)
                aa = alpha * la
                if aa < 1:
                    card.putalpha(card.getchannel('A').point(lambda v, aa=aa: int(v * aa)))
                px = int((W - card.width) / 2 + xoff)
                py = int(830 - card.height / 2 + float_y)
                frame.paste(card, (px, py), card)
            draw = ImageDraw.Draw(frame)
            # photo counter dots for albums
            if n_ph > 1 and pout < 1:
                for d_ in range(n_ph):
                    cxd = W / 2 + (d_ - (n_ph - 1) / 2) * 34
                    r_ = 8 if d_ == k else 6
                    col = ORANGE if d_ == k else (230, 230, 235)
                    draw.ellipse([cxd - r_, 1440 - r_, cxd + r_, 1440 + r_], fill=col)

            # brand header (logo + KIMAGINE) at the top
            hp = ease_out_cubic(prog(t, 1.6, 2.1)) * (1 - pout)
            if hp > 0:
                hdr = Image.new('RGBA', (W, 200), (0, 0, 0, 0))
                hd = ImageDraw.Draw(hdr)
                bw2, bh2, bb2 = text_size(hd, 'KIMAGINE', f_brand_small)
                total = mark_small.width + 22 + bw2
                x0 = (W - total) / 2
                hdr.alpha_composite(mark_small, (int(x0), int(100 - mark_small.height / 2)))
                # white backing for the ink bars so they read on dark backgrounds
                hd.text((x0 + mark_small.width + 22 - bb2[0], 100 - bh2 / 2 - bb2[1]), 'KIMAGINE', font=f_brand_small, fill=CREAM)
                hdr.putalpha(hdr.getchannel('A').point(lambda v: int(v * hp)))
                frame.paste(hdr, (0, int(40 - (1 - hp) * 40)), hdr)

            # optional product title under the card
            labels_y = 1490
            if title:
                tp2 = ease_out_cubic(prog(t, 2.0, 2.5)) * (1 - pout)
                if tp2 > 0:
                    lay = Image.new('RGBA', (W, 140), (0, 0, 0, 0))
                    ld2 = ImageDraw.Draw(lay)
                    fsz = 70
                    ft = f_title
                    while text_size(ld2, title, ft)[0] > W - 120 and fsz > 40:
                        fsz -= 4
                        ft = font(DISPLAY, fsz)
                    tw2, th2, tb2 = text_size(ld2, title, ft)
                    ld2.text(((W - tw2) / 2 - tb2[0], 70 - th2 / 2 - tb2[1]), title, font=ft, fill=CREAM)
                    lay.putalpha(lay.getchannel('A').point(lambda v: int(v * tp2)))
                    frame.paste(lay, (0, int(labels_y + (1 - tp2) * 50)), lay)
                labels_y += 130

            # sliding pills
            pills = [('3D printed in Leeds', ORANGE, CREAM, 2.4, -1), ('Made to order  ·  any colour', CREAM, INK, 3.4, 1)]
            for k, (txt, bgc, fgc, t0, side) in enumerate(pills):
                pp = ease_out_back(prog(t, t0, t0 + 0.55), 1.3) * (1 - pout)
                if pp <= 0:
                    continue
                tw3, th3, tb3 = text_size(draw, txt, f_pill)
                pw, ph = tw3 + 76, 92
                pill = Image.new('RGBA', (pw, ph), (0, 0, 0, 0))
                pd = ImageDraw.Draw(pill)
                pd.rounded_rectangle([0, 0, pw - 1, ph - 1], radius=46, fill=bgc + (255,))
                pd.text((38 - tb3[0], ph / 2 - th3 / 2 - tb3[1]), txt, font=f_pill, fill=fgc)
                a = clamp(pp)
                pill.putalpha(pill.getchannel('A').point(lambda v: int(v * a)))
                x = (W - pw) / 2 + side * (1 - pp) * 500
                frame.paste(pill, (int(x), int(labels_y + k * 118)), pill)

        # ---------- sparkles ----------
        sp_alpha = prog(t, 1.4, 2.0) * (1 - prog(t, DUR - 0.6, DUR))
        if sp_alpha > 0:
            glow = Image.new('RGBA', (W, H), (0, 0, 0, 0))
            gd = ImageDraw.Draw(glow)
            for s in sparks:
                y = (s['y'] - s['sp'] * t) % H
                tw_ = 0.5 + 0.5 * math.sin(t * 3 + s['ph'])
                a = int(200 * tw_ * sp_alpha)
                r = s['r'] * (0.6 + 0.6 * tw_)
                gd.ellipse([s['x'] - r, y - r, s['x'] + r, y + r], fill=s['col'] + (a,))
            glow = glow.filter(ImageFilter.GaussianBlur(2.2))
            frame.paste(glow, (0, 0), glow)

        # ---------- end card ----------
        if t >= END:
            ep = ease_out_cubic(prog(t, END, END + 0.6))
            lay = Image.new('RGBA', (W, H), INK + (int(235 * ep),))
            ld = ImageDraw.Draw(lay)
            mk = logo_mark(0.5, prog(t, END + 0.1, END + 0.9))
            lay.alpha_composite(mk, (int((W - mk.width) / 2), 560))
            up = ease_out_cubic(prog(t, END + 0.5, END + 1.0))
            uw, uh, ub = text_size(ld, 'kimagine.co.uk', f_url)
            ld.text(((W - uw) / 2 - ub[0], 1000 + (1 - up) * 50 - ub[1]), 'kimagine.co.uk', font=f_url, fill=CREAM + (int(255 * up),))
            # orange underline grows
            lw = uw * ease_out_cubic(prog(t, END + 0.8, END + 1.3))
            if lw > 2:
                ld.rounded_rectangle([(W - lw) / 2, 1125, (W + lw) / 2, 1137], radius=6, fill=ORANGE + (255,))
            cp = ease_out_cubic(prog(t, END + 1.0, END + 1.4))
            cw_, chh, cb = text_size(ld, 'Shop now  ·  link in bio', f_cta)
            ld.text(((W - cw_) / 2 - cb[0], 1200 + (1 - cp) * 30 - cb[1]), 'Shop now  ·  link in bio', font=f_cta, fill=(200, 205, 215, int(255 * cp)))
            frame.paste(lay, (0, 0), lay)

        # final fade-out to ink in the last 0.25s
        fo = prog(t, DUR - 0.25, DUR)
        if fo > 0:
            frame = Image.blend(frame, Image.new('RGB', (W, H), INK), fo)

        ff.stdin.write(frame.tobytes())

    ff.stdin.close()
    if ff.wait() != 0:
        sys.exit('ffmpeg failed')


if __name__ == '__main__':
    main()
