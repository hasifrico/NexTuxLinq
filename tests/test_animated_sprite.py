"""Tests for generic sprite rendering, validation and safe transfer."""
from datetime import datetime, timezone

import pytest

from nextuxlinq.models_v2 import CanvasConfig, ForegroundRainbowEffect, ProfileConfigV2, RegionConfig
from nextuxlinq.profile_transfer import export_profile, import_profile
from nextuxlinq.rendering_v2.compositor import Compositor
from nextuxlinq.rendering_v2.registry import RenderContext, create_widget_registry
from nextuxlinq.rendering_v2.surface import RegionSurface, RgbColor
from nextuxlinq.rendering_v2.update_policy import UpdatePolicy
from nextuxlinq.rendering_v2.widgets.animated_sprite import render_animated_sprite
from nextuxlinq.rendering_v2.widgets.errors import WidgetRenderingError
from nextuxlinq.widget_models import AnimatedSpriteSettings, WidgetConfig, WidgetType

NOW = datetime(2026, 12, 27, tzinfo=timezone.utc)


def context(t, w=3, h=2):
    return RenderContext(wall_clock=NOW, animation_time=t, canvas_width=90, canvas_height=10,
                         region_id='sprite', region_width=w, region_height=h)


@pytest.mark.parametrize('changes', [
    {'frame_data': ''}, {'frame_data': '1/11'}, {'frame_data': '1|11'},
    {'frame_data': '3'}, {'frame_data': '1'*91}, {'frame_data': '/'.join(['1']*11)},
    {'frame_data': '|'.join(['1']*17)}, {'frame_data': '1'*6001},
    {'frame_data': 'x'}, {'frame_data': []}, {'palette': '#00GG00'},
    {'palette': ','.join(['#000000']*9)}, {'frame_ms': 199}, {'frame_ms': 5001},
    {'frame_ms': True}, {'frame_ms': 500.0},
])
def test_reject_invalid_settings(changes):
    with pytest.raises((TypeError, ValueError)):
        AnimatedSpriteSettings(**changes)


def test_frame_loop_transparency_and_palette():
    settings = AnimatedSpriteSettings('1./.2|.2/1.', '#ff0000,#00ff00', 500)
    assert settings.palette == '#FF0000,#00FF00'
    red, green, bg = bytes.fromhex('ff0000'), bytes.fromhex('00ff00'), bytes.fromhex('010203')
    for t, expected in [(0,red+bg+bg+bg+green+bg),(.49,red+bg+bg+bg+green+bg),
                        (.5,bg+green+bg+red+bg+bg),(1,red+bg+bg+bg+green+bg)]:
        surface = RegionSurface(3,2,RgbColor(1,2,3))
        render_animated_sprite(surface,settings,context(t))
        assert surface.to_bytes() == expected
        assert not any(surface.foreground_mask())


def test_fit_failure():
    with pytest.raises(WidgetRenderingError) as error:
        render_animated_sprite(RegionSurface(1,2),AnimatedSpriteSettings(),context(0,1,2))
    assert error.value.category == 'content_too_wide'


def test_compositor_transfer_and_policy():
    registry=create_widget_registry()
    widget=WidgetConfig(WidgetType.ANIMATED_SPRITE, AnimatedSpriteSettings())
    region=RegionConfig('sprite','Sprite',0,0,2,2,True,None,widget)
    profile=ProfileConfigV2(100,CanvasConfig(90,10,'#000000'),(region,),ForegroundRainbowEffect())
    imported=import_profile(export_profile('Sprite',profile),[]).profile
    assert imported == profile
    compositor=Compositor(registry)
    first=compositor.render(imported,generation_time=NOW,animation_time=0)
    second=compositor.render(imported,generation_time=NOW,animation_time=.5)
    assert first.update_policy is UpdatePolicy.CONTINUOUS
    assert first.logical_framebuffer != second.logical_framebuffer
    assert len(first.logical_framebuffer)==2700
    assert first.logical_framebuffer[:6] == bytes.fromhex('00ff96ff00c8')


def test_single_frame_is_valid():
    assert AnimatedSpriteSettings('1','#FFFFFF',200).dimensions==(1,1)


@pytest.mark.parametrize('direction,expected', [('right', 2), ('left', 0)])
def test_translation_is_independent_of_pose_interval(direction, expected):
    settings = AnimatedSpriteSettings('1', '#FF0000', 500, direction, 5)
    surface = RegionSurface(3, 1)
    render_animated_sprite(surface, settings, context(.2, 3, 1))
    pixels = [surface.to_bytes()[i:i+3] for i in range(0, 9, 3)]
    assert pixels[expected] == bytes.fromhex('ff0000')
    assert sum(p != bytes(3) for p in pixels) == 1


def test_wrapping_preserves_pixels_and_old_profiles_default_to_stationary():
    original = AnimatedSpriteSettings.from_dict(dict(frame_data='1.2', palette='#FF0000,#00FF00', frame_ms=500))
    assert original.motion == 'stationary'
    settings = AnimatedSpriteSettings('1.2', '#FF0000,#00FF00', 500, 'right', 5)
    surface = RegionSurface(3, 1)
    render_animated_sprite(surface, settings, context(.2, 3, 1))
    assert surface.to_bytes() == bytes.fromhex('00ff00ff0000000000')
    assert AnimatedSpriteSettings.from_dict(settings.to_dict()) == settings


@pytest.mark.parametrize('change', [{'motion': 'up'}, {'pixels_per_second': 0}, {'pixels_per_second': 31}, {'pixels_per_second': True}])
def test_invalid_motion_settings(change):
    with pytest.raises((TypeError, ValueError)):
        AnimatedSpriteSettings(**change)
