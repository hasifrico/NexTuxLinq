"""Hardware-independent typography and Windows import regressions."""
from dataclasses import replace
from datetime import datetime, timezone
import base64
import json
from xml.etree.ElementTree import ParseError

import pytest

from nextuxlinq.rendering_v2.fonts.builtin import create_builtin_font_registry
from nextuxlinq.rendering_v2.fonts.typography import styled_fonts
from nextuxlinq.rendering_v2.fonts import measure_normalized_text
from nextuxlinq.rendering_v2.widgets.font_fit import analyze_widget_font_fit
from nextuxlinq.rendering_v2.widgets.system_metric import layout_system_metric_text, render_system_metric
from nextuxlinq.rendering_v2.registry import create_widget_registry, RenderContext
from nextuxlinq.rendering_v2.surface import RegionSurface
from nextuxlinq.widget_models import FontChoice, WidgetType, SystemMetricSettings
from nextuxlinq.system_metrics import MetricId, MetricAvailability, SystemMetricsSnapshot
from nextuxlinq.windows_import import convert_text, main as convert_main
from test_phase6_profiles import phase6_client


# Synthetic test pixels, not Phanteks artwork.
UNIT = 'window.cat1 = {"body":[[1,1]],"eye":[[2,2]]}; window.cat2 = {"body":[[1,2]],"eye":[[2,2]]};'
ITEM = '<item widget="3" widgetMode="2" widgetType="5" index="0" mode="3" ' + ' '.join(f'color{i}="0,255,100,255"' for i in range(1,7)) + '/>'
PROFILE = f'<profile name="Cats"><led name="matrix900" layoutIndex="1" brightness="100">{ITEM}</led></profile>'
XML = '<root>' + PROFILE + '<profile name="Unsupported"><led name="matrix900" layoutIndex="99" brightness="100"/></profile></root>'


def b64(s):
    return base64.b64encode(s.encode()).decode()


@pytest.mark.parametrize('kind', [WidgetType.CLOCK, WidgetType.DATE, WidgetType.STATIC_TEXT, WidgetType.SCROLLING_TEXT, WidgetType.SYSTEM_METRIC])
def test_typography_roundtrip_and_fit(kind):
    original = create_widget_registry().resolve(kind).default_settings
    updated = replace(original, character_spacing=2, width_mode='fixed')
    assert type(original).from_dict(updated.to_dict()) == updated
    assert 'character_spacing' not in original.to_dict()
    assert 'width_mode' not in original.to_dict()
    assert analyze_widget_font_fit(updated, region_width=90, region_height=10) is not None
    for bad in (True, -2, 4, 1.5):
        with pytest.raises((ValueError, TypeError)):
            replace(original, character_spacing=bad)
    with pytest.raises(ValueError):
        replace(original, width_mode='unknown')


def test_registry_styles_preserve_base_glyphs_and_change_measurement():
    original = create_builtin_font_registry().resolve(FontChoice.COMPACT_3X5)
    compact = styled_fonts(0,'proportional').resolve(FontChoice.COMPACT_3X5)
    fixed = styled_fonts(2,'fixed').resolve(FontChoice.COMPACT_3X5)
    assert measure_normalized_text(compact, 'I.11').width < measure_normalized_text(original, 'I.11').width
    assert len({g.width for g in fixed.glyphs.values()}) == 1
    assert original.character_spacing == 1
    assert compact.character_spacing == 0
    assert fixed.character_spacing == 2
    assert sum(sum(row) for row in compact.glyphs['1'].rows) == sum(sum(row) for row in original.glyphs['1'].rows)


def test_compact_label_and_spacing_render():
    settings = SystemMetricSettings(metric='cpu_temperature', label='C', font='5x10', temperature_unit='degree_only', label_size='compact', character_spacing=0)
    now = datetime(2026,12,27,tzinfo=timezone.utc)
    ctx = RenderContext(wall_clock=now, animation_time=0, canvas_width=90, canvas_height=10, region_id='test', region_width=40, region_height=10, metrics_snapshot=SystemMetricsSnapshot(1,now,{MetricId.CPU_TEMPERATURE:54},{m:MetricAvailability.AVAILABLE if m==MetricId.CPU_TEMPERATURE else MetricAvailability.UNAVAILABLE for m in MetricId},'partial'))
    layout = layout_system_metric_text(settings,ctx,region_width=40,region_height=10)
    label = next(p for p in layout.placements if p.role=='label')
    assert label.origin_y == 2 and label.advance == 3
    assert next(p for p in layout.placements if p.role=='digit').origin_y == 0
    assert layout.measured_width < layout_system_metric_text(replace(settings,label_size='same',character_spacing=-1),ctx,region_width=40,region_height=10).measured_width
    render_system_metric(RegionSurface(40,10), settings,ctx)
    assert type(settings).from_dict(settings.to_dict()) == settings


def test_windows_conversion_skips_unknown_layout_and_never_executes_js():
    warnings=[]
    result=convert_text(XML,UNIT+'; throw new Error("never execute");',warnings=warnings)
    assert len(result)==1 and result[0]['profile_name']=='Cats-Win'
    assert warnings == ['Unsupported layout: Unsupported']
    assert result[0]['profile']['regions'][0]['widget']['type']=='animated_sprite'


@pytest.mark.parametrize('xml,unit', [('<!DOCTYPE root [<!ENTITY x "a">]><root/>',UNIT),('<root>',UNIT),(XML,'window.cat1 = evil()'),(XML,UNIT.replace('[1,1]','[100,1]'))])
def test_windows_reject_invalid_input(xml,unit):
    with pytest.raises((ValueError, ParseError)):
        convert_text(xml,unit)


def test_windows_endpoint_validates_without_apply_or_save(tmp_path):
    client,service,worker=phase6_client(tmp_path)
    before=service.get_configuration().configuration.to_dict()
    response=client.request('POST','/api/v1/free-layout/import/windows/validate',json={'content_base64':b64('<root>'+PROFILE+PROFILE+'</root>'),'unit_base64':b64(UNIT),'existing_profile_names':['Cats-Win']})
    assert response.status_code==200,response.text
    data=response.json()
    assert [p['profile_name'] for p in data['profiles']]==['Cats-Win_Imported','Cats-Win_Imported_2']
    assert all(p['valid'] and len(base64.b64decode(p['framebuffer_base64']))==2700 for p in data['profiles'])
    assert service.get_configuration().configuration.to_dict()==before
    assert not worker.frames


def test_windows_endpoint_rejects_dtd_and_respects_limits(tmp_path):
    client,_,worker=phase6_client(tmp_path)
    path='/api/v1/free-layout/import/windows/validate'
    r=client.request('POST',path,json={'content_base64':b64('<!DOCTYPE root><root/>'),'unit_base64':b64(UNIT)})
    assert r.status_code==422,r.text
    r=client.request('POST',path,json={'content_base64':b64(XML),'unit_base64':b64(UNIT),'existing_region_count':128})
    assert r.status_code==200 and not r.json()['profiles'] and r.json()['warnings']
    assert not worker.frames


def test_windows_import_rejects_deeply_nested_sprite_data(tmp_path):
    nested = 'window.cat1 = ' + '[' * 150_000
    with pytest.raises(ValueError):
        convert_text(XML, nested)
    client, _, worker = phase6_client(tmp_path)
    response = client.request('POST', '/api/v1/free-layout/import/windows/validate',
                              json={'content_base64': b64(XML), 'unit_base64': b64(nested)})
    assert response.status_code == 422, response.text
    assert not worker.frames


def test_conversion_command_numbers_duplicate_profile_names(tmp_path, monkeypatch):
    (tmp_path / 'presets.xml').write_text('<root>' + PROFILE + PROFILE + '</root>')
    (tmp_path / 'unit.js').write_text(UNIT)
    output = tmp_path / 'converted'
    monkeypatch.setattr('sys.argv', ['convert', str(tmp_path / 'presets.xml'), str(tmp_path / 'unit.js'), str(output)])
    convert_main()
    assert sorted(path.name for path in output.iterdir()) == ['Cats-Win.json', 'Cats-Win_2.json']
    for path in output.iterdir():
        assert json.loads(path.read_text())['profile_name'] == path.stem
