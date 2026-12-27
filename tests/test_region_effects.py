from dataclasses import replace
from datetime import datetime, timezone
import pytest

from nextuxlinq.models_v2 import CanvasConfig, ProfileConfigV2, RegionConfig, RegionBackgroundEffect
from nextuxlinq.rendering_v2.compositor import Compositor
from nextuxlinq.rendering_v2.registry import create_widget_registry
from nextuxlinq.rendering_v2.update_policy import UpdatePolicy
from nextuxlinq.widget_models import WidgetConfig, WidgetType
from nextuxlinq.api_models import WidgetContentPreviewRequest

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)
REGISTRY = create_widget_registry()


def region(id='a', x=0, width=30, effect=None, enabled=True, widget_type=WidgetType.BLANK, **settings):
    d = REGISTRY.resolve(widget_type)
    return RegionConfig(id, None, x, 0, width, 10, enabled, None,
                        WidgetConfig(widget_type, d.settings_model.from_dict({**d.default_settings.to_dict(), **settings})), effect)


def render(*regions, time=0):
    return Compositor(REGISTRY).render(ProfileConfigV2(None, CanvasConfig(90,10,'#000000'), regions), generation_time=NOW, animation_time=time)


@pytest.mark.parametrize('mode',['rainbow','wave','breathing','two_tone','fade'])
def test_effects_change_locally(mode):
    left = region(effect=RegionBackgroundEffect(mode, '#FF0000', '#0000FF', 0.5, intensity=1))
    right = region('b',30,60,RegionBackgroundEffect('rainbow',speed=0))
    first, second = render(left,right), render(left,right,time=0.6)
    assert first.update_policy == UpdatePolicy.CONTINUOUS
    assert first.logical_framebuffer[:90] != second.logical_framebuffer[:90]
    for y in range(10):
        start=y*270+90
        assert first.logical_framebuffer[start:start+180] == second.logical_framebuffer[start:start+180]
    assert len(first.device_framebuffer)==2700


def test_no_effect_preserves_old_serialization_and_pixels():
    r=region()
    assert 'background_effect' not in r.to_dict()
    assert RegionConfig.from_dict(r.to_dict()) == r
    assert render(r).logical_framebuffer == bytes(2700)


def test_disabled_and_stationary():
    r=region(effect=RegionBackgroundEffect('rainbow',speed=0))
    assert render(r).update_policy == UpdatePolicy.STATIC
    assert render(r).logical_framebuffer == render(r,time=20).logical_framebuffer
    r=replace(r,enabled=False,background_effect=RegionBackgroundEffect('rainbow'))
    assert render(r).update_policy == UpdatePolicy.STATIC
    assert render(r).logical_framebuffer == bytes(2700)


def test_text_pixels_untouched():
    r=region(widget_type=WidgetType.STATIC_TEXT, content='CPU',color='#FFFFFF',font='3x5')
    old=render(r).logical_framebuffer
    new=render(replace(r,background_effect=RegionBackgroundEffect('rainbow',intensity=.2)),time=1).logical_framebuffer
    assert old!=new
    for i in range(0,len(old),3):
        if old[i:i+3]==b'\xff\xff\xff': assert new[i:i+3]==old[i:i+3]
    assert b'\xff\xff\xff' in old


@pytest.mark.parametrize('key,bad',[('mode','unknown'),('speed',True),('speed',float('nan')),('speed',3),('intensity',-1),('intensity',float('inf')),('color_a','red'),('direction','left')])
def test_validation(key,bad):
    raw=RegionBackgroundEffect('wave').to_dict(); raw[key]=bad
    with pytest.raises((ValueError,TypeError)): RegionBackgroundEffect.from_dict(raw)


def test_roundtrip_and_preview():
    r=region(effect=RegionBackgroundEffect('wave', '#ffaa22','#0000ff'))
    assert RegionConfig.from_dict(r.to_dict())==r
    p=ProfileConfigV2(None,CanvasConfig(90,10,'#000000'),(r,))
    assert ProfileConfigV2.from_dict(p.to_dict())==p
    q=WidgetContentPreviewRequest(widget=r.widget.to_dict(), current_width=30, current_height=10,region_background_effect=r.background_effect.to_dict())
    assert q.to_domain()[0].background_effect==r.background_effect
    raw=r.to_dict(); raw['background_effect']['extra']=1
    with pytest.raises(ValueError): RegionConfig.from_dict(raw)


def test_direction_and_zero_intensity():
    effect=RegionBackgroundEffect('wave', '#ff0000','#0000ff',intensity=1)
    a=render(region(effect=effect),time=0.7).logical_framebuffer
    b=render(region(effect=replace(effect,direction='front_to_rear')),time=0.7).logical_framebuffer
    assert a!=b
    assert render(region(effect=replace(effect,intensity=0))).logical_framebuffer==bytes(2700)


@pytest.mark.parametrize('mode', ['rainbow', 'wave', 'two_tone'])
@pytest.mark.parametrize('direction,shift', [('rear_to_front', 4), ('front_to_rear', -4)])
def test_spatial_effect_moves_in_selected_viewer_direction(mode, direction, shift):
    # Region-local columns are left-to-right in both the preview and the
    # device framebuffer. A quarter second at 0.5 cycles/s moves 4 of 32 pixels.
    r = region(x=7, width=32, effect=RegionBackgroundEffect(
        mode, '#FF0000', '#0000FF', 0.5, direction=direction, intensity=1))
    first, second = render(r), render(r, time=0.25)
    for field, start in [('logical_framebuffer', 7), ('device_framebuffer', 90-7-32)]:
        a, b = getattr(first, field), getattr(second, field)
        before = [a[(start+x)*3:(start+x+1)*3] for x in range(32)]
        after = [b[(start+x)*3:(start+x+1)*3] for x in range(32)]
        assert after == [before[(x-shift) % 32] for x in range(32)]


def test_transfer_and_legacy_guard():
    from nextuxlinq.profile_transfer import export_profile, import_profile
    r=region(effect=RegionBackgroundEffect('breathing'))
    p=ProfileConfigV2(None,CanvasConfig(90,10,'#000000'),(r,))
    imported=import_profile(export_profile('Effects',p),[])
    assert imported.profile==p
