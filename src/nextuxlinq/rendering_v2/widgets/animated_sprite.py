"""Render bounded user-provided pixel art using the shared animation clock."""
from nextuxlinq.rendering_v2.registry import RenderContext
from nextuxlinq.rendering_v2.surface import RegionSurface, RgbColor
from nextuxlinq.rendering_v2.widgets.errors import WidgetRenderingError
from nextuxlinq.widget_models import AnimatedSpriteSettings


def render_animated_sprite(surface: RegionSurface, settings: AnimatedSpriteSettings, context: RenderContext) -> None:
    if (not isinstance(surface, RegionSurface) or type(settings) is not AnimatedSpriteSettings
            or type(context) is not RenderContext or (surface.width, surface.height) != (context.region_width, context.region_height)):
        raise WidgetRenderingError("renderer_invariant", field="settings")
    width, height = settings.dimensions
    if width > surface.width:
        raise WidgetRenderingError("content_too_wide", field="content")
    if height > surface.height:
        raise WidgetRenderingError("content_too_tall", field="content")
    frames = settings.frame_data.split("|")
    period = settings.frame_ms / 1000
    index = min(len(frames) - 1, int((context.animation_time % (period * len(frames))) / period))
    colors = [RgbColor.from_schema_color(c) for c in settings.palette.split(",")]
    x0, y0 = (surface.width - width) // 2, (surface.height - height) // 2
    for y, row in enumerate(frames[index].split("/")):
        for x, index_char in enumerate(row):
            if index_char != ".":
                surface.set_pixel(x0 + x, y0 + y, colors[int(index_char) - 1], effect_eligible=False)
