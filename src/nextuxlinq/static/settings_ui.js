"use strict";

// Presentation only: the original fields remain the canonical editor inputs.
(function (root, factory) {
  const ui = factory();
  if (typeof module === "object" && module.exports) module.exports = ui;
  if (root) root.NexTuxSettingsUI = ui;
})(typeof globalThis === "object" ? globalThis : this, function () {
  const geometry = {x: [0, 89], y: [0, 9], width: [1, 90], height: [1, 10]};
  const rangeKeys = new Set(["minimum", "maximum", "bar_minimum", "bar_maximum"]);
  const labels = {
    frame_ms: "Pose interval", pixels_per_second: "Movement speed",
    speed: "Scroll speed", trailing_gap: "Trailing gap", precision: "Decimal places",
    character_spacing: "Character spacing", seconds_per_column: "Time scale",
    minimum: "Minimum", maximum: "Maximum", bar_minimum: "Bar minimum", bar_maximum: "Bar maximum",
    x: "X (logical)", y: "Y", width: "Width", height: "Height",
    "fl-brightness": "Panel brightness", "fl-region-effect-speed": "Effect speed",
    "fl-region-effect-intensity": "Intensity", "fl-effect-speed": "Rainbow speed",
  };
  function finite(value, fallback) {
    return value !== "" && value != null && Number.isFinite(Number(value))
      ? Number(value) : fallback;
  }
  function sliderSpec(key, source, metric = null) {
    if (key === "fl-brightness") return {min: 0, max: 100, step: 10};
    if (key === "character_spacing") return {min: -1, max: 3, step: 1};
    if (geometry[key]) return {min: geometry[key][0], max: geometry[key][1], step: 1};
    if (rangeKeys.has(key)) {
      const a = finite(metric?.default_minimum, 0), b = finite(metric?.default_maximum, 100);
      const value = finite(source.value, a);
      // Include valid custom values without changing the canonical value.
      const min = Math.min(a, b, value), max = Math.max(a, b, value);
      if (!Number.isFinite(max - min) || max <= min) return null;
      return {min, max, step: 0.1};
    }
    const min = finite(source.min, null), max = finite(source.max, null);
    if (min === null || max === null || max <= min) return null;
    return {min, max, step: finite(source.step, 1)};
  }
  function sliderValue(key, value) {
    return key === "fl-brightness" && value === "" ? "0" : String(value);
  }
  function sourceValue(key, value) {
    return key === "fl-brightness" && Number(value) === 0 ? "" : String(value);
  }
  function valueLabel(key, value, metric) {
    if (rangeKeys.has(key) && value !== "" && metric?.unit) {
      const unit = metric.unit === "C" ? "°C" : metric.unit;
      return value + (unit === "%" ? "" : " ") + unit;
    }
    if (key === "fl-brightness") return value === "" || Number(value) === 0 ? "Keep current" : `${value}%`;
    if (key === "character_spacing" && Number(value) === -1) return "Original";
    if (key === "fl-region-effect-intensity") return `${Math.round(Number(value) * 1000) / 10}%`;
    if (key === "precision") return Number(value) === 0 ? "Whole numbers" : `${value} decimal${Number(value) === 1 ? "" : "s"}`;
    if (value === "") return "—";
    if (key === "frame_ms") return `${value} ms`;
    if (key === "seconds_per_column") return `${value} s/column`;
    if (key === "speed" || key === "pixels_per_second") return `${value} px/s`;
    if (key === "fl-effect-speed" || key === "fl-region-effect-speed") return `${value} cycles/s`;
    if (geometry[key] || key === "trailing_gap" || key === "character_spacing") return `${value} px`;
    return String(value);
  }
  function groupSettings(root, doc) {
    const groups = [
      ["Motion", "speed direction initial_alignment trailing_gap", true],
      ["Scale", "minimum maximum seconds_per_column", true],
      ["Background bar", "background_bar bar_minimum bar_maximum bar_color", false],
      ["Appearance", "color fill_color empty_color border_enabled border_color style", false],
      ["Typography & alignment", "font character_spacing width_mode label_size horizontal_alignment vertical_alignment overflow", false],
    ];
    for (const grid of root.querySelectorAll("[data-widget-panel] > .inspector-grid")) {
      const fields = Array.from(grid.children).map(field => {
        const control = field.querySelector("[data-setting], [data-color-setting]");
        return {field, key: control?.dataset.setting || control?.dataset.colorSetting};
      });
      for (const [name, keys, expanded] of groups) {
        const matches = fields.filter(item => keys.split(" ").includes(item.key));
        if (!matches.length) continue;
        const section = doc.createElement("details");
        section.className = "widget-section wide-field";
        section.open = expanded;
        const summary = doc.createElement("summary");
        summary.textContent = keys.includes("font") && !grid.querySelector("[data-setting=font]")
          ? "Alignment" : name;
        const body = doc.createElement("div");
        body.className = "inspector-grid";
        body.append(...matches.map(item => item.field));
        section.append(summary, body);
        grid.append(section);
      }
    }
  }

  function setup(root, doc) {
    groupSettings(root, doc);
    const entries = [];
    const selectors = 'input[type="number"], select[data-setting="character_spacing"], #fl-brightness, input[data-region-field="x"], input[data-region-field="y"], input[data-region-field="width"], input[data-region-field="height"]';
    for (const [index, source] of Array.from(root.querySelectorAll(selectors)).entries()) {
      const key = source.dataset.setting || source.dataset.regionField || source.id;
      if (!labels[key]) continue;
      const previous = source.closest("label");
      if (!previous) continue;
      const field = doc.createElement("div");
      for (const attr of previous.attributes) field.setAttribute(attr.name, attr.value);
      field.classList.add("slider-field");
      const title = doc.createElement("label");
      const range = doc.createElement("input");
      range.type = "range";
      range.id = `fl-slider-${index}`;
      range.className = "setting-slider";
      range.dataset.sliderKey = key;
      title.htmlFor = range.id;
      title.textContent = labels[key];
      const readout = doc.createElement("output");
      readout.setAttribute("for", range.id);
      readout.className = "slider-value";
      const header = doc.createElement("div");
      header.className = "slider-heading";
      header.append(title, readout);
      const details = doc.createElement("details");
      details.className = "exact-setting";
      const summary = doc.createElement("summary");
      summary.textContent = "Exact value";
      const exact = doc.createElement("label");
      exact.textContent = labels[key] + " (exact)";
      exact.append(source);
      details.append(summary, exact);
      const reset = doc.createElement("button");
      reset.type = "button";
      reset.className = "slider-reset";
      reset.textContent = "Reset";
      reset.hidden = true;
      header.append(reset);
      field.append(header, range, details);
      previous.replaceWith(field);
      let pending = false;
      let lastSource = null;
      let lastContext = null;
      let lastMetric = null;
      const show = value => {
        const text = valueLabel(key, value, lastMetric);
        readout.textContent = text;
        range.setAttribute("aria-valuetext", text);
        const span = Number(range.max) - Number(range.min);
        const progress = span > 0 ? (Number(range.value) - Number(range.min)) / span * 100 : 0;
        range.style.setProperty("--slider-progress", `${Math.max(0, Math.min(100, progress))}%`);
      };
      let baseline;
      const sync = (metric, context, defaults = {}) => {
        baseline = defaults[key] ?? source.dataset.default;
        reset.hidden = baseline == null;
        reset.disabled = source.disabled || String(baseline) === source.value;
        if (!reset.hidden) {
          reset.title = `Reset ${labels[key]} to ${valueLabel(key, String(baseline), metric)}`;
          reset.setAttribute("aria-label", reset.title);
        }
        const spec = sliderSpec(key, source, metric);
        lastMetric = metric;
        if (lastSource !== source.value || lastContext !== context) pending = false;
        lastSource = source.value;
        lastContext = context;
        range.disabled = source.disabled || !spec;
        range.setAttribute("aria-invalid", String(source.getAttribute("aria-invalid") === "true"));
        if (!spec) { details.open = true; show(source.value); return; }
        if (!pending) {
          range.min = String(spec.min); range.max = String(spec.max); range.step = String(spec.step);
          range.value = sliderValue(key, source.value);
          show(source.value);
        }
      };
      range.addEventListener("input", () => { pending = true; show(sourceValue(key, range.value)); });
      const commit = value => {
        pending = false;
        source.value = value;
        const changeOnly = ["fl-brightness", "fl-region-effect-speed", "fl-region-effect-intensity"].includes(key);
        source.dispatchEvent(new doc.defaultView.Event(changeOnly ? "change" : "input", {bubbles: true}));
      };
      reset.addEventListener("click", () => {
        if (!source.disabled && baseline != null) commit(String(baseline));
      });
      range.addEventListener("change", () => {
        if (!pending) return;
        pending = false;
        if (source.disabled || range.disabled) { sync(lastMetric, lastContext); return; }
        commit(sourceValue(key, range.value));
      });
      range.addEventListener("pointercancel", () => { pending = false; sync(lastMetric, lastContext); });
      entries.push({source, sync});
    }
    // Direction buttons mirror the labels already supplied by the editor.
    // Never reinterpret logical coordinates or invert the stored direction.
    const directions = [];
    for (const source of root.querySelectorAll('#fl-effect-direction, #fl-region-effect-direction, select[data-setting="motion"], select[data-setting="direction"]')) {
      const parent = source.closest("label");
      if (!parent) continue;
      const group = doc.createElement("span");
      group.className = "direction-choices";
      group.setAttribute("role", "group");
      group.setAttribute("aria-label", "Direction");
      const field = doc.createElement("div");
      for (const attr of parent.attributes) field.setAttribute(attr.name, attr.value);
      field.classList.add("direction-field");
      const heading = doc.createElement("span");
      heading.className = "direction-heading";
      heading.textContent = source.dataset.setting === "motion" ? "Horizontal movement" : "Direction";
      source.hidden = true;
      field.append(heading, source, group);
      parent.replaceWith(field);
      let signature = "";
      directions.push(() => {
        const options = Array.from(source.options);
        const next = JSON.stringify(options.map(option => [option.value, option.textContent]));
        if (signature !== next) {
          signature = next;
          group.replaceChildren(...options.map(option => {
            const button = doc.createElement("button");
            button.type = "button";
            button.dataset.directionValue = option.value;
            const text = option.textContent;
            button.textContent = /left to right|^right$/i.test(text) ? "→" : /right to left|^left$/i.test(text) ? "←" : /bottom to top/i.test(text) ? "↑" : /top to bottom/i.test(text) ? "↓" : text;
            button.title = text;
            button.setAttribute("aria-label", text);
            button.addEventListener("click", () => {
              if (source.disabled) return;
              source.value = button.dataset.directionValue;
              source.dispatchEvent(new doc.defaultView.Event(source.id ? "change" : "input", {bubbles: true}));
            });
            return button;
          }));
        }
        for (const button of group.children) {
          button.disabled = source.disabled;
          button.setAttribute("aria-pressed", String(source.value === button.dataset.directionValue));
        }
      });
    }
    // Quick swatches share the existing colour input's draft-only handler.
    const palettes = [];
    for (const control of root.querySelectorAll("[data-color-control]")) {
      const picker = control.querySelector('input[type="color"]');
      if (!picker) continue;
      const palette = doc.createElement("span");
      palette.className = "quick-palette";
      palette.setAttribute("role", "group");
      palette.setAttribute("aria-label", "Quick colours");
      const buttons = [];
      for (const color of ["#000000", "#FFFFFF", "#FF0000", "#FF9600", "#00FF64", "#00FFFF", "#0044FF", "#C800FF", "#FF00C8"]) {
        const button = doc.createElement("button");
        button.type = "button";
        button.className = "quick-swatch";
        button.style.setProperty("--swatch", color);
        button.title = color;
        button.setAttribute("aria-label", `Use ${color}`);
        button.addEventListener("click", () => {
          if (picker.disabled) return;
          picker.value = color;
          picker.dispatchEvent(new doc.defaultView.Event("input", {bubbles: true}));
        });
        palette.append(button);
        buttons.push({button, color});
      }
      control.append(palette);
      palettes.push({picker, buttons});
    }
    return {sync(metric, context, defaults) {
      for (const item of entries) item.sync(metric, context, defaults);
      for (const refresh of directions) refresh();
      for (const {picker, buttons} of palettes) {
        for (const {button, color} of buttons) {
          button.disabled = picker.disabled;
          button.setAttribute("aria-pressed", String(picker.value.toUpperCase() === color));
        }
      }
    }};
  }
  return {sliderSpec, sliderValue, sourceValue, valueLabel, setup};
});
