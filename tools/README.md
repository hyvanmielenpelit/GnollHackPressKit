# Building the Press Kit

`build_press_kit.py` writes every file under `logos/`, `key-art/`, and `screenshots/`, the
previews of the wiki page, and the ZIP of the release. The assets are never edited by hand.

## What the Script Needs

- Python 3 with Pillow. Check with `python -c "import PIL; print(PIL.__version__)"`.
- The static Cinzel Black font, installed for the current user or for the system.
- A checkout of `hyvanmielenpelit/GnollHack`, for the shield icon.
- A checkout of `hyvanmielenpelit/GnollHackWiki`. The script imports the code that draws the
  GnollHack logo from that repository's
  `uploads/Development/AI/Steam Store Assets/make_steam_store_assets.py`, so that the logo
  is drawn in one place only, and it writes the previews into that repository's
  `uploads/Press Kit/`. It stops with a message if the module is not there.
- The source files, which are not in any repository: the two portrait PNG files of the key
  art, the desktop screenshots, the Steam Deck screenshots, the two Android screenshots, the
  store images, and the two developer logos.

## Running It

```text
python tools/build_press_kit.py
    --art-dir <folder with WomanRanger.png and DwarfWarrior.png>
    --screenshots-dir <folder whose PNG subfolder holds the desktop screenshots>
    --deck-screenshots-dir <folder with the Steam Deck screenshots>
    --android-screenshots <file> <file>
    --store-images-dir <folder with the store images>
    --developer-logos <Sound Mind Games logo> <Hyvän mielen pelit ry logo>
    [--gnollhack-repo C:\hmp\GnollHack] [--wiki-repo C:\hmp\GnollHackWiki]
    [--kit-repo <this repository>] [--force]
```

Without `--force`, the script stops if any of its output files exists.

The script:

1. Renders the three logo files from the shield and the game name.
2. Copies the shield icon and the two developer logos unchanged.
3. Renders the three key art images. A portrait is never written without the logo on it.
4. Copies every screenshot bit for bit.
5. Writes a WebP preview of every file, and the banner, into the wiki repository.
6. Builds `build/GnollHack-Press-Kit.zip` from `logos/`, `key-art/`, `screenshots/`,
   `README.md`, and `LICENSE.md`.
7. Prints a manifest with each file's pixel size, bytes, and download address, and writes it
   to `build/manifest.json`.

It fails if the shield or a portrait would be upscaled, if the logo comes too close to an
edge or covers a face in the key art, if a preview is over 100 KB, if a listed file is
missing, or if a file in `logos/`, `key-art/`, `screenshots/`, or the preview folder is not in
its tables. `build/` is ignored by Git.

## Changing the Kit

The tables at the top of the script set every file:

| Table | Sets |
|-------|------|
| `LOGOS` | The rendered logo files: the variant, the width, and the background |
| `COPIES` | The files copied unchanged: the shield icon and the developer logos |
| `KEY_ART` | The key art: the portrait, its placement and grading, and the logo on it |
| `SCREENSHOTS` | Each screenshot's source file, output name, and caption |

To replace a screenshot, change its line in `SCREENSHOTS` and run the script with `--force`.
Delete the old output file and its old preview first if the output name changed: the script
stops on a file that is not in its tables. Look at every new screenshot for an account name
or other personal data before it goes in.

The wiki page `Press Kit.md` links to the files by name. After adding, renaming, or removing
a file, update the page and commit the new previews in the wiki repository in the same
round.

## Cutting a Release

The page's ZIP link always serves the newest release, so a new release is all that is
needed after the assets change:

1. Run the script and look at every image it wrote.
2. Commit and push the changed files.
3. Create the release with the ZIP, with the next version number:

```text
gh release create v<N> build/GnollHack-Press-Kit.zip --repo hyvanmielenpelit/GnollHackPressKit --title "GnollHack Press Kit" --notes "<what changed>"
```

## Building the Stream Kit

`build_stream_kit.py` writes the six music credit images under `stream-kit/` and the four
previews of the wiki page `Stream Kit.md`. The images are never edited by hand, and they are
not in the ZIP.

```text
python tools/build_stream_kit.py [--wiki-repo C:\hmp\GnollHackWiki] [--kit-repo <this repository>]
    [--chrome "C:\Program Files\Google\Chrome\Application\chrome.exe"] [--force]
```

The script needs:

- Python 3 with Pillow.
- Google Chrome, which renders each image from an HTML page.
- A checkout of `hyvanmielenpelit/GnollHackWiki`, for the track titles in `Music.md`, the
  fonts in `.gollum/fonts/`, and the previews, which it writes into `uploads/Stream Kit/`.
- `logos/gnollhack-logo-horizontal.png` and two screenshots of this repository, which
  `build_press_kit.py` wrote.

It needs no file from outside the two repositories. The script:

1. Reads the tracks by Eric Matyas from "Where Each Track Plays" of `Music.md` and leaves
   out a track that is not played.
2. Writes one HTML page per layout (landscape, portrait) and variant (transparent, dark)
   into `build/stream-kit/`.
3. Renders the pages with headless Chrome. The 3840×2160 files are the 1920×1080 layout at
   twice the scale.
4. Saves the PNG files into `stream-kit/` and the previews into the wiki repository. The
   previews of the transparent images show the card over a screenshot.
5. Writes `build/stream-kit/credit.txt`, the credit as plain text, and
   `build/stream-kit/manifest.json`, and prints each file's pixel size, bytes, and download
   address.

It fails if the number of his tracks under "Where Each Track Plays" differs from his count
under "Composer Credits", if a font or the logo does not load, if the content leaves the
safe area of its frame, if an image has the wrong pixel size or transparency, if a text
color has too little contrast or a text size is too small, if a preview is over 100 KB, or
if a file in `stream-kit/` or the preview folder is not one it writes. Without `--force`, it
stops if any of its output files exists. A rebuild from unchanged sources gives
byte-identical files on the same machine.

Run it whenever the rows of Eric Matyas in the wiki's `Music.md` change: a track added,
removed, renamed, or no longer played. Look at every image it wrote. The tables at the top
of the script set the text of the card, its colors, and the sizes of each layout. A preview
whose content changed takes the next `version` in `PREVIEWS`, because the wiki caches
uploads by name; delete the old preview, and update `Stream Kit.md` and the credit text on
it from the manifest in the same round.
