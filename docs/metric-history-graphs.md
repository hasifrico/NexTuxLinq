# Metric History Graph (software renderer)

Select **Metric History Graph** in the region widget picker. All metrics that
support Metric Bar are eligible. Celsius and percent are canonical units.
Choose a fixed minimum and maximum, graph colour, line or filled style, and
1–10 seconds per column. For example, a 60-pixel region at 1 second per column
shows up to 60 time buckets (about one minute). Newest values appear on the
right. Line style connects adjacent valid samples only; filled style extends
to the bottom of the region. The minimum value still occupies the bottom pixel.
Use a separate System Metric region to show the latest numeric value.

The existing snapshot coordinator records the latest actual reading in each
monotonic one-second bucket. Wider buckets use the latest reading available in
that bucket, not an average. History is capped at 900 seconds and 900 points,
shared across widgets and held in RAM only. No extra hardware polling, USB
commands or higher FPS are introduced. Missing seconds and unavailable readings
are represented by gaps, not fabricated readings. History resets on daemon
restart, coordinator invalidation or provider replacement. History only grows
while metrics are sampled; applying a graph-only profile also requests samples.
A preview without actual history can show one clearly identified example point.

Existing profiles remain compatible. A profile containing a graph requires a
version with this widget; export the pre-upgrade configuration before deploying.
Graph updates use the existing second-boundary policy; animated profiles may
still render at their configured continuous frame rate.
