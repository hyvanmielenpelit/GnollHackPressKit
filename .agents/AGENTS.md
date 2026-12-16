# GnollHackPressKit Rules

This repository is **public**. It holds the GnollHack press kit: logos, key art, and
screenshots, their usage terms, and the script that builds them. Everything committed here
is published, and its releases carry the ZIP that the press downloads.

## What Never Enters This Repository

- **A portrait without the GnollHack logo on it.** The key art uses licensed artwork by
  Matt Forsyth. Only finished key art with the lockup is public; the originals stay out of
  the repository and out of the ZIP.
- **Secrets and personal data.** No credentials, no account names, no email address other
  than the shared press address in `LICENSE.md` and `README.md`. Look at every new screenshot
  for an account name or a real person's name before adding it.
- **Internal paths.** No file names a folder of a shared drive or of a developer's machine.
  The build script takes every source folder as an argument.

## The Assets Are Generated

- Every file under `logos/`, `key-art/`, and `screenshots/` is written by
  `tools/build_press_kit.py`. Never edit, replace, or add one by hand: change the tables at
  the top of the script and run it. `tools/README.md` explains the build.
- Every file under `stream-kit/` is written by `tools/build_stream_kit.py`, which takes the
  track titles from `Music.md` of the wiki repository. Never edit, replace, or add one by
  hand: run the script, as `tools/README.md` explains.
- Screenshots are copied bit for bit. They are never upscaled, cropped, retouched, or
  re-encoded.
- The lockup (the shield and the game name) is drawn by code in the wiki repository,
  `hyvanmielenpelit/GnollHackWiki`. The script imports it; do not draw the logo a second way.

## The Wiki Page Follows

The page `Press Kit.md` in `hyvanmielenpelit/GnollHackWiki` links to files in this
repository by name on the `main` branch, and shows the previews that the script writes into
that repository's `uploads/Press Kit/`. When a file here is added, renamed, or removed,
update the wiki page and its previews in the same round, and follow that repository's
`wiki_press_kit` skill.

The page `Stream Kit.md` of the wiki links to the files in `stream-kit/` by name in the same
way, and shows the previews that `tools/build_stream_kit.py` writes into that repository's
`uploads/Stream Kit/`. When those files change, update that page in the same round, and
follow that repository's `wiki_stream_kit` skill.

The facts that change (version, ratings, counts) live on the wiki page only. `README.md`
carries only facts that stay the same from month to month.

## Licenses

The images are under the usage terms in `LICENSE.md`. The code in `tools/` is under the MIT
License in `tools/LICENSE`, which covers no image. Do not put the repository as a whole
under an open-source license.

## Files

- Markdown and other text files: CRLF, UTF-8 without a BOM. `*.py` files: LF.
- File and folder names have no spaces, so that download links need no encoding.
- An agent never commits or pushes here, and never creates a release. It prints the
  commands for a person to run.
