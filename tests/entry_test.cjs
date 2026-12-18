// Run the actual script from the offline calculator with a minimal DOM.
const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const html = fs.readFileSync(require("node:path").join(__dirname, "../tools/entry.html"), "utf8");
assert.match(html, /<html lang="en-US">/);
const ids = new Map();
class Control {
    constructor() {
        this.attrs = {};
        this.events = {};
        this.style = {};
    }
    addEventListener(name, handler) { this.events[name] = handler; }
    setAttribute(name, value) { this.attrs[name] = value; }
    get valueAsNumber() { return this.value === "" ? NaN : Number(this.value); }
}
for (const [, key] of html.matchAll(/\sid="([\w-]+)"/g)) ids.set(key, new Control());
const buttons = [...html.matchAll(/\sdata-mode="(\w+)"/g)].map(([, mode]) =>
    Object.assign(new Control(), {dataset: {mode}}));
const id = name => ids.get(name);
id("preset").value = "shop";
const svg = new Control();
const document = {
    getElementById: id,
    querySelector: sel => sel === "svg" ? svg : null,
    querySelectorAll: sel => sel === "button[data-mode]" ? buttons : []
};
vm.runInNewContext(html.split("<script>")[1].split("</script>")[0], {document});

function choose(mode) {
    buttons.find(b => b.dataset.mode === mode).events.click();
    for (const button of buttons) {
        assert.equal(button.attrs["aria-pressed"], String(button.dataset.mode === mode));
    }
}
function input(key, value) {
    id(key).value = value;
    id(key).events.input();
    assert.equal(id("preset").value, "manual");
}

assert.equal(id("gapLabel").textContent, "5.25 cm gap");
for (const [key, bottom, top] of [
    ["shop", "5.25", "13.07"],
    ["tower", "9.27", "15.39"],
    ["home", "2.15", "8.79"],
    ["school", "3.87", "13.17"]
]) {
    id("preset").value = key;
    id("preset").events.change();
    choose("current");
    assert.equal(id("gapLabel").textContent, bottom + " cm gap");
    assert.match(id("warning").textContent, /support/);
    choose("sill");
    assert.equal(id("delta").textContent, "Lower by " + bottom + " cm");
    assert.equal(id("gapLabel").textContent, "Base at grade");
    assert.equal(id("warning").textContent, "");
    choose("flush");
    assert.equal(id("delta").textContent, "Lower by " + top + " cm");
    assert.match(id("summary").textContent, /flush with the sidewalk/);
    assert.match(id("warning").textContent, /pavement/);
}
for (const [key, value] of [["thickness", ""], ["factor", 0], ["thickness", -1], ["top", 1e308]]) {
    const old = id(key).value;
    input(key, value);
    assert.equal(svg.style.visibility, "hidden");
    assert.equal(id("delta").textContent, "Check your measurements");
    assert.equal(id("formula").textContent, "");
    input(key, old);
    assert.equal(svg.style.visibility, "visible");
}
input("ground", 0);
input("top", 0);
input("origin", -1);
input("thickness", .075);
input("factor", 1);
assert.equal(id("delta").textContent, "Raise by 100.00 cm");
input("origin", 0);
assert.equal(id("delta").textContent, "No adjustment needed");
assert.equal(id("gapLabel").textContent, "7.50 cm below grade");
choose("sill");
assert.equal(id("delta").textContent, "Raise by 7.50 cm");
console.log("PASS: 4 presets, 3 modes, custom heights, invalid inputs and recovery");
