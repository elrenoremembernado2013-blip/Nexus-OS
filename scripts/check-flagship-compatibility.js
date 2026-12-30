#!/usr/bin/env node
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const ROOT = path.resolve(__dirname, "..");
const context = { window: {} };
vm.runInNewContext(fs.readFileSync(path.join(ROOT, "apps/compatibility-policy.js"), "utf8"), context);
const policy = context.window.NexusCompatibilityPolicy;
assert.ok(policy, "shared NEXUS compatibility policy must register");

assert.equal(policy.normalizeArch("x86_64"), "amd64");
assert.equal(policy.normalizeArch("aarch64"), "arm64");
assert.equal(policy.normalizeArch("i686"), "i386");

const low = policy.selectProfile(490, "x86_64", "amd64");
assert.equal(low.id, "ultra-light");
assert.equal(low.edition, "lite or lite-lxqt");
assert.match(low.guidance, /outside this tier/);

const tablet = policy.selectProfile(490, "i686", "i386");
assert.equal(tablet.edition, "lite-i386");
const arm = policy.selectProfile(490, "aarch64", "arm64");
assert.equal(arm.edition, "lite-arm64");
assert.equal(policy.selectProfile(300, "x86_64", "amd64").id, "below-minimum");
assert.equal(policy.selectProfile(1536, "x86_64", "amd64").id, "balanced-lite");
assert.equal(policy.selectProfile(3072, "x86_64", "amd64").desktop, "Xfce");
assert.equal(policy.selectProfile(8192, "x86_64", "amd64").id, "creator");

const host512 = { host: { machine: "x86_64", dpkg_arch: "amd64", mem_total_mib: 490 } };
const steam512 = policy.assessApplication({
  id: "steam-proton-games", arch: ["amd64"], status: "Partially compatible"
}, host512);
assert.equal(steam512.status, "Needs more resources");
assert.equal(steam512.minimumRamMib, 4096);
assert.equal(steam512.resourceFit, "Below planning minimum");

const firefox1500 = policy.assessApplication({
  id: "firefox-linux", arch: ["amd64", "arm64"], status: "Native"
}, { host: { machine: "x86_64", dpkg_arch: "amd64", mem_total_mib: 1500 } });
assert.equal(firefox1500.status, "Compatible with limits");

const waydroid3g = policy.assessApplication({
  compatibilityProfileId: "fdroid-android",
  compatibilityArch: ["amd64", "arm64"],
  status: "Partially compatible"
}, { host: { machine: "x86_64", dpkg_arch: "amd64", mem_total_mib: 3072 } });
assert.equal(waydroid3g.status, "Needs more resources");

const wrongArch = policy.assessApplication({
  id: "notepadpp-win", arch: ["amd64", "i386"], status: "Compatible"
}, { host: { machine: "aarch64", dpkg_arch: "arm64", mem_total_mib: 8192 } });
assert.equal(wrongArch.status, "Unsupported");
assert.equal(wrongArch.resourceFit, "Architecture mismatch");

const unsupported = policy.assessApplication({
  id: "macos-app-dmg", arch: ["amd64", "arm64"], status: "Unsupported"
}, host512);
assert.equal(unsupported.status, "Unsupported");

const unknown = policy.assessApplication({ id: "unlisted-app", status: "Not tested" }, null);
assert.equal(unknown.status, "Not tested");
assert.match(unknown.reason, /unavailable/);

const html = fs.readFileSync(path.join(ROOT, "index.html"), "utf8");
assert.ok(html.indexOf("apps/compatibility-policy.js") < html.indexOf("apps/software-centre.js"));
assert.ok(html.indexOf("apps/compatibility-policy.js") < html.indexOf("apps/compatibility.js"));

console.log("PASS NEXUS adaptive flagship profiles, architecture gates, RAM fit, and Store/Compatibility policy contract");
