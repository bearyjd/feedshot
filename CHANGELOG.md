# Changelog

All notable changes to Feedshot are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project follows
[Semantic Versioning](https://semver.org/) (see `docs/release-process.md`; before 1.0 any minor
version may change behaviour).

No release has been tagged yet. `pyproject.toml` says `0.0.1`, but there is no `v0.0.1` tag, so
everything below is **Unreleased**. The back-fill covers merged pull requests #41 to #88, plus
#94 and #95, which merged on 2026-11-07; the cutoff is commit `7d24b43` (#95). Pull requests merged
after it (#97 and later) are added by their authors under `[Unreleased]` as they merge, as
described in `docs/release-process.md`. Work before #41 (the scanner transport, photo pipeline,
first Documents mode, desktop app and Flatpak) is in the git history. Entries repeat the pull
request titles; a pull request number is not a claim about quality. Constants such as Auto colour
and deskew thresholds, and the white balance and tint gain scale and preset values, are not yet
calibrated on real scans, and no entry here is an image-quality or OCR-quality claim.

## [Unreleased]

### Added

**Photos**
- Recoverable red-eye review and manual correction (#41).
- Recoverable photo tone adjustments (#43).
- Geometry: quarter-turns and crop, recipe v3 (#45); crop and rotate in the photo editor (#46).
- Straighten: angle in recipe v4 (#53); straighten slider in the photo editor (#54).
- Crop shape presets with swap and ratio-locked drag in the photo editor (#66).
- White balance and tint, recipe schema 5 (#82); sliders with presets in the photo editor (#84).
- Denoise and sharpen, recipe schema 6 (#85); sliders in the photo editor (#86).
- Export presets (lossless, high-quality, small) for photos and documents, backend and CLI (#87);
  a "File size" choice in the scan and document forms (#88).
- The photo editor opens lossless PNG masters (#95).
- CLI flags `--restore-clahe`, `--restore-max-gain` and `--restore-saturation-gain` tune the colour restore step (#128).

**Photo library**
- `ffscan library` lists, plans and fixes PNG masters as well as JPEG files. Files it cannot change
  safely are skipped with a reason (#100).

**Documents**
- Per-page Auto colour output and review overrides (#42).
- Optional paper whitening (cleanup), backend (#56); a paper cleanup choice, preview toggle and
  actual-pixel crop in the desktop app (#57); a `--cleanup` flag for `ffscan doc scan` and
  `ffscan doc process` (#65).
- Per-page manual crop, backend and sidecar v4 (#62); crop a page by hand in the review preview (#63).
- Opt-in despeckle for black-and-white pages, backend and CLI (#68); controls in the document form
  and review screen (#69).
- Opt-in document deskew, backend, CLI and sidecar v6 (#79); deskew in the desktop app with a form
  box, per-page Straighten and Undo (#80).

**Desktop app**
- The scanner is woken early: when the app opens and when you come back to it after a break. The
  button says **Waking scanner…** meanwhile, and one press then starts the scan as soon as the
  scanner is ready. Not measured on a real scanner yet.
- **Scanner settings** shows how long the last start took: waking, checking, connecting and the first
  page. `ffscan scan -v` and `ffscan doc scan -v` log the last three.
- Translation groundwork: Python messages marked for translation, `.ts` extraction
  (`tools/i18n.sh`), an informational CI check, an interface-language setting in Scanner settings
  and a **partial** German pilot (a few dozen messages, not reviewed by a native speaker).
  English text is unchanged. See `docs/translating.md` (#106).
- Accessibility: higher text contrast, names for screen readers, and outlines and symbols where only
  colour told things apart (#105).

**Evaluation tooling** (no data is shipped and nothing has been measured)
- `ffscan eval redeye`, a red-eye evaluation harness (#70). Red-eye stays experimental and off by
  default.
- A corpus manifest schema, a rights-checking loader and metrics-only reports (#94).
- A binarisation benchmark of Otsu and Sauvola against adaptive mean on synthetic pages, as a
  diagnostic script and design-note section (#81); the current method was kept.
- `ffscan eval deskew`, `autocolour`, `wb` and `detail`, a calibration harness (#96).

### Changed

- **Renamed from FastFoto Linux to Feedshot.** The desktop command is now `feedshot` (`ffscan` is
  unchanged, and there is no `fastfoto` alias), the Python distribution is `feedshot` (the import
  package is still `fastfoto_linux`), and the settings, cache and install folders are named
  `feedshot` instead of `fastfoto-linux`. The scanner safety notes (`scanner-unclean` and the
  maintenance recovery markers) stay under `~/.local/state/fastfoto-linux` for now, so a note left
  by an older build is never hidden. Written metadata now says "Feedshot" (EXIF Software,
  `xmp:CreatorTool`, PDF Producer); output files are still named `FastFoto_NNNN`. Upgrade notes
  for beta testers: run `flatpak uninstall io.github.bearyjd.FastFotoLinux` (the app ID changed in
  an earlier step); the settings in `~/.config/fastfoto-linux/gui.json` are copied once to
  `~/.config/feedshot/` on first start and the old file is kept; the output folder lock is now
  `.feedshot.lock`, and for one release the old `.fastfoto-linux.lock` is also created and held so
  an older build and this one still exclude each other; `tools/install-desktop.sh` removes an old user install it can prove is its own (the old
  environment, menu entry, icon and `fastfoto`/`ffscan` links); the old OCR language data and the
  old shim folder are left where they are and are not moved.
- The Small export preset sharpens photos lightly after it shrinks them. The amount is not calibrated
  on real scans (#99).
- Faster, with the same output: colour restoration, paper cleanup, blank page detection, black and
  white conversion, photo editor previews for tone and white balance, and listing a large library.
- Export presets for documents no longer decode and encode every page twice, and a dry run of loose
  page files no longer encodes them.
- Save PDFs in the document review responds faster for long documents.
- Most edits in the document review refresh the page list once instead of twice.
- OCR dependencies updated: markdown-it-py 4.3.0, fonttools 4.68.0, pypdfium2 5.15.2 (with upstream
  PDFium security fixes), pydantic 2.14.4.
- Dependency updates: pypdf 6.20.1 to 6.21.0 (#48), pluggy 1.6.0 to 1.7.0 (#50), ruff 0.17.0 to
  0.17.1 (#51), Pillow 12.3.0 to 13.0.0 (#59).

**One-screen desktop app**
- Scanning, checking and saving happen on one screen, for photos and for documents: a strip, the
  selected page or photo large, and one button for the next step that never moves. The separate
  review page and the preview dialog are gone.
- A document scan in which no page needs checking saves itself (a setting, on by default).
- A page that may be blank is asked about by itself, with Remove and Keep beside Save.
- The settings are one line with **Change…**; Enter does the next step from every field and strip.
- The page says "Waiting for the scanner to wake…" when the check before a scan takes long.
- Saved pages stay on the screen; **Edit pages** (was "Review again") goes straight back to them.

### Fixed

- Review follow-ups for #41, #42, #43 (#44); remaining findings for geometry and review preview
  (#47); review preview behaviour pinned and the crop hint tightened (#52); straighten follow-ups
  (#55); crop aspect follow-ups from #66 (#76); crop shape preset edge cases found by adversarial
  review (#67).
- Paper cleanup: size limit, draft validation and small follow-ups (#58); actual paper cleanup
  preview results are reported (#60).
- Desktop app: collapsible language list and narrow-window text wrapping (#61); the language list
  toggle is visible without an icon theme (#64); preview hook forwarding, strict-bool destructive
  slots and the applied/skipped cleanup label (#77).
- A document made with an export preset from pages in different folders no longer fails with "has no
  encoded bytes".
- Closing the photo editor while a preview is being made no longer leaves copies of the photo in the
  cache folder, and an empty or relative `XDG_CACHE_HOME` no longer puts previews in the current
  folder.
- After a past scan failed to open, the next document scan uses the settings in the form.
- `ffscan library fix` reports a plan file that is not valid CSV as a usage error with its line.
- The File size hint no longer says the photo editor cannot open Lossless (PNG) files.
- The Documents form is no longer cut off on the right at common window sizes, the default one
  included: the "Choose…" folder button is visible again and "Hide languages" can be clicked.
- Blank backs are left out when they hold only toner rubbed off the facing sheet, or staple holes
  that the feeder moved. They can be brought back in the review.
- The grey strip below the paper is cut when dirt on the scanner's glass draws a line through it, and
  you are told to clean the glass when several pages have the line.
- `ffscan library` no longer misses an orientation written in unusual XMP, which could leave a photo
  with two orientations that disagree (#103).
- The review banner no longer shows file system paths when a file cannot be read or written (#102).

### Internal

- The release privacy scan fails when it could not scan, no longer skips some added lines, and reads
  pattern files saved by Windows editors (CRLF line endings, byte order mark).
- Bounded the brute-force area-minimal growth test so it fits the CI timeout (#78).
