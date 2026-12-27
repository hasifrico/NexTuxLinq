# Editor settings UI

The Windows-inspired controller places profile selection and the display preview
before layout editing. The built-in layout library shows region diagrams; the
existing preset creation and preview behavior is unchanged. Apply and Save remain
separate actions and are accessible in the action bar. Region effects, geometry,
and sprite artwork controls are grouped in expandable sections.

Numeric settings have sliders and live readouts (brightness, animation speed,
pose interval, intensity, precision, spacing, graph interval, bounds, and
geometry). Brightness's leftmost "Keep current" is the existing null setting,
not a new zero-percent hardware command. Use **Exact value** to enter a custom
value or retain finer precision than the slider step. Metric-bound sliders use
backend metadata and include the current custom bound. A drag only changes the
readout until released, when the original draft-input handler runs. Rendering
or switching profiles does not normalize existing configuration values.

Direction buttons use the editor's existing values and labels. Quick colour
swatches dispatch the same colour-input event as the existing picker. No new
hardware commands, configuration fields, sensor sampling, or rendering changes
are introduced. All controls continue to require Apply to change the display,
and Save to persist the applied configuration.

Expand the sections for motion, scale, background bars, appearance, or typography
and alignment as needed. Temperature bounds use °C even when the text displays
Fahrenheit. Percentage bounds use %.

Use **Reset** beside a slider to restore that setting in the draft. Hover over
the button to see its target. Geometry stays under manual control. **Reset
widget…** asks before replacing the selected widget’s entire content and settings
with its original defaults, including custom text or artwork. The region keeps
its position, dimensions, background and effects.
