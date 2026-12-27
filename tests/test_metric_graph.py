"""Graph history is bounded, shared, gap-aware and deterministic."""
from datetime import datetime, timezone
from dataclasses import replace

import pytest

from nextuxlinq.models_v2 import CanvasConfig, ProfileConfigV2, RegionConfig
from nextuxlinq.profile_transfer import export_profile, import_profile
from nextuxlinq.rendering_v2.compositor import Compositor
from nextuxlinq.rendering_v2.registry import RenderContext, create_widget_registry
from nextuxlinq.rendering_v2.surface import RegionSurface
from nextuxlinq.rendering_v2.update_policy import UpdatePolicy
from nextuxlinq.rendering_v2.widgets.metric_graph import graph_values, render_metric_graph
from nextuxlinq.service import profile_requires_metrics
from nextuxlinq.system_metrics import MetricAvailability, MetricId, MetricsSnapshotCoordinator, SystemMetricsSnapshot
from nextuxlinq.widget_models import MetricGraphSettings, WidgetConfig, WidgetType

NOW = datetime(2026, 12, 27, tzinfo=timezone.utc)
METRIC = MetricId.CPU_TEMPERATURE


class Provider:
    calls = 0
    value = 50

    def sample(self):
        self.calls += 1
        values = {} if self.value is None else {METRIC: self.value}
        return SystemMetricsSnapshot(self.calls, NOW, values, {
            m: MetricAvailability.AVAILABLE if m in values else MetricAvailability.UNAVAILABLE
            for m in MetricId}, "partial" if values else "unavailable")


def context(snapshot, w=4, h=5):
    return RenderContext(wall_clock=NOW, animation_time=0, canvas_width=90, canvas_height=10,
                         region_id="graph", region_width=w, region_height=h, metrics_snapshot=snapshot)


def setup():
    clock = [100.0]
    p = Provider()
    c = MetricsSnapshotCoordinator(p, monotonic=lambda: clock[0], wall_clock=lambda: NOW)
    return clock, p, c


@pytest.mark.parametrize('changes', [dict(metric='uptime'), dict(seconds_per_column=0),
    dict(seconds_per_column=11), dict(seconds_per_column=True), dict(seconds_per_column=1.5),
    dict(style='curve'), dict(color='#GG0000'), dict(minimum=100), dict(maximum=float('nan')),
    dict(minimum=-1e308, maximum=1e308)])
def test_reject_bad_settings(changes):
    with pytest.raises((ValueError, TypeError)):
        MetricGraphSettings(**changes)


def test_history_uses_actual_shared_samples_and_gaps():
    clock, p, c = setup()
    first = c.sample_if_due()
    for _ in range(20):
        assert c.sample_if_due() is first
    assert p.calls == 1
    clock[0] += .5
    p.value = 60
    updated = c.sample_if_due()
    assert len(updated.history) == 1
    assert graph_values(MetricGraphSettings(), context(first)) == [None, None, None, 50]
    clock[0] += 2.5
    p.value = 80
    later = c.sample_if_due()
    assert graph_values(MetricGraphSettings(), context(later)) == [60, None, None, 80]
    assert graph_values(MetricGraphSettings(seconds_per_column=2), context(later)) == [None, None, 60, 80]
    clock[0] += 1
    p.value = None
    failed = c.sample_if_due()
    assert graph_values(MetricGraphSettings(), context(failed)) == [None, None, 80, None]
    with pytest.raises(TypeError):
        failed.history[-1][1][METRIC] = 45
    assert p.calls == 4


def test_history_expiry_and_reset():
    clock, p, c = setup()
    for _ in range(905):
        c.sample_if_due()
        clock[0] += 1
    assert len(c.current_snapshot().history) == 900
    clock[0] += 900
    assert len(c.sample_if_due().history) == 1
    c.replace_provider(Provider())
    assert c.current_snapshot() is None
    assert len(c.sample_if_due().history) == 1
    c.invalidate()
    assert c.current_snapshot() is None
    assert len(c.sample_if_due().history) == 1


@pytest.mark.parametrize('style', ['line', 'filled'])
def test_pixels_and_missing_gap(style):
    # Four columns, three rows. Low sample, high sample, missing, mid sample.
    clock, p, c = setup()
    p.value = 0
    c.sample_if_due()
    clock[0] += 1
    p.value = 100
    c.sample_if_due()
    clock[0] += 2
    p.value = 50
    snapshot = c.sample_if_due()
    surface = RegionSurface(4, 3)
    render_metric_graph(surface, MetricGraphSettings(style=style), context(snapshot, 4, 3))
    # Top row: high only; middle row: connected high/half; bottom row: low and connected/filled high.
    actual = list(surface.foreground_mask())
    if style == 'line':
        assert actual == [0, 1, 0, 0, 0, 1, 0, 1, 1, 1, 0, 0]
    else:
        assert actual == [0, 1, 0, 0, 0, 1, 0, 1, 1, 1, 0, 1]
    assert all(actual[i] == 0 for i in (2, 6, 10))


def test_single_pixel_preview_and_profile_roundtrip():
    settings = MetricGraphSettings()
    p = Provider()
    surface = RegionSurface(1, 1)
    render_metric_graph(surface, settings, context(p.sample(), 1, 1))
    assert surface.foreground_mask() == b'\x01'
    widget = WidgetConfig(WidgetType.METRIC_GRAPH, settings)
    region = RegionConfig('graph', 'Graph', 0, 0, 20, 5, True, None, widget)
    profile = ProfileConfigV2(100, CanvasConfig(90,10,'#000000'), (region,))
    imported = import_profile(export_profile('Graph', profile), []).profile
    assert imported == profile
    assert profile_requires_metrics(profile)
    assert not profile_requires_metrics(replace(profile, regions=(replace(region, enabled=False),)))
    result = Compositor(create_widget_registry()).render(profile, generation_time=NOW,
        animation_time=0, metrics_snapshot=p.sample())
    assert result.update_policy is UpdatePolicy.SECOND_BOUNDARY
