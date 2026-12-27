# Advanced typography and Windows profile import

## Typography

Clock, Date, Static Text, Scrolling Text and System Metric now support optional
`character_spacing` (-1 = original, 0–3 pixels) and `width_mode` (`default`,
`fixed`, `proportional`). Fixed width pads glyphs to the largest cell in the
selected font; proportional removes unused horizontal edge columns. The Auto
font setting continues to select the largest compatible font using the same
measurement as the renderer. System Metric also supports `label_size` (`same`
or `compact`, a 3×5 label vertically centered next to larger numbers). Default
settings are omitted from the serialized profile, so existing profiles retain
their appearance and schema version. Metric precision and degree glyph size
are unchanged. These are independent bitmap fonts already provided by the
project, not exact copies of Windows fonts. Larger spacing/width modes may need
larger regions; validation reports fit errors instead of clipping silently.
The legacy editor rejects layouts with custom typography instead of discarding it.

## Import Matrix900 Windows presets

Open **Import Windows** in the profile actions and select both the original
`matrix900-presets.xml` (or the original `configs.xml` with the same root and
profile structure) and locally extracted `unit.js`. Choose **Convert and inspect
profiles**. Review the proposed names and warnings. Existing profiles are never
replaced; collisions receive a unique suffix. Imported profiles are drafts;
explicit Apply and Save are still required. No Windows executables or JavaScript
are executed. The server reads bounded UTF-8 file contents, rejects DTDs and
entities, parses only literal JSON sprite coordinates, and validates every
converted profile with the normal profile-import/compositor path. It accepts
no filesystem paths and bundles no vendor artwork.

Supported combinations are the three layouts verified through earlier local
conversion: Cats CPU GPU (layoutIndex 12), Cats (1), and Bottom Line (10).
The importer recognizes their widget signatures, not just profile names.
Missing Matrix900 entries and unsupported layouts/settings are reported. It is
not a general implementation of the Windows format. As before, imported cats
use a 500 ms pose interval and 5 px/s rightward motion, the background bar
uses a 0–100 range, and Bottom Line is an approximation; the importer does not
preserve every Windows option. Change settings in the editor after import.
The existing conversion command remains available with the same arguments.
No new USB commands or polling changes are introduced.
