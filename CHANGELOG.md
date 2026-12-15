# Changelog

## Unreleased

- Dolphin tags are copied to the result, unless metadata is removed or several PDFs are merged
- Video: the "All" track of GPU Screen Recorder is left out when audio tracks are mixed, so the sound is not doubled

## 1.1.0

- Video: audio tracks are mixed into one, so OBS recordings keep the mic (can be turned off)
- Video: join audio tracks without re-encoding the picture
- Video: MP4 up to 20 MB, the free Discord limit, instead of 10 MB
- Convert as last time, right in the context menu
- Video and audio: "Same as source", to trim or strip metadata without re-encoding
- Trimming with a slider
- Target size in MB or GB
- Option to move the originals to the trash
- Options that do not apply to the chosen format are greyed out
- Removed rotating and subtitle extraction

## 1.0.0

- New windows built on libadwaita, with the logo and light and dark themes
- Logo and a context menu icon
- Video: rotate, remove sound, extract subtitles
- PDF: merge, split, compress, recognize text
- E-books: EPUB, MOBI, AZW3, PDF, TXT
- Images: HEIC and camera RAW files as a source
- The installer offers to install missing packages and hides menus of missing tools
- The installer offers the full ffmpeg and the HEIC decoder from RPM Fusion on Fedora
- A clear message when ffmpeg lacks an encoder
- Two conversions of the same file at once no longer lose a result
- More than a thousand pages can be joined into one PDF
- RPM and Arch package files
