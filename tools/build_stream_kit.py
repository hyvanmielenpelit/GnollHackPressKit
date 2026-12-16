# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Hyvän mielen pelit ry
# Licensed under the MIT License; see the LICENSE file in this folder.
# The license covers this code only, and no image that the code reads or writes.
"""Builds the GnollHack stream kit: the music credit images for streams and videos.

Writes six PNG files into stream-kit/ of the press kit repository and a WebP preview of four
of them into uploads/Stream Kit/ of the wiki repository. The track titles come from Music.md
of the wiki repository, the fonts from its .gollum/fonts/, and the logo from logos/ of the
press kit repository. Each image is an HTML page rendered by headless Chrome.

Usage:
    python build_stream_kit.py [--wiki-repo C:\\hmp\\GnollHackWiki] [--kit-repo <this repository>]
        [--chrome "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe"] [--force]
"""
import argparse
import html
import json
import os
import pathlib
import re
import string
import subprocess
import sys

from PIL import Image

RAW_URL = "https://github.com/hyvanmielenpelit/GnollHackPressKit/raw/main/"
OUT_DIR = "stream-kit"
BUILD_DIR = os.path.join("build", "stream-kit")
PREVIEW_DIR = os.path.join("uploads", "Stream Kit")
FONT_DIR = os.path.join(".gollum", "fonts")
LOGO = "logos/gnollhack-logo-horizontal.png"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

# Music.md of the wiki repository
MUSIC_PAGE = "Music.md"
COMPOSER = "Eric Matyas"
COUNT_HEADING = "Composer Credits"
TRACK_HEADING = "Where Each Track Plays"
NOT_PLAYED = "Not played"

# The text of the card, top to bottom, around the track titles
LABEL = "MUSIC"
BYLINE = "by Eric Matyas"
WEBSITE = "www.soundimage.org"
OTHER_MUSIC = "Other music by Avalkis, composed for GnollHack"
PROMOTION = "GnollHack is free on Steam, Google Play, and the App Store · gnollhack.com"

# Colors of the wiki theme
GOLD = (0xF3, 0xCE, 0x72)            # the label and the byline
TITLE = (0xED, 0xE7, 0xDB)           # the track titles and the website
NOTE = (0xC8, 0xBE, 0xAA)            # the last two lines
PANEL = (0x0E, 0x09, 0x06)           # the panel, and the background of the dark variant
PANEL_OPACITY = 0.88                 # of the panel in the transparent variant
BORDER = "rgba(212, 168, 83, 0.32)"
MIN_CONTRAST = 7.0                   # of each text color against the panel over pure white
MIN_TEXT = 22                        # CSS px
MIN_TITLE = 30                       # CSS px

PREVIEW_QUALITY = 85
PREVIEW_LIMIT = 100 * 1024           # bytes

# frame: CSS px. safe: the box that holds everything, in CSS px (left, top, right, bottom).
# columns: of the track titles. panel_width: CSS px, or None to fit the content.
# The other values are CSS px: font sizes, the line height of a title, and gaps.
LAYOUTS = {
    "landscape": {
        "frame": (1920, 1080), "safe": (96, 54, 1824, 1026), "columns": 3, "panel_width": None,
        "padding": (38, 76), "logo": 108, "label": 34, "title": 34, "line": 48, "column_gap": 72,
        "byline": 44, "website": 32, "note": 26, "gap": 22,
    },
    "portrait": {
        "frame": (1080, 1920), "safe": (90, 260, 990, 1660), "columns": 1, "panel_width": 900,
        "padding": (34, 30), "logo": 106, "label": 30, "title": 32, "line": 42, "column_gap": 0,
        "byline": 40, "website": 30, "note": 24, "gap": 16,
    },
}

# file: in stream-kit/. scale: the device scale factor of the render.
IMAGES = [
    {"file": "gnollhack-music-credits-3840x2160.png", "layout": "landscape", "variant": "transparent", "scale": 2},
    {"file": "gnollhack-music-credits-1920x1080.png", "layout": "landscape", "variant": "transparent", "scale": 1},
    {"file": "gnollhack-music-credits-1080x1920.png", "layout": "portrait", "variant": "transparent", "scale": 1},
    {"file": "gnollhack-music-credits-dark-3840x2160.png", "layout": "landscape", "variant": "dark", "scale": 2},
    {"file": "gnollhack-music-credits-dark-1920x1080.png", "layout": "landscape", "variant": "dark", "scale": 1},
    {"file": "gnollhack-music-credits-dark-1080x1920.png", "layout": "portrait", "variant": "dark", "scale": 1},
]

# Previews in the wiki repository, named <name of the image>-w<width>[-v<version>].webp.
# over: a screenshot of the kit that the transparent card is shown on, center-cropped to the frame.
# version: raised when the content of a preview changes, because uploads are cached by name.
PREVIEWS = [
    {"image": "gnollhack-music-credits-1920x1080.png", "width": 640, "version": 1,
     "over": "screenshots/gnollhack-screenshot-04-cave-fight.png"},
    {"image": "gnollhack-music-credits-1080x1920.png", "width": 360, "version": 1,
     "over": "screenshots/gnollhack-android-01.jpg"},
    {"image": "gnollhack-music-credits-dark-1920x1080.png", "width": 640, "version": 1},
    {"image": "gnollhack-music-credits-dark-1080x1920.png", "width": 360, "version": 1},
]

PAGE = string.Template("""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>GnollHack music credits</title>
<style>
@font-face { font-family: "Cinzel"; font-weight: 400 900; src: url("$fonts/cinzel-latin-wght-normal.woff2") format("woff2"); }
@font-face { font-family: "Lato"; font-weight: 400; src: url("$fonts/lato2-latin-400-normal.woff2") format("woff2"); }
@font-face { font-family: "Lato"; font-weight: 800; src: url("$fonts/lato2-latin-800-normal.woff2") format("woff2"); }
html, body { margin: 0; width: ${frame_w}px; height: ${frame_h}px; overflow: hidden; background: $page_background; }
body { display: flex; align-items: center; justify-content: center; font-family: "Lato", sans-serif; font-weight: 400; color: $title_color; }
.panel { box-sizing: border-box; width: $panel_width; padding: ${pad_y}px ${pad_x}px; text-align: center; white-space: nowrap;
  background: $panel_background; border: 2px solid $border; border-radius: 24px; }
.panel > * { margin: 0; }
.logo { display: block; height: ${logo}px; margin: 0 auto; }
.label { font-family: "Cinzel", serif; font-weight: 700; font-size: ${label}px; line-height: 1.2; letter-spacing: 0.32em; margin-right: -0.32em;
  color: $gold_color; padding-top: ${gap}px; }
.titles { display: flex; justify-content: center; gap: ${column_gap}px; padding-top: ${gap}px; text-align: $title_align; }
.titles div div { font-size: ${title}px; line-height: ${line}px; }
.byline { font-family: "Cinzel", serif; font-weight: 700; font-size: ${byline}px; line-height: 1.2; color: $gold_color; padding-top: ${gap}px; }
.website { font-weight: 800; font-size: ${website}px; line-height: 1.35; }
.note { font-size: ${note}px; line-height: 1.4; color: $note_color; }
.other { padding-top: ${gap}px; }
</style>
</head>
<body>
<div class="panel">
<img class="logo" src="$logo_url" alt="GnollHack">
<p class="label">$label_text</p>
<div class="titles">
$columns
</div>
<p class="byline">$byline_text</p>
<p class="website">$website_text</p>
<p class="note other">$other_text</p>
<p class="note">$promotion_text</p>
</div>
<script>
// Sets data-fit on the root element: "ok", or what does not fit or did not load.
window.addEventListener("load", function () {
  document.fonts.ready.then(function () {
    var safe = [$safe];
    var problems = [];
    var faces = Array.from(document.fonts);
    if (faces.length !== 3 || !faces.every(function (f) { return f.status === "loaded"; })) problems.push("a font did not load");
    var logo = document.querySelector(".logo");
    if (!logo.complete || logo.naturalWidth === 0) problems.push("the logo did not load");
    var panel = document.querySelector(".panel");
    var box = panel.getBoundingClientRect();
    if (box.left < safe[0] || box.top < safe[1] || box.right > safe[2] || box.bottom > safe[3]) {
      problems.push("the panel leaves the safe area: " + [box.left, box.top, box.right, box.bottom].map(Math.round).join(","));
    }
    panel.querySelectorAll("*").forEach(function (el) {
      var r = el.getBoundingClientRect();
      if (r.left < box.left || r.right > box.right || r.top < box.top || r.bottom > box.bottom || el.scrollWidth > el.clientWidth + 1) {
        problems.push("does not fit the panel: " + el.textContent.trim().slice(0, 40));
      }
    });
    document.documentElement.setAttribute("data-fit", problems.length ? problems.join("; ") : "ok");
  });
});
</script>
</body>
</html>
""")


def read_titles(wiki_repo):
    """Returns the titles of the composer's tracks that play in the game, in the order of Music.md."""
    path = os.path.join(wiki_repo, MUSIC_PAGE)
    if not os.path.isfile(path):
        raise SystemExit("Missing %s; give the wiki repository with --wiki-repo" % path)
    with open(path, encoding="utf-8") as f:
        lines = f.read().splitlines()
    sections = {}
    heading = None
    for line in lines:
        if line.startswith("## "):
            heading = next((h for h in (COUNT_HEADING, TRACK_HEADING) if line.endswith(h)), None)
        elif heading:
            sections.setdefault(heading, []).append(line)
    count = None
    for line in sections.get(COUNT_HEADING, []):
        m = re.match(r"\|\s*%s\s*\|\s*(\d+)\s*\|" % re.escape(COMPOSER), line)
        if m:
            count = int(m.group(1))
    if count is None:
        raise SystemExit("%s: no row for %s under %s" % (MUSIC_PAGE, COMPOSER, COUNT_HEADING))
    rows = []
    for line in sections.get(TRACK_HEADING, []):
        # The third cell may hold wikilinks with a | of their own, so it runs to the last |.
        m = re.match(r"\|\s*\*\*(.+?)\*\*[^|]*\|\s*([^|]+?)\s*\|\s*(.*)\|\s*$", line)
        if m and m.group(2) == COMPOSER:
            rows.append((m.group(1).strip(), m.group(3).strip()))
    if len(rows) != count:
        raise SystemExit("%s: %d tracks by %s under %s, but %d under %s"
                         % (MUSIC_PAGE, len(rows), COMPOSER, TRACK_HEADING, count, COUNT_HEADING))
    titles = [title for title, where in rows if not where.startswith(NOT_PLAYED)]
    if not titles:
        raise SystemExit("%s: no track by %s plays" % (MUSIC_PAGE, COMPOSER))
    if len(set(titles)) != len(titles):
        raise SystemExit("%s: a track by %s is listed twice" % (MUSIC_PAGE, COMPOSER))
    return titles


def split_columns(titles, columns):
    """Splits the titles into columns that read top to bottom; the first columns take the remainder."""
    size, extra = divmod(len(titles), columns)
    result = []
    start = 0
    for i in range(columns):
        end = start + size + (1 if i < extra else 0)
        result.append(titles[start:end])
        start = end
    return result


def css_color(rgb, opacity=1.0):
    if opacity >= 1:
        return "#%02x%02x%02x" % rgb
    return "rgba(%d, %d, %d, %s)" % (rgb + (opacity,))


def page_html(layout, variant, titles, fonts_url, logo_url):
    """Returns the HTML page of one layout and variant."""
    spec = LAYOUTS[layout]
    columns = "\n".join(
        "<div>%s</div>" % "".join("<div>%s</div>" % html.escape(t) for t in column)
        for column in split_columns(titles, spec["columns"]))
    dark = variant == "dark"
    return PAGE.substitute(
        fonts=fonts_url, logo_url=logo_url, columns=columns,
        frame_w=spec["frame"][0], frame_h=spec["frame"][1], safe=", ".join(str(v) for v in spec["safe"]),
        page_background=css_color(PANEL) if dark else "transparent",
        panel_background=css_color(PANEL) if dark else css_color(PANEL, PANEL_OPACITY),
        panel_width="%dpx" % spec["panel_width"] if spec["panel_width"] else "fit-content",
        pad_y=spec["padding"][0], pad_x=spec["padding"][1], border=BORDER,
        title_align="left" if spec["columns"] > 1 else "center",
        gold_color=css_color(GOLD), title_color=css_color(TITLE), note_color=css_color(NOTE),
        logo=spec["logo"], label=spec["label"], title=spec["title"], line=spec["line"],
        column_gap=spec["column_gap"], byline=spec["byline"], website=spec["website"], note=spec["note"],
        gap=spec["gap"], label_text=html.escape(LABEL), byline_text=html.escape(BYLINE),
        website_text=html.escape(WEBSITE), other_text=html.escape(OTHER_MUSIC),
        promotion_text=html.escape(PROMOTION))


def run_chrome(chrome, build, page, frame, scale, action):
    """Runs headless Chrome on a page; returns what it printed."""
    args = [
        chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--allow-file-access-from-files",
        "--disable-lcd-text", "--default-background-color=00000000",
        "--user-data-dir=" + os.path.join(build, "chrome-profile"),
        "--window-size=%d,%d" % frame, "--force-device-scale-factor=%d" % scale,
        "--virtual-time-budget=5000", action, pathlib.Path(page).as_uri(),
    ]
    done = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=180)
    if done.returncode != 0:
        raise SystemExit("Chrome failed on " + page)
    return done.stdout.decode("utf-8", "replace")


def luminance(rgb):
    """Returns the relative luminance of an sRGB color (WCAG 2)."""
    channels = []
    for v in rgb:
        c = v / 255.0
        channels.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def contrast(a, b):
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def check_design():
    """Returns the errors of the tables above: text sizes and contrast."""
    errors = []
    worst = tuple(round(PANEL_OPACITY * c + (1 - PANEL_OPACITY) * 255) for c in PANEL)
    for name, color in (("gold", GOLD), ("title", TITLE), ("note", NOTE)):
        ratio = contrast(color, worst)
        if ratio < MIN_CONTRAST:
            errors.append("The %s color has a contrast of %.2f against the panel over white, under %.1f"
                          % (name, ratio, MIN_CONTRAST))
    for name, spec in LAYOUTS.items():
        if min(spec[k] for k in ("label", "title", "byline", "website", "note")) < MIN_TEXT:
            errors.append("%s: a text size is under %d px" % (name, MIN_TEXT))
        if spec["title"] < MIN_TITLE:
            errors.append("%s: the track titles are under %d px" % (name, MIN_TITLE))
    return errors


def check_image(im, image):
    """Returns the errors of one rendered image."""
    spec = LAYOUTS[image["layout"]]
    scale = image["scale"]
    size = (spec["frame"][0] * scale, spec["frame"][1] * scale)
    if im.size != size:
        return ["%s is %dx%d, not %dx%d" % ((image["file"],) + im.size + size)]
    if im.mode != "RGBA":
        return ["%s is %s, not RGBA" % (image["file"], im.mode)]
    errors = []
    safe = tuple(v * scale for v in spec["safe"])
    alpha = im.getchannel("A")
    w, h = im.size
    if image["variant"] == "transparent":
        if any(alpha.getpixel(p) != 0 for p in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1))):
            errors.append(image["file"] + ": a corner is not transparent")
        if alpha.getpixel((w // 2, h // 2)) <= 200:
            errors.append(image["file"] + ": the panel center is too transparent")
        box = alpha.getbbox()
        if not box or box[0] < safe[0] or box[1] < safe[1] or box[2] > safe[2] or box[3] > safe[3]:
            errors.append("%s: the content %s leaves the safe area %s" % (image["file"], box, safe))
    else:
        if alpha.getextrema() != (255, 255):
            errors.append(image["file"] + ": not opaque everywhere")
        outside = im.convert("RGB")
        outside.paste(PANEL, safe)
        if outside.getextrema() != tuple((c, c) for c in PANEL):
            errors.append("%s: the content leaves the safe area %s" % (image["file"], safe))
    return errors


def preview_name(preview):
    stem = os.path.splitext(preview["image"])[0]
    version = "-v%d" % preview["version"] if preview["version"] > 1 else ""
    return "%s-w%d%s.webp" % (stem, preview["width"], version)


def write_preview(kit, card, preview, path):
    """Writes the WebP preview of a card, shown over a screenshot of the kit if the table names one."""
    card = card.copy()
    if preview.get("over"):
        with Image.open(os.path.join(kit, preview["over"])) as shot:
            shot = shot.convert("RGBA")
        w, h = card.size
        if shot.width < w or shot.height < h:
            raise SystemExit(preview["over"] + " is smaller than the card shown on it")
        left, top = (shot.width - w) // 2, (shot.height - h) // 2
        shot = shot.crop((left, top, left + w, top + h))
        shot.alpha_composite(card)
        card = shot
    card = card.convert("RGB")
    width = preview["width"]
    card = card.resize((width, round(card.height * width / card.width)), Image.LANCZOS)
    card.save(path, "WEBP", quality=PREVIEW_QUALITY, method=6)


def credit_text(titles):
    """Returns the credit as plain text, in the form the composer's attribution page shows."""
    lines = ["Music", ""] + ['"%s"' % t for t in titles] + [BYLINE, WEBSITE, "", OTHER_MUSIC]
    return "\n".join(lines) + "\n"


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    parser = argparse.ArgumentParser(description="Builds the GnollHack stream kit.")
    parser.add_argument("--wiki-repo", default=r"C:\hmp\GnollHackWiki",
                        help="GnollHackWiki repository, for Music.md, the fonts and the previews")
    parser.add_argument("--kit-repo", default=os.path.dirname(here), help="press kit repository (default: this script's)")
    parser.add_argument("--chrome", default=CHROME, help="path of Google Chrome")
    parser.add_argument("--force", action="store_true", help="overwrite existing output files")
    args = parser.parse_args()

    kit = os.path.abspath(args.kit_repo)
    wiki = os.path.abspath(args.wiki_repo)
    out_dir = os.path.join(kit, OUT_DIR)
    build = os.path.join(kit, BUILD_DIR)
    preview_dir = os.path.join(wiki, PREVIEW_DIR)
    fonts = os.path.join(wiki, FONT_DIR)
    logo = os.path.join(kit, LOGO)

    for path in (args.chrome, logo):
        if not os.path.isfile(path):
            raise SystemExit("Missing: " + path)
    if not os.path.isdir(fonts):
        raise SystemExit("Missing the fonts folder %s; give the wiki repository with --wiki-repo" % fonts)
    errors = check_design()
    if errors:
        raise SystemExit("\n".join(errors))
    titles = read_titles(wiki)

    files = [i["file"] for i in IMAGES]
    previews = {preview_name(p): p for p in PREVIEWS}
    outputs = [os.path.join(out_dir, f) for f in files] + [os.path.join(preview_dir, n) for n in previews]
    for folder, names in ((out_dir, files), (preview_dir, previews)):
        if os.path.isdir(folder):
            for name in sorted(set(os.listdir(folder)) - set(names)):
                errors.append("Not written by this script: " + os.path.join(folder, name))
    if errors:
        raise SystemExit("\n".join(errors))
    existing = [p for p in outputs if os.path.exists(p)]
    if existing and not args.force:
        raise SystemExit("These outputs exist; use --force to overwrite them:\n  " + "\n  ".join(existing))
    for folder in (out_dir, build, preview_dir):
        os.makedirs(folder, exist_ok=True)

    pages = {}
    for layout, variant in sorted({(i["layout"], i["variant"]) for i in IMAGES}):
        page = os.path.join(build, "%s-%s.html" % (layout, variant))
        with open(page, "w", encoding="utf-8", newline="\n") as f:
            f.write(page_html(layout, variant, titles, pathlib.Path(fonts).as_uri(), pathlib.Path(logo).as_uri()))
        dom = run_chrome(args.chrome, build, page, LAYOUTS[layout]["frame"], 1, "--dump-dom")
        fit = re.search(r'data-fit="([^"]*)"', dom)
        if not fit:
            errors.append("%s: the page did not report whether its content fits" % os.path.basename(page))
        elif fit.group(1) != "ok":
            errors.append("%s: %s" % (os.path.basename(page), html.unescape(fit.group(1))))
        pages[(layout, variant)] = page
    if errors:
        raise SystemExit("\n".join(errors))

    rendered = {}
    for image in IMAGES:
        raw = os.path.join(build, "raw-" + image["file"])
        if os.path.exists(raw):
            os.remove(raw)
        run_chrome(args.chrome, build, pages[(image["layout"], image["variant"])],
                   LAYOUTS[image["layout"]]["frame"], image["scale"], "--screenshot=" + raw)
        if not os.path.isfile(raw):
            raise SystemExit("Chrome wrote no screenshot for " + image["file"])
        with Image.open(raw) as im:
            im = im.convert("RGBA")
        errors.extend(check_image(im, image))
        rendered[image["file"]] = im
    if errors:
        raise SystemExit("\n".join(errors))

    for image in IMAGES:
        rendered[image["file"]].save(os.path.join(out_dir, image["file"]), optimize=True)
    for name, preview in previews.items():
        path = os.path.join(preview_dir, name)
        write_preview(kit, rendered[preview["image"]], preview, path)
        if os.path.getsize(path) > PREVIEW_LIMIT:
            errors.append("Preview over %d KB: %s (%.1f KB)" % (PREVIEW_LIMIT // 1024, name, os.path.getsize(path) / 1024))
    if errors:
        raise SystemExit("\n".join(errors))

    credit = credit_text(titles)
    with open(os.path.join(build, "credit.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(credit)
    by_image = {p["image"]: n for n, p in previews.items()}
    manifest = {"titles": titles, "credit": credit, "files": []}
    for image in IMAGES:
        path = os.path.join(out_dir, image["file"])
        entry = {"file": OUT_DIR + "/" + image["file"], "width": rendered[image["file"]].width,
                 "height": rendered[image["file"]].height, "bytes": os.path.getsize(path),
                 "url": RAW_URL + OUT_DIR + "/" + image["file"], "variant": image["variant"]}
        if image["file"] in by_image:
            entry["preview"] = by_image[image["file"]]
            entry["preview_bytes"] = os.path.getsize(os.path.join(preview_dir, by_image[image["file"]]))
        manifest["files"].append(entry)
    with open(os.path.join(build, "manifest.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1)

    print("%d tracks by %s" % (len(titles), COMPOSER))
    print()
    for m in manifest["files"]:
        print("%-54s %5dx%-5d %8d  %s" % (m["file"], m["width"], m["height"], m["bytes"], m["url"]))
    print()
    for name in sorted(previews):
        print("preview  %-52s %6.1f KB" % (name, os.path.getsize(os.path.join(preview_dir, name)) / 1024))
    print()
    print(credit, end="")


if __name__ == "__main__":
    sys.exit(main())
