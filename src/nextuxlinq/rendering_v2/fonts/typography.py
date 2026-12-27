"""Optional immutable font variants; default rendering stays unchanged."""
from functools import lru_cache
from nextuxlinq.rendering_v2.fonts.models import FontDefinition, FontRegistry, GlyphBitmap
from nextuxlinq.rendering_v2.fonts.builtin import create_builtin_font_registry


def style_registry(registry, spacing, width_mode):
    if spacing == -1 and width_mode == "default":
        return registry
    definitions = []
    for font in registry.definitions:
        glyphs = dict(font.glyphs)
        if width_mode == "proportional":
            for char, glyph in glyphs.items():
                columns = [x for x in range(glyph.width) if any(row[x] for row in glyph.rows)]
                if columns:
                    glyphs[char] = GlyphBitmap(tuple(row[columns[0]:columns[-1]+1] for row in glyph.rows))
        elif width_mode == "fixed":
            width = max(g.width for g in glyphs.values())
            for char, glyph in glyphs.items():
                left = (width - glyph.width) // 2
                glyphs[char] = GlyphBitmap(tuple((0,) * left + row + (0,) * (width - glyph.width - left) for row in glyph.rows))
        definitions.append(FontDefinition(font_id=font.font_id, display_label=font.display_label,
            glyphs=glyphs, character_spacing=font.character_spacing if spacing == -1 else spacing))
    return FontRegistry(definitions)


@lru_cache(maxsize=16)
def styled_fonts(spacing=-1, width_mode="default"):
    return style_registry(create_builtin_font_registry(), spacing, width_mode)
