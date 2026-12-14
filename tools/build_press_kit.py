# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Hyvän mielen pelit ry
# Licensed under the MIT License; see the LICENSE file in this folder.
# The license covers this code only, and no image that the code reads or writes.
"""Builds the GnollHack press kit.

Writes the logos, the key art and the screenshots into logos/, key-art/ and screenshots/ of
the press kit repository, a WebP preview of each into uploads/Press Kit/ of the wiki
repository, and build/GnollHack-Press-Kit.zip. The tables LOGOS, COPIES, KEY_ART and
SCREENSHOTS below set every file.

The lockup (the shield and the game name) is drawn by make_steam_store_assets.py of the wiki
repository, which this script loads as a module.

Usage:
    python build_press_kit.py --art-dir <portrait folder> --screenshots-dir <folder>
        --deck-screenshots-dir <folder> --android-screenshots <file> <file>
        --store-images-dir <folder> --developer-logos <Sound Mind Games> <Hyvän mielen pelit>
        [--gnollhack-repo C:\\hmp\\GnollHack] [--wiki-repo C:\\hmp\\GnollHackWiki]
        [--kit-repo <this repository>] [--force]
"""
import argparse
import contextlib
import hashlib
import io
import json
import os
import shutil
import sys
import zipfile

from PIL import Image

RAW_URL = "https://github.com/hyvanmielenpelit/GnollHackPressKit/raw/main/"
ZIP_NAME = "GnollHack-Press-Kit.zip"
ZIP_EXTRAS = ("README.md", "LICENSE.md")       # zipped beside the asset folders
ASSET_DIRS = ("logos", "key-art", "screenshots")

# In the wiki repository: the folder of the lockup module, and the folder of the previews
STORE_MODULE_DIR = os.path.join("uploads", "Development", "AI", "Steam Store Assets")
STORE_MODULE = "make_steam_store_assets"
PREVIEW_DIR = os.path.join("uploads", "Press Kit")

PREVIEW_WIDTH = 640                            # previews are never wider, and never upscaled
PREVIEW_WIDTH_PORTRAIT = 360                   # for images that are taller than wide
PREVIEW_QUALITY = 85
PREVIEW_LIMIT = 100 * 1024                     # bytes
BANNER = ("press-kit-banner-w960.webp", "key-art/gnollhack-key-art-ranger-3840x2160.jpg", 960)
KEY_ART_QUALITY = 95

# Rendered logo files. variant: a lockup variant of the store module; width: the file's width in px.
# on_dark: the lockup is drawn on the store art's warm near-black, with this margin (x file width)
# on every side, instead of on a transparent background.
LOGOS = [
    {"file": "logos/gnollhack-logo-horizontal.png", "variant": "horizontal", "width": 2560,
     "caption": "Horizontal logo on a transparent background"},
    {"file": "logos/gnollhack-logo-stacked.png", "variant": "stacked", "width": 1600,
     "caption": "Stacked logo on a transparent background"},
    {"file": "logos/gnollhack-logo-horizontal-on-dark.png", "variant": "horizontal", "width": 2560,
     "on_dark": 0.07, "caption": "Horizontal logo on a dark background"},
]

# Files copied unchanged: source, output file, expected pixel size, caption.
# source "shield" is the shield icon of the GnollHack repository; "developer" 0 and 1 are the
# two files of --developer-logos, in that order.
COPIES = [
    ("shield", "logos/gnollhack-icon-1240.png", (1240, 1240), "Shield icon"),
    (("developer", 0), "logos/developer/sound-mind-games-logo-512.png", (512, 512), "Sound Mind Games logo"),
    (("developer", 1), "logos/developer/hyvan-mielen-pelit-logo-558.png", (558, 558), "Hyvän mielen pelit ry logo"),
]

# Key art. The keys are those of ASSETS in the store module: art, focus, at, zoom, grade, lockup.
# Every entry has a lockup: a portrait is never written without it.
KEY_ART = [
    {"name": "ranger", "file": "key-art/gnollhack-key-art-ranger-3840x2160.jpg", "size": (3840, 2160),
     "art": "WomanRanger", "at": (0.25, 0.26), "zoom": 1.05,
     "grade": {"side": ("right", 0.62, 215), "edges": (50, 120, 30, 0)},
     "lockup": {"variant": "stacked", "width": 1480, "center": (0.752, 0.5), "shield": 2.3},
     "caption": "Key art with a ranger, 3840×2160"},
    {"name": "dwarf", "file": "key-art/gnollhack-key-art-dwarf-1920x1080.jpg", "size": (1920, 1080),
     "art": "DwarfWarrior", "at": (0.76, 0.47), "zoom": 1.0,
     "grade": {"side": ("left", 0.66, 235), "edges": (60, 110, 0, 40)},
     "lockup": {"variant": "stacked", "width": 900, "center": (0.3, 0.5), "shield": 2.2},
     "caption": "Key art with a dwarf warrior, 1920×1080"},
    {"name": "square", "file": "key-art/gnollhack-key-art-square-1080x1080.jpg", "size": (1080, 1080),
     "art": "WomanRanger", "focus": (0.43, 0.235), "at": (0.5, 0.235), "zoom": 1.0,
     "grade": {"side": ("bottom", 0.6, 245), "edges": (50, 0, 40, 40)},
     "lockup": {"variant": "stacked", "width": 640, "center": (0.5, 0.775), "shield": 1.9},
     "caption": "Square key art for social posts, 1080×1080"},
]

# Screenshots, copied bit for bit: source, source file name, output file, caption.
# source: "desktop" (the PNG subfolder of --screenshots-dir), "deck" (--deck-screenshots-dir),
# "android" (the file of --android-screenshots with this name), "store" (--store-images-dir).
SCREENSHOTS = [
    ("desktop", "ss_7d61f86acb3802e4fa77b901089814576fb807b9.png", "screenshots/gnollhack-screenshot-01-dragons.png",
     "A red dragon and a green dragon attack beside a river of lava"),
    ("desktop", "ss_5b6efeff4fd42ef61c0747ba8ebe183abc3d285b.png", "screenshots/gnollhack-screenshot-02-oracle.png",
     "The Oracle answers a consultation among her fountains"),
    ("desktop", "ss_8a50c5d7c421dcaf7fbf21e12d4221dc21eb35c6.png", "screenshots/gnollhack-screenshot-03-boulder-puzzle.png",
     "A boulder puzzle, with the damage of each hit in the message log"),
    ("desktop", "ss_c1610a38d5fd4825af5de19262b6401e165928ca.png", "screenshots/gnollhack-screenshot-04-cave-fight.png",
     "A fight in a cave among gnomes, dwarves, and ghouls"),
    ("desktop", "ss_20e5d5a6a4ab5db54f8f48dcb488a01130d3f53f.png", "screenshots/gnollhack-screenshot-05-plains-battle.png",
     "A battle on an open plain, with the companions' hit points at the top left"),
    ("deck", "steamdeck-screenshot-1.jpg", "screenshots/gnollhack-steam-deck-01.jpg",
     "The radial command menu of the controller interface on a Steam Deck"),
    ("deck", "steamdeck-screenshot-2.jpg", "screenshots/gnollhack-steam-deck-02.jpg",
     "Play on a Steam Deck, with the button hints at the bottom"),
    ("android", "Screenshot_20261214_220217.jpg", "screenshots/gnollhack-android-01.jpg",
     "The start of a game on an Android phone: The hermit greets a Monk at the entrance to the Dungeons of Doom"),
    ("android", "gnollhack_android_screenshot.jpg", "screenshots/gnollhack-android-02.jpg",
     "A Samurai in a town on an Android phone, just after killing a gnome"),
    ("store", "GH_APPSTORE_ASSETS_SCREENCAP_001.png", "screenshots/store-images/gnollhack-store-portrait-01.png",
     "Plan Your Next Move"),
    ("store", "GH_APPSTORE_ASSETS_SCREENCAP_002.png", "screenshots/store-images/gnollhack-store-portrait-02.png",
     "Solve Rewarding Puzzles"),
    ("store", "GH_APPSTORE_ASSETS_SCREENCAP_003.png", "screenshots/store-images/gnollhack-store-portrait-03.png",
     "Perfect Your Equipment"),
    ("store", "GH_APPSTORE_ASSETS_SCREENCAP_004.png", "screenshots/store-images/gnollhack-store-portrait-04.png",
     "Embrace the Challenge"),
    ("store", "GH_APPSTORE_ASSETS_SCREENCAP_005.png", "screenshots/store-images/gnollhack-store-landscape-01.png",
     "Utilize the Right Tools"),
    ("store", "GH_APPSTORE_ASSETS_SCREENCAP_006.png", "screenshots/store-images/gnollhack-store-landscape-02.png",
     "Research to Survive"),
    ("store", "GH_APPSTORE_ASSETS_SCREENCAP_007.png", "screenshots/store-images/gnollhack-store-landscape-03.png",
     "Expect the Unexpected"),
    ("store", "GH_APPSTORE_ASSETS_SCREENCAP_008.png", "screenshots/store-images/gnollhack-store-landscape-04.png",
     "Explore and Discover"),
]


def load_store_module(wiki_repo):
    """Returns the lockup module of the wiki repository."""
    folder = os.path.join(wiki_repo, STORE_MODULE_DIR)
    if not os.path.isfile(os.path.join(folder, STORE_MODULE + ".py")):
        raise SystemExit("The lockup module %s.py is not in %s; give the wiki repository with --wiki-repo"
                         % (STORE_MODULE, folder))
    sys.path.insert(0, folder)
    sys.dont_write_bytecode = True     # no __pycache__ in the wiki repository
    return __import__(STORE_MODULE)


def strict(func, *args, **kwargs):
    """Calls a function of the store module, and stops on any warning it prints."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        result = func(*args, **kwargs)
    if "WARNING" in out.getvalue():
        raise SystemExit(out.getvalue().strip())
    return result


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def copy_exact(src, dst):
    """Copies a file bit for bit and verifies the copy."""
    if not os.path.isfile(src):
        raise SystemExit("Missing source file: " + src)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copyfile(src, dst)
    if sha256(src) != sha256(dst):
        raise SystemExit("The copy differs from its source: " + dst)


def make_logo(store, lockup, spec):
    """Renders one logo file: the lockup with its shadow, trimmed, exactly spec width wide."""
    inner = spec["width"]
    margin = round(spec.get("on_dark", 0) * spec["width"])
    if margin:
        inner -= 2 * margin
    logo = strict(store.make_logo, lockup, {"size": (inner, None), "lockup": {"variant": spec["variant"], "width": inner}})
    if not margin:
        return logo
    base = Image.new("RGBA", (spec["width"], logo.height + 2 * margin), store.SHADE + (255,))
    base.alpha_composite(logo, (margin, margin))
    return base.convert("RGB")


def make_key_art(store, lockup, spec, art_dir):
    """Renders one key art image: the graded portrait with the lockup on it."""
    art, face_box = store.place_art(art_dir, spec)
    base = store.grade(art, spec["grade"])
    strict(store.place_lockup, base, lockup, spec["lockup"], face_box, spec["name"])
    return base.convert("RGB")


def write_preview(src, preview_dir, width=None, name=None):
    """Writes the WebP preview of an image; returns its file name.

    The preview is at most width px wide: by default PREVIEW_WIDTH, or PREVIEW_WIDTH_PORTRAIT
    for an image that is taller than wide.
    """
    with Image.open(src) as im:
        alpha = im.mode in ("RGBA", "LA") and im.getchannel("A").getextrema()[0] < 255
        im = im.convert("RGBA" if alpha else "RGB")
        width = width or (PREVIEW_WIDTH_PORTRAIT if im.height > im.width else PREVIEW_WIDTH)
        w = min(width, im.width)
        if w != im.width:
            im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
        name = name or "%s-w%d.webp" % (os.path.splitext(os.path.basename(src))[0], w)
        im.save(os.path.join(preview_dir, name), "WEBP", quality=PREVIEW_QUALITY, method=6)
    return name


def source_path(args, source, name):
    """Returns the path of a screenshot source file."""
    if source == "desktop":
        return os.path.join(args.screenshots_dir, "PNG", name)
    if source == "deck":
        return os.path.join(args.deck_screenshots_dir, name)
    if source == "store":
        return os.path.join(args.store_images_dir, name)
    matches = [p for p in args.android_screenshots if os.path.basename(p) == name]
    if len(matches) != 1:
        raise SystemExit("--android-screenshots must name the file " + name)
    return matches[0]


def files_under(root, folders):
    """Returns the files under the given folders of root, as paths relative to root with forward slashes."""
    found = set()
    for folder in folders:
        for base, _, names in os.walk(os.path.join(root, folder)):
            for n in names:
                found.add(os.path.relpath(os.path.join(base, n), root).replace(os.sep, "/"))
    return found


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    parser = argparse.ArgumentParser(description="Builds the GnollHack press kit.")
    parser.add_argument("--art-dir", required=True, help="folder with the portrait PNG files")
    parser.add_argument("--screenshots-dir", required=True, help="folder whose PNG subfolder holds the desktop screenshots")
    parser.add_argument("--deck-screenshots-dir", required=True, help="folder with the Steam Deck screenshots")
    parser.add_argument("--android-screenshots", required=True, nargs=2, metavar="FILE", help="the two Android screenshots")
    parser.add_argument("--store-images-dir", required=True, help="folder with the store images for phones and tablets")
    parser.add_argument("--developer-logos", required=True, nargs=2, metavar="FILE",
                        help="the Sound Mind Games logo, then the Hyvän mielen pelit ry logo")
    parser.add_argument("--gnollhack-repo", default=r"C:\hmp\GnollHack", help="GnollHack repository, for the shield")
    parser.add_argument("--wiki-repo", default=r"C:\hmp\GnollHackWiki", help="GnollHackWiki repository, for the lockup code and the previews")
    parser.add_argument("--kit-repo", default=os.path.dirname(here), help="press kit repository (default: this script's)")
    parser.add_argument("--force", action="store_true", help="overwrite existing output files")
    args = parser.parse_args()

    store = load_store_module(args.wiki_repo)
    kit = os.path.abspath(args.kit_repo)
    preview_dir = os.path.join(args.wiki_repo, PREVIEW_DIR)
    zip_path = os.path.join(kit, "build", ZIP_NAME)

    assets = ([(s["file"], s["caption"]) for s in LOGOS] + [(c[1], c[3]) for c in COPIES]
              + [(s["file"], s["caption"]) for s in KEY_ART] + [(s[2], s[3]) for s in SCREENSHOTS])
    listed = [a[0] for a in assets]
    if len(set(listed)) != len(listed):
        raise SystemExit("An output file is listed twice")
    for spec in KEY_ART:
        if "lockup" not in spec:
            raise SystemExit(spec["name"] + ": key art without a lockup is never written")
        if not os.path.isfile(os.path.join(args.art_dir, spec["art"] + ".png")):
            raise SystemExit("Missing portrait: " + os.path.join(args.art_dir, spec["art"] + ".png"))
    existing = [f for f in listed if os.path.exists(os.path.join(kit, f))]
    if existing and not args.force:
        raise SystemExit("These outputs exist; use --force to overwrite them:\n  " + "\n  ".join(existing))
    for folder in ASSET_DIRS + (os.path.join("logos", "developer"), os.path.join("screenshots", "store-images"), "build"):
        os.makedirs(os.path.join(kit, folder), exist_ok=True)
    os.makedirs(preview_dir, exist_ok=True)

    lockup = store.Lockup(args.gnollhack_repo)
    for spec in LOGOS:
        make_logo(store, lockup, spec).save(os.path.join(kit, spec["file"]))
    for source, out, size, _ in COPIES:
        src = os.path.join(args.gnollhack_repo, store.SHIELD) if source == "shield" else args.developer_logos[source[1]]
        copy_exact(src, os.path.join(kit, out))
        with Image.open(os.path.join(kit, out)) as im:
            if im.size != size:
                raise SystemExit("%s is %dx%d, not %dx%d; check the order of --developer-logos"
                                 % (out, im.width, im.height, size[0], size[1]))
    for spec in KEY_ART:
        img = make_key_art(store, lockup, spec, args.art_dir)
        if img.size != spec["size"]:
            raise SystemExit(spec["name"] + ": wrong size")
        img.save(os.path.join(kit, spec["file"]), quality=KEY_ART_QUALITY, subsampling=0, optimize=True)
    for source, name, out, _ in SCREENSHOTS:
        copy_exact(source_path(args, source, name), os.path.join(kit, out))

    errors = []
    manifest = []
    previews = set()
    for rel, caption in assets:
        path = os.path.join(kit, rel)
        if not os.path.isfile(path):
            errors.append("Missing: " + rel)
            continue
        preview = write_preview(path, preview_dir)
        previews.add(preview)
        with Image.open(path) as im:
            width, height = im.size
        manifest.append({"file": rel, "width": width, "height": height, "bytes": os.path.getsize(path),
                         "url": RAW_URL + rel, "caption": caption, "preview": preview,
                         "preview_bytes": os.path.getsize(os.path.join(preview_dir, preview))})
    banner = write_preview(os.path.join(kit, BANNER[1]), preview_dir, BANNER[2], BANNER[0])
    previews.add(banner)

    for rel in sorted(files_under(kit, ASSET_DIRS) - set(listed)):
        errors.append("Not in the tables: " + rel)
    for name in sorted(set(os.listdir(preview_dir)) - previews):
        errors.append("Preview not in the tables: " + os.path.join(preview_dir, name))
    for name in sorted(previews):
        size = os.path.getsize(os.path.join(preview_dir, name))
        if size > PREVIEW_LIMIT:
            errors.append("Preview over %d KB: %s (%.1f KB)" % (PREVIEW_LIMIT // 1024, name, size / 1024))
    for extra in ZIP_EXTRAS:
        if not os.path.isfile(os.path.join(kit, extra)):
            errors.append("Missing: " + extra)
    if errors:
        raise SystemExit("\n".join(errors))

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for rel in list(ZIP_EXTRAS) + sorted(listed):
            z.write(os.path.join(kit, rel), rel)
    with zipfile.ZipFile(zip_path) as z:
        if sorted(z.namelist()) != sorted(list(ZIP_EXTRAS) + listed):
            raise SystemExit("The ZIP does not hold the files of the tables")
    with open(os.path.join(kit, "build", "manifest.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1)

    for m in manifest:
        print("%-66s %5dx%-5d %9d  %s" % (m["file"], m["width"], m["height"], m["bytes"], m["url"]))
    print()
    for name in sorted(previews):
        print("preview  %-58s %6.1f KB" % (name, os.path.getsize(os.path.join(preview_dir, name)) / 1024))
    print()
    print("%s  %d files  %.1f MB" % (zip_path, len(listed) + len(ZIP_EXTRAS), os.path.getsize(zip_path) / 1048576))


if __name__ == "__main__":
    sys.exit(main())
