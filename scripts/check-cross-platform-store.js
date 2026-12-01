#!/usr/bin/env node
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const source = fs.readFileSync("apps/store-catalog.js", "utf8");
const sandbox = {
  window: {
    localStorage: {
      getItem: () => null,
      setItem() {},
      removeItem() {},
    },
    addEventListener() {},
  },
};
vm.runInNewContext(source, sandbox, { filename: "apps/store-catalog.js" });
const entries = sandbox.window.NexusApplicationCatalog.getAll();
const byId = new Map(entries.map(entry => [entry.id, entry]));

for (const id of ["steam", "gamemode", "lutris", "heroic", "bottles", "waydroid", "apple-macos-ecosystem"]) {
  assert.ok(byId.has(id), `Store must include cross-platform listing ${id}`);
}

for (const [id, sourceName, packageId] of [
  ["steam", "apt", "steam-installer"],
  ["gamemode", "apt", "gamemode"],
  ["lutris", "flatpak", "net.lutris.Lutris"],
  ["heroic", "flatpak", "com.heroicgameslauncher.hgl"],
  ["bottles", "flatpak", "com.usebottles.bottles"],
  ["waydroid", "apt", "waydroid"],
]) {
  const entry = byId.get(id);
  assert.equal(entry.linuxPackage?.source, sourceName, `${id} must use a real Linux package backend`);
  assert.equal(entry.linuxPackage?.id, packageId, `${id} must use its documented package ID`);
  assert.notEqual(entry.capability, "functional", `${id} must not claim cross-OS apps are universally functional`);
}

const apple = byId.get("apple-macos-ecosystem");
assert.equal(apple.linuxPackage, undefined, "Apple compatibility guidance must not advertise an installable Linux package");
assert.equal(apple.compatStatus, "Unsupported", "Direct Apple binary execution must remain clearly unsupported");

const compatibilityDocs = fs.readFileSync("docs/CROSS_PLATFORM_COMPATIBILITY.md", "utf8");
assert.match(compatibilityDocs, /Windows/i);
assert.match(compatibilityDocs, /Waydroid/i);
assert.match(compatibilityDocs, /Unsupported/i);

console.log("PASS Cross-platform Store listings, package IDs, and compatibility boundaries");
