# Software metric background bars

System Metric can draw its normal text over a value-dependent horizontal
background fill. `background_bar` is `off` (default), `solid` or `gradient`.
`bar_color` is an RGB color; `bar_minimum` and `bar_maximum` are finite numbers
with maximum greater than minimum. Only metrics that support Metric Bar can
use a background bar. Ranges are in canonical sample units (degrees Celsius
for temperatures, percent for utilization), irrespective of the text unit.
The gradient progresses from 5% to 100% of the selected color across the full
region width; the current value clips the fill. Missing values leave the
region background intact. Text is rendered afterward; foreground rainbow
never recolors the background. Existing profiles default to off. No new
metric reads or USB commands are required.

For locally recovered Matrix900 XML, pass `--background-bars` to
`scripts/convert_windows_matrix900.py` to combine the two original mode-3
metric regions rather than splitting them into separate text and bar regions.
The converter uses the existing 3x5 font, fixed digit cells, short source
labels, left alignment, and original background colors. It is a software
approximation, not a reproduction of native font bitmaps or animation timing.
Without the flag, existing conversion behavior is unchanged.

Back up configurations before updating: older builds do not understand the
new canonical settings fields. Use an export made before upgrading when
rolling back.
