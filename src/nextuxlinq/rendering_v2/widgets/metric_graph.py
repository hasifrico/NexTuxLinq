"""Deterministic region-local graphs of shared, time-bucketed metric samples."""
from nextuxlinq.rendering_v2.registry import RenderContext
from nextuxlinq.rendering_v2.surface import RegionSurface, RgbColor
from nextuxlinq.rendering_v2.widgets.errors import WidgetRenderingError
from nextuxlinq.widget_models import MetricGraphSettings


def graph_values(settings: MetricGraphSettings, context: RenderContext) -> list[float | None]:
    """Newest real sample in each column's time bucket; no synthetic history."""
    values: list[float | None] = [None] * context.region_width
    snapshot = context.metrics_snapshot
    if snapshot is None:
        return values
    if not snapshot.history:
        values[-1] = snapshot.value(settings.metric)
        return values
    interval = settings.seconds_per_column
    newest = snapshot.history[-1][0] // interval
    for second, metrics in snapshot.history:
        x = context.region_width - 1 - (newest - second // interval)
        if 0 <= x < len(values):
            values[x] = metrics.get(settings.metric)
    return values


def render_metric_graph(surface: RegionSurface, settings: MetricGraphSettings, context: RenderContext) -> None:
    if (not isinstance(surface, RegionSurface) or type(settings) is not MetricGraphSettings
            or type(context) is not RenderContext or (surface.width, surface.height) != (context.region_width, context.region_height)):
        raise WidgetRenderingError("renderer_invariant", field="settings")
    color = RgbColor.from_schema_color(settings.color)
    previous = None
    for x, value in enumerate(graph_values(settings, context)):
        if value is None:
            previous = None
            continue
        fraction = (min(settings.maximum, max(settings.minimum, value)) - settings.minimum) / (settings.maximum - settings.minimum)
        y = surface.height - 1 - int(fraction * (surface.height - 1) + .5)
        if settings.style == "filled":
            surface.fill_rect(x, y, 1, surface.height - y, color, effect_eligible=True)
        elif previous is None:
            surface.set_pixel(x, y, color)
        else:
            # Connect adjacent points only; gaps never get interpolated.
            for row in range(min(previous, y), max(previous, y) + 1):
                surface.set_pixel(x, row, color)
        previous = y
