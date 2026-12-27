# Independent region background effects

Select a region in the free-layout editor, then select an effect under **Region background effect**. Off preserves the original background and profile serialization. Each region can choose a separate effect, intensity (0–1), speed (0–2 cycles/second) and two colors. Speed 0 freezes the effect at its initial phase.

- Rainbow: moving hue wheel; ignores both colors.
- Breathing: color A fades toward black and back.
- Wave: smooth spatial gradient between colors A and B.
- Two-tone: two moving color bands.
- Colour fade: entire region alternates smoothly between A and B.

Direction affects spatial effects only and is viewer-relative. Intensity scales the background RGB channels before widget rendering. Start at 0.25 or lower for text contrast. Widget foreground colors, including sprite pixels, are unchanged by these regional backgrounds. Widgets that draw their own opaque backgrounds (such as a metric bar) may cover the effect. The existing global Foreground Rainbow remains independent. Use a Nothing / Gap region for an unobstructed effect. The global hardware brightness and daemon FPS are not changed.

Profiles with effects use an optional `background_effect` region field containing mode, color_a, color_b, speed, direction and intensity. Old profiles are unchanged; older releases cannot import profiles containing the new field. Export a configuration backup before upgrading. The full-layout animated preview uses the existing preview cadence; individual content previews show phase zero. No native USB commands are added.
