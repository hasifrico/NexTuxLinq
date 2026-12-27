"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const ui = require("../src/nextuxlinq/static/settings_ui.js");

test("brightness sentinel preserves leave unchanged, never sends zero brightness", () => {
  assert.deepEqual(ui.sliderSpec("fl-brightness", {}), {min:0,max:100,step:10});
  assert.equal(ui.sliderValue("fl-brightness", ""), "0");
  assert.equal(ui.sourceValue("fl-brightness", "0"), "");
  assert.equal(ui.sourceValue("fl-brightness", "70"), "70");
  assert.equal(ui.valueLabel("fl-brightness", ""), "Keep current");
});
test("integer settings and existing original character spacing keep exact semantics", () => {
  assert.deepEqual(ui.sliderSpec("character_spacing", {}), {min:-1,max:3,step:1});
  assert.equal(ui.valueLabel("character_spacing", "-1"), "Original");
  assert.equal(ui.valueLabel("precision", "0"), "Whole numbers");
  assert.equal(ui.valueLabel("precision", "2"), "2 decimals");
  assert.deepEqual(ui.sliderSpec("width", {}), {min:1,max:90,step:1});
});
test("custom metric ranges expand instead of clipping", () => {
  const metric = {default_minimum:0,default_maximum:100};
  assert.deepEqual(ui.sliderSpec("minimum", {value:"-40.25"}, metric), {min:-40.25,max:100,step:.1});
  assert.deepEqual(ui.sliderSpec("maximum", {value:"1000"}, metric), {min:0,max:1000,step:.1});
  assert.equal(ui.sliderSpec("minimum", {value:"1e308"}, {default_minimum:-1e308,default_maximum:1e308}), null);
  assert.equal(ui.sourceValue("minimum", "-40.25"), "-40.25");
});
test("animation speeds, time and intensity use correct units and original bounds", () => {
  assert.deepEqual(ui.sliderSpec("frame_ms", {min:"200",max:"5000",step:"100"}), {min:200,max:5000,step:100});
  assert.deepEqual(ui.sliderSpec("fl-effect-speed", {min:"0",max:"2",step:"0.05"}), {min:0,max:2,step:.05});
  assert.equal(ui.valueLabel("fl-region-effect-intensity", "0.25"), "25%");
  assert.equal(ui.valueLabel("fl-effect-speed", "0.25"), "0.25 cycles/s");
  assert.equal(ui.valueLabel("pixels_per_second", "5"), "5 px/s");
  assert.equal(ui.valueLabel("seconds_per_column", "2"), "2 s/column");
});

class Element {
  constructor(tag) { this.tagName=tag; this.children=[]; this.attributes=[]; this.dataset={}; this.style={setProperty(){}}; this.classList={add(){}}; this.handlers={}; this.value=""; this.min=""; this.max=""; this.step=""; this.disabled=false; this.id=""; this.parent=null; }
  append(...children){ for(const child of children){if(child.parent)child.parent.children=child.parent.children.filter(item=>item!==child);child.parent=this;this.children.push(child);} }
  replaceWith(child){ const i=this.parent.children.indexOf(this); this.parent.children[i]=child;child.parent=this.parent;this.parent=null; }
  closest(tag){let el=this.parent;while(el&&el.tagName!==tag)el=el.parent;return el;}
  setAttribute(name,value){const attr=this.attributes.find(item=>item.name===name);if(attr)attr.value=value;else this.attributes.push({name,value});}
  getAttribute(name){return this.attributes.find(item=>item.name===name)?.value ?? null;}
  addEventListener(type,handler){(this.handlers[type] ||= []).push(handler);}
  dispatchEvent(event){ for(const handler of this.handlers[event.type]||[]) handler(event); }
  querySelectorAll(selector){if(selector.includes('input[type="number"]'))return this.children.flatMap(el=>el.children.filter(child=>child.tagName==="input"));return [];}
}
function fixture(key, value, props={}) {
  const root=new Element("root"), label=new Element("label"), source=new Element("input");
  source.dataset.setting=key; source.value=value; Object.assign(source,props); label.append(source); root.append(label);
  const doc={createElement:tag=>new Element(tag),defaultView:{Event:class {constructor(type){this.type=type;}}}};
  const uiController=ui.setup(root,doc), field=root.children[0], range=field.children[1], readout=field.children[0].children[1];
  return {source,range,readout,uiController};
}
test("drag updates readout but only release emits canonical draft input", () => {
  const {source,range,readout,uiController}=fixture("frame_ms","550",{min:"200",max:"5000",step:"100"});
  let events=0; source.addEventListener("input",()=>events++);
  uiController.sync(null,"profile:region"); assert.equal(source.value,"550"); assert.equal(readout.textContent,"550 ms");
  range.value="800"; range.dispatchEvent({type:"input"}); assert.equal(readout.textContent,"800 ms"); assert.equal(source.value,"550");assert.equal(events,0);
  uiController.sync(null,"profile:region"); assert.equal(range.value,"800");
  range.dispatchEvent({type:"change"}); assert.equal(source.value,"800"); assert.equal(events,1);
});
test("profile changes discard pending edits and disabled source stays disabled",()=>{
  const {source,range,uiController}=fixture("precision","0",{min:"0",max:"2",step:"1"});
  uiController.sync(null,"first"); range.value="2"; range.dispatchEvent({type:"input"});
  source.value="1"; uiController.sync(null,"second"); range.dispatchEvent({type:"change"});assert.equal(source.value,"1");
  source.disabled=true; uiController.sync(null,"second");assert.equal(range.disabled,true);
});

test("metric units and reset targets follow the selected metric without editing the draft on sync", () => {
  const {source,range,readout,uiController}=fixture("maximum","104.25");
  const reset=readout.parent.children[2];
  let edits=0;
  source.addEventListener("input",()=>edits++);
  uiController.sync({unit:"C"},"cpu",{maximum:110});
  assert.equal(readout.textContent,"104.25 °C");
  range.value="80";
  range.dispatchEvent({type:"input"});
  assert.equal(readout.textContent,"80 °C");
  uiController.sync({unit:"%"},"gpu",{maximum:100});
  assert.equal(readout.textContent,"104.25%");
  assert.equal(edits,0);
  reset.dispatchEvent({type:"click"});
  assert.equal(source.value,"100");
  assert.equal(edits,1);
  uiController.sync({unit:"%"},"gpu",{maximum:100});
  assert.equal(reset.disabled,true);
});

test("reset brightness restores keep current through the change handler", () => {
  const {source,readout,uiController}=fixture("fl-brightness","60");
  let changes=0;
  source.addEventListener("change",()=>changes++);
  uiController.sync(null,"profile",{"fl-brightness":""});
  readout.parent.children[2].dispatchEvent({type:"click"});
  assert.equal(source.value,"");
  assert.equal(changes,1);
});
