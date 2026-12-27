#!/usr/bin/env python3
"""Local conversion of the three known Matrix900 layouts from Windows preset XML.

Reads user-owned unit.js strictly as JSON data, never executes it. No bundled
vendor art, hardware access, installed configuration writes, or network use.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET


def bounded_read(path: Path) -> str:
    with path.open('rb') as stream:
        raw = stream.read(1024 * 1024 + 1)
    if len(raw) > 1024 * 1024:
        raise ValueError(f'{path.name} exceeds 1 MiB')
    return raw.decode('utf-8-sig')


def read_sprites(path: Path) -> list[dict]:
    return parse_sprites(bounded_read(path))


def parse_sprites(text: str) -> list[dict]:
    frames = []
    for name in ('cat1', 'cat2'):
        found = re.search(r'\bwindow\.' + name + r'\s*=\s*', text)
        if not found:
            raise ValueError(f'Missing {name} definition')
        try:
            obj, _ = json.JSONDecoder().raw_decode(text, found.end())
        except RecursionError:
            raise ValueError(f'{name} is nested too deeply') from None
        if not isinstance(obj, dict) or set(obj) != {'body', 'eye'}:
            raise ValueError(f'Unexpected {name} structure')
        for group in obj.values():
            if not isinstance(group, list) or len(group) > 100 or any(
                not isinstance(pt, list) or len(pt) != 2 or any(type(n) is not int or not 0 <= n < 10 for n in pt)
                for pt in group
            ):
                raise ValueError(f'Invalid {name} coordinates')
        frames.append(obj)
    return frames


def rgb(value: str) -> str:
    parts = [int(x) for x in value.split(',')]
    if len(parts) != 4 or any(not 0 <= x <= 255 for x in parts) or parts[3] != 255:
        raise ValueError(f'Unsupported RGBA value: {value}')
    return '#' + ''.join(f'{x:02X}' for x in parts[:3])


def region(name, viewer_x, y, width, height, kind, settings, front_origin=False):
    # Windows preview x is assumed to be viewer-left origin; --front-origin
    # is available if physical testing shows the slots reversed.
    return dict(id=name.lower().replace(' ', '-'), name=name,
                x=viewer_x if front_origin else 90-viewer_x-width,
                y=y, width=width, height=height, enabled=True,
                background_color=None, widget=dict(type=kind, settings=settings))


def cat_settings(item, width, frames, fit, motion="right", speed=5):
    count = int(item.attrib['mode'])
    if count != 3 or width not in (30, 90):
        raise ValueError('Only the recovered three-cat layouts are supported')
    center = (width - 10) // 2
    spacing = 30 if width == 90 else 10 if fit else 13
    starts = [center - spacing, center, center + spacing]
    palette = [rgb(item.attrib[f'color{i}']) for i in range(1, 7)]
    encoded = []
    for frame in frames:
        rows = [['.'] * width for _ in range(10)]
        for idx, start in enumerate(starts):
            for key, offset in (('body', 1), ('eye', 4)):
                for y, x in frame[key]:
                    if 0 <= start + x < width:
                        rows[y][start+x] = str(idx + offset)
        encoded.append('/'.join(''.join(row) for row in rows))
    return dict(frame_data='|'.join(encoded), palette=','.join(palette), frame_ms=500, motion=motion, pixels_per_second=speed)


def metric(item):
    source = item.attrib['source1']
    name = {'1': 'CPU', '2': 'GPU'}[source]
    return name, dict(metric=name.lower()+'_temperature', display_mode='label_and_value', label=name[0],
        color=rgb(item.attrib['color1']), font='3x5', horizontal_alignment='center',
        vertical_alignment='center', overflow='error', precision=0, unavailable_text='--', temperature_unit='degree_only')


def bar(item, settings, border=False):
    return dict(metric=settings['metric'], minimum=0, maximum=100, orientation='horizontal',
        direction='start_to_end', fill_color=rgb(item.attrib['color2']), empty_color='#000000',
        border_enabled=border, border_color=settings['color'])


def convert(xml_path: Path, unit_path: Path, **options):
    return convert_text(bounded_read(xml_path), bounded_read(unit_path), **options)


def convert_text(text: str, unit_text: str, *, fit=False, front_origin=False, motion="right", speed=5, background_bars=False, warnings=None):
    if re.search(r'<!DOCTYPE|<!ENTITY', text, re.I):
        raise ValueError('XML declarations with DTDs or entities are not supported')
    root = ET.fromstring(text)
    if root.tag != "root":
        raise ValueError("Unsupported Windows XML root")
    frames = parse_sprites(unit_text)
    results = []
    profiles = root.findall('profile')
    if len(profiles) > 32:
        raise ValueError('Too many Windows profiles')
    for profile in profiles:
        led = profile.find('led[@name="matrix900"]')
        if led is None:
            if warnings is not None and profile.attrib.get("name"):
                warnings.append("No Matrix900 data: " + profile.attrib["name"][:80])
            continue
        try:
            layout = led.attrib['layoutIndex']
            items = sorted(led.findall('item'), key=lambda i: int(i.attrib['index']))
            signature = [(i.attrib['widget'], i.attrib['widgetMode'], i.attrib['widgetType']) for i in items]
            regions = []
            def add(name, x, y, w, h, kind, settings):
                regions.append(region(name, x, y, w, h, kind, settings, front_origin))
            if layout == '12' and signature == [('2','3','1'),('2','3','1'),('3','2','3')]:
                for row, item in enumerate(items[:2]):
                    name, settings = metric(item)
                    if background_bars:
                        settings.update(background_bar='gradient', bar_color=rgb(item.attrib['color2']),
                                        bar_minimum=0, bar_maximum=100, horizontal_alignment='start')
                        add(name+' Temperature', 0, row*5, 60, 5, 'system_metric', settings)
                    else:
                        add(name+' Temperature', 0, row*5, 24, 5, 'system_metric', settings)
                        add(name+' Bar', 26, row*5, 34, 5, 'metric_bar', bar(item, settings))
                add('Cats', 60, 0, 30, 10, 'animated_sprite', cat_settings(items[2], 30, frames, fit, motion, speed))
            elif layout == '1' and signature == [('3','2','5')]:
                add('Cats', 0, 0, 90, 10, 'animated_sprite', cat_settings(items[0], 90, frames, fit, motion, speed))
            elif layout == '10' and signature == [('2','1','1'),('1','1','0'),('3','0','2')]:
                name, settings = metric(items[0])
                add(name+' Temperature', 0, 0, 24, 5, 'system_metric', settings)
                add(name+' Bar', 26, 0, 32, 5, 'metric_bar', bar(items[0], settings, True))
                clock = items[1]
                if clock.attrib.get('timeZone') != '20':
                    raise ValueError('Only recovered UTC+8 clock mapping is supported')
                add('Clock',60,0,30,5,'clock',dict(format='12h' if clock.attrib['isHour12']=='true' else '24h',
                    show_seconds=False,blink_separator=False,time_zone='Asia/Singapore',color=rgb(clock.attrib['color1']),
                    horizontal_alignment='center',vertical_alignment='center',font='3x5'))
                item = items[2]
                if item.attrib['mode'] != '4' or item.attrib['position'] != '4':
                    raise ValueError('Only recovered bottom two-row step effect is supported')
                color = item.find('color[@key="4"]')
                if color is None:
                    raise ValueError('Missing step palette')
                palette = [rgb(c) for c in color.attrib['value'].strip(';').split(';')]
                if len(palette) != 2:
                    raise ValueError('Expected two step colors')
                # Original preview uses static alternating 10-pixel blocks. Motion
                # is an approximation: shift two columns every 200 ms (5 FPS).
                sequence = []
                for shift in range(0,20,2):
                    line = ''.join(str(1+((x-shift)//10)%2) for x in range(90))
                    sequence.append(line+'/'+line)
                add('Animated Bottom Line',0,8,90,2,'animated_sprite',dict(frame_data='|'.join(sequence),palette=','.join(palette),frame_ms=200))
            else:
                if warnings is not None:
                    warnings.append('Unsupported layout: ' + profile.attrib.get('name', 'Unnamed')[:80])
                continue
            name = re.sub(r'[^A-Za-z0-9_-]+','-',profile.attrib['name']).strip('-')[:24]+'-Win'
            results.append(dict(format='nextuxlinq-profile', format_version=1, schema_version=2, profile_name=name,
                profile=dict(brightness=int(led.attrib['brightness']),canvas=dict(width=90,height=10,background_color='#000000'),regions=regions,effect=dict(mode='none'))))
        except (ValueError, KeyError, TypeError, OverflowError):
            if warnings is not None:
                warnings.append('Unsupported settings: ' + profile.attrib.get('name', 'Unnamed')[:80])
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('xml', type=Path)
    parser.add_argument('unit_js', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--fit-cats',action='store_true',help='Fit all three cats in the 30-pixel region instead of reproducing Windows clipping')
    parser.add_argument('--front-origin',action='store_true',help='Reverse region placement if Windows physical orientation differs')
    parser.add_argument('--cat-direction', choices=['left','right','stationary'], default='right')
    parser.add_argument('--cat-speed', type=int, choices=range(1,31), default=5, metavar='1-30')
    parser.add_argument('--background-bars', action='store_true', help='Combine temperature text and a spatial gradient fill')
    args = parser.parse_args()
    warnings = []
    results = convert(args.xml,args.unit_js,warnings=warnings,fit=args.fit_cats,front_origin=args.front_origin,motion=args.cat_direction,speed=args.cat_speed,background_bars=args.background_bars)
    for warning in warnings:
        print(warning)
    if not results:
        parser.error('No supported profiles found')
    args.output.mkdir(parents=True,exist_ok=False)
    used = set()
    for value in results:
        base = name = value['profile_name']
        number = 2
        while name in used:
            name = f'{base}_{number}'
            number += 1
        used.add(name)
        value['profile_name'] = name
        path = args.output/(name+'.json')
        with path.open('x',encoding='utf-8') as stream:
            json.dump(value,stream,indent=2)
            stream.write('\n')
        print('Created:',path)
    print('Animations are local-use data. Temperature bars and animation timing are approximations; preview before applying.')

if __name__ == '__main__':
    main()
