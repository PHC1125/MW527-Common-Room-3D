import os
import numpy as np
import bpy


def _save_and_load_rgba(name, rgba_uint8, tex_dir):
    """Save an HxWx4 uint8 numpy array (top-down) to PNG and load/pack in Blender."""
    os.makedirs(tex_dir, exist_ok=True)
    filepath = os.path.join(tex_dir, f"{name}.png")
    h, w, _ = rgba_uint8.shape
    img = bpy.data.images.new(name=name, width=w, height=h, alpha=True)
    flipped = np.flipud(rgba_uint8).astype(np.float32) / 255.0
    img.pixels.foreach_set(flipped.ravel())
    img.filepath_raw = filepath
    img.file_format = 'PNG'
    img.save()
    img.pack()
    return img


def generate_frosted_stripes_png(tex_dir):
    """Horizontal frosted privacy glass stripes matching MW 527 glass partitions."""
    w, h = 256, 1024
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    zs = np.linspace(2.35, 0.0, h)
    for r, z in enumerate(zs):
        in_band = 0.24 <= z <= 2.04
        phase = (z * 21.5) % 1.0
        is_frosted = in_band and (phase >= 0.30)
        if is_frosted:
            rgba[r, :, 0] = 196
            rgba[r, :, 1] = 212
            rgba[r, :, 2] = 206
            rgba[r, :, 3] = 188
        else:
            rgba[r, :, 0] = 112
            rgba[r, :, 1] = 152
            rgba[r, :, 2] = 144
            rgba[r, :, 3] = 68
    return _save_and_load_rgba("tex_frosted_stripes", rgba, tex_dir)


def generate_terrazzo_floor(tex_dir):
    """Light warm-grey speckled terrazzo/vinyl tile matching HKU Meng Wah floors."""
    size = 1024
    rng = np.random.default_rng(101)
    img = np.zeros((size, size, 4), dtype=np.uint8)
    # Base warm light-grey tone calibrated for AgX Cycles lighting (no floor blowout)
    img[:, :, 0] = 186
    img[:, :, 1] = 184
    img[:, :, 2] = 178
    img[:, :, 3] = 255

    # Soft tonal cloud variation
    n_low = rng.integers(-6, 7, size=(size // 16, size // 16), dtype=np.int16)
    cloud = np.repeat(np.repeat(n_low, 16, axis=0), 16, axis=1)
    for c in range(3):
        img[:, :, c] = np.clip(img[:, :, c].astype(np.int16) + cloud, 0, 255).astype(np.uint8)

    # Fine speckles (warm grey, charcoal, pale beige)
    palette = [
        (165, 164, 158),
        (140, 138, 134),
        (192, 188, 178),
        (110, 112, 110),
        (205, 200, 192),
    ]
    n_chips = 18000
    ys = rng.integers(0, size, size=n_chips)
    xs = rng.integers(0, size, size=n_chips)
    radii = rng.integers(1, 3, size=n_chips)
    cols = rng.integers(0, len(palette), size=n_chips)
    for i in range(n_chips):
        y, x, r = int(ys[i]), int(xs[i]), int(radii[i])
        col = palette[int(cols[i])]
        img[max(0, y - r):min(size, y + r), max(0, x - r):min(size, x + r), :3] = col

    # Subtle vinyl sheet weld seam line
    img[:, 0:2, :3] = (176, 174, 168)
    img[:, size // 2:size // 2 + 2, :3] = (182, 180, 174)
    return _save_and_load_rgba("tex_terrazzo_albedo", img, tex_dir)


def generate_light_oak_wood(tex_dir):
    """Warm light-oak laminate vertical grain for pantry cabinets, bookshelf & cubby."""
    w, h = 512, 512
    rng = np.random.default_rng(202)
    y = np.linspace(0, 1, h)[:, None]
    x = np.linspace(0, 1, w)[None, :]
    grain = (
        np.sin(x * 85.0 + np.sin(y * 8.0) * 1.6) * 0.45
        + np.sin(x * 210.0 + np.cos(y * 14.0) * 0.8) * 0.25
        + rng.normal(0, 0.12, size=(h, w))
    )
    img = np.zeros((h, w, 4), dtype=np.uint8)
    img[:, :, 0] = np.clip(198 + grain * 14, 0, 255).astype(np.uint8)
    img[:, :, 1] = np.clip(164 + grain * 13, 0, 255).astype(np.uint8)
    img[:, :, 2] = np.clip(124 + grain * 11, 0, 255).astype(np.uint8)
    img[:, :, 3] = 255
    return _save_and_load_rgba("tex_light_oak_wood", img, tex_dir)


def generate_dark_wood_door(tex_dir):
    """Rich dark-walnut vertical veneer for the entry door."""
    w, h = 512, 512
    rng = np.random.default_rng(303)
    y = np.linspace(0, 1, h)[:, None]
    x = np.linspace(0, 1, w)[None, :]
    grain = (
        np.sin(x * 120.0 + np.sin(y * 6.0) * 1.2) * 0.5
        + np.sin(x * 290.0 + np.cos(y * 10.0) * 0.7) * 0.25
        + rng.normal(0, 0.10, size=(h, w))
    )
    img = np.zeros((h, w, 4), dtype=np.uint8)
    img[:, :, 0] = np.clip(62 + grain * 10, 0, 255).astype(np.uint8)
    img[:, :, 1] = np.clip(40 + grain * 8, 0, 255).astype(np.uint8)
    img[:, :, 2] = np.clip(30 + grain * 6, 0, 255).astype(np.uint8)
    img[:, :, 3] = 255
    return _save_and_load_rgba("tex_dark_wood_door", img, tex_dir)


def generate_countertop_speckle(tex_dir):
    """Off-white speckled Corian/laminate pantry countertop."""
    size = 512
    rng = np.random.default_rng(404)
    img = np.zeros((size, size, 4), dtype=np.uint8)
    img[:, :, :3] = (232, 228, 222)
    img[:, :, 3] = 255
    n = 9000
    ys = rng.integers(0, size, size=n)
    xs = rng.integers(0, size, size=n)
    shades = rng.integers(155, 210, size=n)
    for i in range(n):
        s = int(shades[i])
        img[ys[i], xs[i], :3] = (s, s - 2, s - 6)
    return _save_and_load_rgba("tex_countertop_speckle", img, tex_dir)


def generate_fabric_weave(name, base_rgb, tex_dir, seed=505):
    """Subtle woven upholstery micro-texture for royal-blue & dusty-rose sofas."""
    size = 256
    rng = np.random.default_rng(seed)
    yy, xx = np.indices((size, size))
    weave = ((np.sin(xx * 1.6) * np.sin(yy * 1.6)) * 6.0 + rng.normal(0, 3.0, size=(size, size)))
    img = np.zeros((size, size, 4), dtype=np.uint8)
    for c in range(3):
        img[:, :, c] = np.clip(base_rgb[c] + weave, 0, 255).astype(np.uint8)
    img[:, :, 3] = 255
    return _save_and_load_rgba(name, img, tex_dir)


def generate_notice_paper(name, tex_dir, accent_rgb=(175, 42, 42), lines=6, seed=10,
                          green_header=False, border=True):
    """Generate a realistic printed bilingual HKU A4 wall/glass notice."""
    w, h = 512, 384
    rng = np.random.default_rng(seed)
    img = np.ones((h, w, 4), dtype=np.uint8) * 244
    img[:, :, 3] = 255
    noise = rng.integers(-3, 4, size=(h, w))
    img[:, :, 0] = np.clip(245 + noise, 0, 255)
    img[:, :, 1] = np.clip(243 + noise, 0, 255)
    img[:, :, 2] = np.clip(238 + noise, 0, 255)

    if green_header:
        img[16:104, 16:w - 16, 0] = 48
        img[16:104, 16:w - 16, 1] = 132
        img[16:104, 16:w - 16, 2] = 86
        img[48:66, 86:w - 86, :3] = (242, 248, 244)
        start_y = 140
    else:
        if border:
            img[18:24, 18:w - 18, :3] = accent_rgb
            img[h - 24:h - 18, 18:w - 18, :3] = accent_rgb
            img[18:h - 18, 18:24, :3] = accent_rgb
            img[18:h - 18, w - 24:w - 18, :3] = accent_rgb
        # Small title bar / icon badge
        img[44:86, 160:w - 160, :3] = accent_rgb
        img[56:72, 192:w - 192, :3] = (246, 244, 240)
        start_y = 118

    for i in range(lines):
        y = start_y + i * 34
        if y + 12 >= h - 32:
            break
        x0 = 48
        x1 = int(w - 48 - rng.integers(10, 110))
        img[y:y + 10, x0:x1, :3] = (54, 58, 64)
        # Word gaps
        for g in range(3):
            gx = int(rng.integers(x0 + 30, max(x0 + 40, x1 - 30)))
            img[y:y + 10, gx:gx + 14, :3] = (243, 241, 236)

    # Small red prohibition circle on some pantry notices
    if not green_header and (seed % 2 == 0):
        cy, cx, rad = 162, w - 88, 34
        yy, xx = np.ogrid[:h, :w]
        dist = np.sqrt((yy - cy) ** 2 + (xx - cx) ** 2)
        ring = (dist >= rad - 6) & (dist <= rad)
        slash = (np.abs((yy - cy) + (xx - cx)) <= 5) & (dist <= rad)
        img[ring | slash, :3] = accent_rgb

    return _save_and_load_rgba(name, img, tex_dir)


def generate_caution_wet_floor(tex_dir):
    """Bright yellow HKU Caution Wet Floor A-frame sign graphic."""
    w, h = 256, 512
    img = np.zeros((h, w, 4), dtype=np.uint8)
    img[:, :, :3] = (232, 186, 22)
    img[:, :, 3] = 255

    # Black bold top header bar text blocks
    for r0, x0, x1 in [(64, 38, 218), (94, 48, 208), (124, 58, 198)]:
        img[r0:r0 + 16, x0:x1, :3] = (24, 22, 18)

    # Red warning triangle in middle
    cy, cx = 290, 128
    for r in range(180, 380):
        half = int((r - 180) * 0.48)
        if r < 200 or r > 362:
            img[r, max(0, cx - half):min(w, cx + half), :3] = (178, 28, 24)
        else:
            img[r, max(0, cx - half):max(0, cx - half + 14), :3] = (178, 28, 24)
            img[r, min(w, cx + half - 14):min(w, cx + half), :3] = (178, 28, 24)
            # Slipping stick figure silhouette
            if 260 <= r <= 345:
                if abs(r - 275) < 12:
                    img[r, cx - 10:cx + 10, :3] = (24, 22, 18)
                if 288 <= r <= 332:
                    sx = cx + int((r - 290) * 0.45) - 6
                    img[r, sx:sx + 14, :3] = (24, 22, 18)

    # Bottom caution text lines
    for r0, x0, x1 in [(410, 44, 212), (438, 60, 196)]:
        img[r0:r0 + 14, x0:x1, :3] = (24, 22, 18)

    return _save_and_load_rgba("tex_caution_wet_floor", img, tex_dir)


def generate_trash_push_label(tex_dir):
    """Dark charcoal flip-lid front with crisp white 'PUSH' lettering."""
    w, h = 256, 256
    img = np.zeros((h, w, 4), dtype=np.uint8)
    img[:, :, :3] = (46, 48, 52)
    img[:, :, 3] = 255
    # Crisp block-pixel PUSH in center
    glyphs = {
        'P': ["11110", "10001", "11110", "10000", "10000"],
        'U': ["10001", "10001", "10001", "10001", "01110"],
        'S': ["01111", "10000", "01110", "00001", "11110"],
        'H': ["10001", "10001", "11111", "10001", "10001"],
    }
    scale = 7
    word = "PUSH"
    total_w = len(word) * 5 * scale + (len(word) - 1) * scale
    x_start = (w - total_w) // 2
    y_start = (h - 5 * scale) // 2
    for idx, ch in enumerate(word):
        pat = glyphs[ch]
        ox = x_start + idx * 6 * scale
        for ry, row in enumerate(pat):
            for cx, bit in enumerate(row):
                if bit == '1':
                    y0 = y_start + ry * scale
                    x0 = ox + cx * scale
                    img[y0:y0 + scale, x0:x0 + scale, :3] = (238, 240, 242)
    return _save_and_load_rgba("tex_trash_push_label", img, tex_dir)


def generate_all_textures(tex_dir):
    """Generate and pack all procedural textures for MW 527 Common Room."""
    return {
        "frosted_stripes": generate_frosted_stripes_png(tex_dir),
        "terrazzo_albedo": generate_terrazzo_floor(tex_dir),
        "light_oak_wood": generate_light_oak_wood(tex_dir),
        "dark_wood_door": generate_dark_wood_door(tex_dir),
        "countertop_speckle": generate_countertop_speckle(tex_dir),
        "fabric_blue": generate_fabric_weave("tex_fabric_blue", (10, 46, 136), tex_dir, seed=505),
        "fabric_pink": generate_fabric_weave("tex_fabric_pink", (118, 62, 74), tex_dir, seed=606),
        "notice_switches": generate_notice_paper("tex_notice_switches", tex_dir, green_header=True, lines=3, seed=11),
        "notice_fridge": generate_notice_paper("tex_notice_fridge", tex_dir, accent_rgb=(92, 98, 108), lines=4, seed=21),
        "notice_pantry_1": generate_notice_paper("tex_notice_pantry_1", tex_dir, accent_rgb=(172, 42, 42), lines=5, seed=32),
        "notice_pantry_2": generate_notice_paper("tex_notice_pantry_2", tex_dir, accent_rgb=(140, 50, 50), lines=6, seed=43),
        "notice_glass_red": generate_notice_paper("tex_notice_glass_red", tex_dir, accent_rgb=(196, 48, 38), lines=4, seed=54),
        "caution_wet_floor": generate_caution_wet_floor(tex_dir),
        "trash_push_label": generate_trash_push_label(tex_dir),
    }
