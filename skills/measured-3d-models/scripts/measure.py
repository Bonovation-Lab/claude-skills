"""Measure a reference picture, and grade a model's outline against it.

  python measure.py trace REF.png --out DIR --height 1.2 --views front,side,back      (figures from left to right, "skip" to leave one out)
  python measure.py check --ref DIR --render RENDER_DIR --out DIR                     (needs sil_<view>.png from shoot.py)

Needs numpy, pillow, scipy. The idea of a registered outline check with width slices was inspired by
blender-image-to-3d (Majid Manzarpour, MIT) and reference-modeling (Colin Urban, MIT). The code here is our own.
"""
import argparse
import glob
import json
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as nd

SLICES = 20


def font(size=16):
    try:
        return ImageFont.load_default(size)
    except TypeError:
        return ImageFont.load_default()


def load_rgba(path):
    return np.asarray(Image.open(path).convert("RGBA")).astype(np.float32)


def subject_mask(img, tol=60.0, bg=None, shadows=True):
    """Subject pixels: alpha when the image has transparency, else pixels far from the background colour.
    Background = median of the border pixels (concept sheets sit on a plain paper colour). Soft floor shadows are
    close to the paper colour and fall under the tolerance."""
    a = img[..., 3]
    if a.min() < 250:
        m = a > 127
    else:
        rgb = img[..., :3]
        if bg is None:
            border = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]])
            bg = np.median(border, axis=0)
        dist = np.linalg.norm(rgb - np.asarray(bg, np.float32), axis=-1)
        m = dist > tol
        if shadows:
            # Concept sheets have an ink outline. Flood the background in from the border through paper-like AND
            # floor-shadow-like pixels (greyish, not dark); the flood stops at the ink line, so a white face or a
            # light armour highlight on the silhouette edge stays inside the figure while the shadows go out.
            mx, mn = rgb.max(-1), rgb.min(-1)
            shadowish = ((mx - mn) / np.maximum(mx, 1) < 0.16) & (rgb.mean(-1) > 115)
            cand = (dist <= tol) | shadowish
            lab, _ = nd.label(cand)
            edge = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
            flood = ~np.isin(lab, edge[edge > 0])
            # where the ink line has a gap the flood leaks into grey armour: keep what the plain colour rule keeps
            plain = m & ~(((mx - mn) / np.maximum(mx, 1) < 0.12) & (rgb.mean(-1) > 165))
            m = flood | plain
            # light highlight strips along the outline leave thin channels that stop the hole fill: close them
            m = nd.binary_closing(m, iterations=3) | m
    m = nd.binary_opening(m, iterations=1)
    m = nd.binary_fill_holes(m)
    return m


def keep_big(m, min_frac=0.002):
    lab, n = nd.label(m)
    if n == 0:
        return m
    sizes = nd.sum(m, lab, range(1, n + 1))
    keep = [i + 1 for i, s in enumerate(sizes) if s >= min_frac * m.size]
    return np.isin(lab, keep)


def split_panels(m, gap=6):
    """Column ranges of the separate figures of a turnaround (runs of empty columns split them)."""
    cols = m.any(axis=0)
    runs, start, empty = [], None, 0
    for x, c in enumerate(cols):
        if c:
            if start is None:
                start = x
            empty = 0
        elif start is not None:
            empty += 1
            if empty >= gap:
                runs.append((start, x - empty + 1))
                start, empty = None, 0
    if start is not None:
        runs.append((start, len(cols)))
    return [r for r in runs if r[1] - r[0] > 8]


def bbox(m):
    ys, xs = np.nonzero(m)
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def trace_outline(m):
    """Outer boundary of the largest blob, as (x, y) pixel corners in order (Moore neighbour tracing)."""
    lab, n = nd.label(m)
    if n == 0:
        return []
    sizes = nd.sum(m, lab, range(1, n + 1))
    blob = lab == (int(np.argmax(sizes)) + 1)
    p = np.pad(blob, 1)
    ys, xs = np.nonzero(p)
    start = (ys.min(), xs[ys == ys.min()].min())
    nbr = [(-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1)]
    pts, cur, d = [start], start, 6
    for _ in range(4 * p.size):
        for k in range(8):
            dd = (d + k) % 8
            ny, nx = cur[0] + nbr[dd][0], cur[1] + nbr[dd][1]
            if p[ny, nx]:
                cur = (ny, nx)
                d = (dd + 5) % 8
                break
        if cur == start:
            break
        pts.append(cur)
    return [(x - 1 + 0.5, y - 1 + 0.5) for y, x in pts]


def simplify(pts, eps):
    """Douglas-Peucker."""
    if len(pts) < 3:
        return pts
    a = np.asarray(pts, float)

    def rec(i, j):
        if j <= i + 1:
            return [i]
        seg = a[j] - a[i]
        L = np.hypot(*seg) or 1e-9
        r = a[i + 1:j] - a[i]
        d = np.abs(seg[0] * r[:, 1] - seg[1] * r[:, 0]) / L
        k = int(np.argmax(d))
        if d[k] > eps:
            return rec(i, i + 1 + k) + rec(i + 1 + k, j)
        return [i]

    idx = rec(0, len(a) - 1) + [len(a) - 1]
    return [tuple(a[i]) for i in idx]


def palette(img, m, k=8):
    from scipy.cluster.vq import kmeans2
    px = img[..., :3][m]
    if len(px) > 40000:
        px = px[np.random.default_rng(1).choice(len(px), 40000, replace=False)]
    cent, lab = kmeans2(px, k, seed=1, minit="++")
    share = np.bincount(lab, minlength=k) / len(lab)
    order = np.argsort(-share)
    return [{"hex": "%02X%02X%02X" % tuple(int(c) for c in np.clip(cent[i], 0, 255)), "share": round(float(share[i]), 3)}
            for i in order if share[i] > 0.005]


def slices(m, axis, ground, mpp, n=SLICES):
    """Width and centre in metres of n height slices, top to bottom."""
    _, y0, _, _ = bbox(m)
    out = []
    for i in range(n):
        a, b = int(y0 + (ground - y0) * i / n), int(y0 + (ground - y0) * (i + 1) / n)
        xs = np.nonzero(m[a:max(b, a + 1)].any(axis=0))[0]
        z = (ground - (a + b) / 2) * mpp
        if len(xs):
            out.append({"z": round(z, 3), "width": round(float(xs.max() - xs.min() + 1) * mpp, 3),
                        "centre": round(float((xs.max() + xs.min()) / 2 - axis) * mpp, 3)})
        else:
            out.append({"z": round(z, 3), "width": 0.0, "centre": 0.0})
    return out


def trace(a):
    img = load_rgba(a.ref)
    m = keep_big(subject_mask(img, a.tol))
    os.makedirs(a.out, exist_ok=True)
    names, panels = a.views.split(","), split_panels(m)
    cnt = m.sum(axis=0)
    while len(panels) < len(names):      # figures that touch: cut the widest one at its thinnest column
        i = max(range(len(panels)), key=lambda k: panels[k][1] - panels[k][0])
        c0, c1 = panels[i]
        lo, hi = c0 + (c1 - c0) // 5, c1 - (c1 - c0) // 5
        cut = lo + int(np.argmin(cnt[lo:hi]))
        panels[i:i + 1] = [(c0, cut), (cut, c1)]
    if len(panels) != len(names):
        raise SystemExit(f"{len(panels)} figures found, {len(names)} names given: fix --views (use skip) or --tol")
    guide = Image.fromarray(img.astype(np.uint8)).convert("RGB")
    g = ImageDraw.Draw(guide)
    for (c0, c1), name in zip(panels, names):
        if name == "skip":
            continue
        pm = np.zeros_like(m)
        pm[:, c0:c1] = m[:, c0:c1]
        x0, y0, x1, ground = bbox(pm)
        mpp = a.height / (ground - y0)
        rows = [np.nonzero(pm[y])[0] for y in range(y0 + (ground - y0) // 5, ground - (ground - y0) // 5)]
        axis = float(np.median([(r.min() + r.max()) / 2 for r in rows if len(r)]))
        Image.fromarray((pm * 255).astype(np.uint8)).save(os.path.join(a.out, f"{name}_mask.png"))
        cal = {"view": name, "size": [m.shape[1], m.shape[0]], "m_per_px": mpp, "axis_col": axis, "ground_row": ground,
               "height_m": a.height, "width_m": round((x1 - x0) * mpp, 3), "slices_top_to_bottom": slices(pm, axis, ground, mpp),
               "outline_m": [(round((x - axis) * mpp, 3), round((ground - y) * mpp, 3)) for x, y in simplify(trace_outline(pm), 2.0)],
               "colours": palette(img, pm)}
        with open(os.path.join(a.out, f"{name}.json"), "w") as f:
            json.dump(cal, f, indent=1)
        g.rectangle([x0, y0, x1, ground], outline=(255, 0, 140), width=3)
        g.line([axis, y0, axis, ground], fill=(0, 160, 255), width=2)
        for i in range(1, SLICES):
            yy = y0 + (ground - y0) * i / SLICES
            g.line([x0, yy, x1, yy], fill=(255, 0, 140), width=1)
        g.text((x0, max(0, y0 - 24)), name, fill=(255, 0, 140), font=font(18))
        print(f"{name}: {cal['width_m']} m wide, {a.height} m high, colours " + " ".join(p["hex"] for p in cal["colours"][:6]))
    guide.save(os.path.join(a.out, "guide.png"))
    print("look at", os.path.join(a.out, "guide.png"))


def check(a):
    os.makedirs(a.out, exist_ok=True)
    result = {}
    for f in sorted(glob.glob(os.path.join(a.ref, "*.json"))):
        c = json.load(open(f))
        v = c["view"]
        shot = os.path.join(a.render, f"sil_{v}.png")
        if not os.path.exists(shot):
            print(f"{v}: no {shot}, skipped")
            continue
        ref = np.asarray(Image.open(os.path.join(a.ref, f"{v}_mask.png")).convert("L")) > 127
        ren = load_rgba(shot)[..., 3] > 127
        if not ren.any():
            print(f"{v}: the render is empty")
            continue
        score = float((ref & ren).sum() / (ref | ren).sum())
        full = np.zeros_like(ren)      # same height slices as the drawing, so a model that is too tall shows up too
        full[:] = ren
        notes = []
        _, y0, _, _ = bbox(ref)
        for i, r in enumerate(c["slices_top_to_bottom"]):
            p, q = int(y0 + (c["ground_row"] - y0) * i / SLICES), int(y0 + (c["ground_row"] - y0) * (i + 1) / SLICES)
            xs = np.nonzero(full[p:q].any(axis=0))[0]
            w = (xs.max() - xs.min() + 1) * c["m_per_px"] if len(xs) else 0.0
            mid = ((xs.max() + xs.min()) / 2 - c["axis_col"]) * c["m_per_px"] if len(xs) else 0.0
            where = f"{i * 5}-{i * 5 + 5} % from the top (z {r['z']:.2f} m)"
            d = w - r["width"]
            if abs(d) > 0.02 * c["height_m"]:
                notes.append((abs(d), f"{where}: too {'wide' if d > 0 else 'narrow'} by {abs(d):.2f} m"))
            s = mid - r["centre"]
            if w and r["width"] and abs(s) > 0.02 * c["height_m"]:
                notes.append((abs(s), f"{where}: sits {abs(s):.2f} m too far to the image {'right' if s > 0 else 'left'}"))
        dh = (bbox(ref)[1] - bbox(ren)[1]) * c["m_per_px"]
        if abs(dh) > 0.02 * c["height_m"]:
            notes.append((9, f"too {'tall' if dh > 0 else 'short'} by {abs(dh):.2f} m"))
        notes = [t for _, t in sorted(notes, key=lambda n: -n[0])][:6]
        ov = np.full(ref.shape + (3,), 255, np.uint8)
        ov[ref & ren], ov[ref & ~ren], ov[~ref & ren] = (150, 150, 150), (230, 40, 60), (20, 170, 220)
        x0, t, x1, b = bbox(ref | ren)
        pic = Image.fromarray(ov[max(0, t - 30):b + 10, max(0, x0 - 10):x1 + 10])
        ImageDraw.Draw(pic).text((6, 4), f"{v}  {score * 100:.0f} %", fill=(0, 0, 0), font=font(20))
        pic.save(os.path.join(a.out, f"check_{v}.png"))
        result[v] = {"overlap": round(score, 3), "biggest_differences": notes}
        print(f"{v}: overlap {score:.3f}")
        for n in notes:
            print("   -", n)
    if result:
        print("mean overlap", round(sum(r["overlap"] for r in result.values()) / len(result), 3))
    with open(os.path.join(a.out, "check.json"), "w") as f:
        json.dump(result, f, indent=1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("trace")
    p.add_argument("ref")
    p.add_argument("--out", required=True)
    p.add_argument("--height", type=float, required=True, help="real height in metres")
    p.add_argument("--views", required=True, help="front,side,back from left to right; skip leaves one out")
    p.add_argument("--tol", type=float, default=60, help="how far from the background colour the figure starts")
    p.set_defaults(run=trace)
    p = sp.add_parser("check")
    p.add_argument("--ref", required=True)
    p.add_argument("--render", required=True)
    p.add_argument("--out", required=True)
    p.set_defaults(run=check)
    a = ap.parse_args()
    a.run(a)
