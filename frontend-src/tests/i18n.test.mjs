import test from "node:test";
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";

const src = new URL("../src/", import.meta.url);

async function keys(language) {
  const all = {};
  for (const file of readdirSync(new URL(`i18n/${language}/`, src))) {
    const module = await import(new URL(`i18n/${language}/${file}`, src));
    for (const key of Object.keys(module.default)) {
      assert.ok(!(key in all), `${language}: ${key} is defined twice`);
      all[key] = module.default[key];
    }
  }
  return all;
}

function sources(dir = src, found = []) {
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const url = new URL(entry.name + (entry.isDirectory() ? "/" : ""), dir);
    if (entry.isDirectory() && entry.name !== "i18n") sources(url, found);
    else if (/\.(vue|js)$/.test(entry.name)) found.push(readFileSync(url, "utf8"));
  }
  return found;
}

test("German and English have the same keys and placeholders", async () => {
  const [de, en] = [await keys("de"), await keys("en")];
  assert.deepEqual(Object.keys(de).sort(), Object.keys(en).sort());
  const holes = (text) => (text.match(/\{\w+\}/g) || []).sort().join();
  for (const key of Object.keys(de)) assert.equal(holes(de[key]), holes(en[key]), key);
});

test("every text used in the source exists", async () => {
  const de = await keys("de");
  const missing = new Set();
  for (const source of sources())
    for (const match of source.matchAll(/\bt\(\s*["'`]([\w.]+)["'`]/g))
      if (!(match[1] in de)) missing.add(match[1]);
  assert.deepEqual([...missing], []);
});
