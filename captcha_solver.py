from PIL import Image, ImageStat
import numpy as np
import io
import requests
import math

GRID_CATEGORIES = {
    "traffic": (220, 30, 30),
    "car": (40, 90, 220),
    "bicycle": (20, 170, 20),
    "bus": (255, 140, 0),
    "crosswalk": (130, 40, 170)
}

def average_color(tile):
    stat = ImageStat.Stat(tile)
    return tuple(stat.mean)

def color_distance(a, b):
    return math.sqrt((a[0]-b[0])**2 + (a[1]-b[1])**2 + (a[2]-b[2])**2)

def solve_grid_bytes(img_bytes, target_category):
    """
    Determine which tiles match the target category by classifying each tile
    to the closest category color and checking equality to target_category.
    Returns a list of flattened indexes (0..N-1) of tiles that match.
    """
    img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    w, h = img.size
    tw, th = w // tiles, h // tiles

    matches = []
    for r in range(tiles):
        for c in range(tiles):
            box = (c*tw, r*th, (c+1)*tw, (r+1)*th)
            tile = img.crop(box)
            avg = average_color(tile)
            best_cat = None
            best_dist = 1e9
            for cat, col in GRID_CATEGORIES.items():
                d = color_distance(avg, col)
                if d < best_dist:
                    best_dist = d
                    best_cat = cat
            if best_cat == target_category:
                matches.append(r * tiles + c)
    if not matches:
        target_col = GRID_CATEGORIES.get(target_category, None)
        if target_col is not None:
            best = (None, 1e9)
            for r in range(tiles):
                for c in range(tiles):
                    box = (c*tw, r*th, (c+1)*tw, (r+1)*th)
                    tile = img.crop(box)
                    avg = average_color(tile)
                    d = color_distance(avg, target_col)
                    if d < best[1]:
                        best = (r*tiles + c, d)
            if best[0] is not None:
                matches = [best[0]]
    return matches

def solve_puzzle_bytes(img_bytes, piece_width_hint=60):
    """
    Estimate the left X coordinate of the target slot (where the piece should be placed).
    Approach:
      - Convert to grayscale and identify 'dark' pixels (the slot is drawn as a dark outline).
      - For each column compute count of dark pixels.
      - Slide a window of width ~= piece_width_hint and pick the window with the highest dark pixel count.
      - Return the left x index of that window.
    Returns: integer x (pixel offset).
    """
    img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    arr = np.array(img)
    h, w, _ = arr.shape
    lum = (0.299*arr[:,:,0] + 0.587*arr[:,:,1] + 0.114*arr[:,:,2]).astype(np.uint8)
    dark_mask = lum < 90
    col_dark_counts = dark_mask.sum(axis=0) 
    win_w = int(piece_width_hint)
    if win_w <= 0 or win_w >= w:
        win_w = max(40, min(80, w//4))
    cumsum = np.concatenate(([0], np.cumsum(col_dark_counts)))
    window_sums = cumsum[win_w:] - cumsum[:-win_w]
    if len(window_sums) == 0:
        return 0
    best_index = int(np.argmax(window_sums))
    slot_x = best_index
    slot_x = max(0, min(w-1, slot_x))
    return slot_x

def download_image_bytes(url):
    r = requests.get(url, timeout=10)
    r.raise_for_status()
    return r.content

def solve_from_url(url, ctype, target=None):
    image_bytes = download_image_bytes(url)
    if ctype == "grid":
        if target is None:
            # fallback target
            target = "traffic"
        selected = solve_grid_bytes(image_bytes, target)
        return {"selected": selected}
    else:
        offset = solve_puzzle_bytes(image_bytes)
        return {"offset": int(offset)}
