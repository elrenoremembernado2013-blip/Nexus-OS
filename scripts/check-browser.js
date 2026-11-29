#!/usr/bin/env node
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const source = fs.readFileSync("apps/browser.js", "utf8");
const sandbox = {
  URL,
  window: {
    NexusAppRegistry: {
      register() {}
    }
  }
};
vm.runInNewContext(source, sandbox, { filename: "apps/browser.js" });

const browser = sandbox.window.NexusBrowser;
assert.ok(browser, "NexusBrowser should initialize");

assert.equal(browser.validateExternalUrl("https://example.com"), "https://example.com/");
assert.equal(browser.validateExternalUrl("http://example.com/test?q=1"), "http://example.com/test?q=1");
assert.equal(browser.validateExternalUrl("example.com"), "https://example.com/");
assert.equal(browser.validateExternalUrl("  linuxmint.com/verify.php  "), "https://linuxmint.com/verify.php");

assert.equal(browser.validateExternalUrl("javascript:alert(1)"), null);
assert.equal(browser.validateExternalUrl("data:text/html,<script>alert(1)</script>"), null);
assert.equal(browser.validateExternalUrl("file:///etc/passwd"), null);
assert.equal(browser.validateExternalUrl("ftp://example.com"), null);
assert.equal(browser.validateExternalUrl("https://bad host"), null);
assert.equal(browser.validateExternalUrl(""), null);
assert.equal(browser.validateExternalUrl("http://"), null);
assert.equal(browser.buildSearchUrl("linux mint xfce", "duckduckgo"), "https://duckduckgo.com/?q=linux%20mint%20xfce");
assert.equal(browser.buildSearchUrl("nexus", "wikipedia"), "https://en.wikipedia.org/wiki/Special:Search?search=nexus");
assert.equal(browser.buildSearchUrl("   "), null);

function makeElement(tag = "div") {
  const listeners = new Map();
  const children = [];
  const attrs = new Map();
  return {
    tagName: tag.toUpperCase(),
    children,
    style: {},
    value: "",
    textContent: "",
    disabled: false,
    append(...nodes) {
      nodes.forEach(node => {
        if (node && typeof node === "object") {
          node.parentNode = this;
          children.push(node);
        }
      });
    },
    replaceChildren(...nodes) {
      children.length = 0;
      this.append(...nodes);
    },
    addEventListener(type, fn) {
      if (!listeners.has(type)) listeners.set(type, new Set());
      listeners.get(type).add(fn);
    },
    removeEventListener(type, fn) {
      listeners.get(type)?.delete(fn);
    },
    setAttribute(name, value) {
      attrs.set(name, String(value));
    },
    click() {
      if (this.disabled) return;
      for (const fn of listeners.get("click") || []) fn({ target: this, preventDefault() {} });
    }
  };
}

function mountBrowser(openImpl) {
  let registered = null;
  const store = new Map();
  const body = makeElement("body");
  const window = {
    localStorage: {
      getItem: key => store.has(key) ? store.get(key) : null,
      setItem: (key, value) => store.set(key, String(value))
    },
    open: openImpl,
    NexusAppRegistry: {
      register(app) {
        registered = app;
      }
    }
  };
  const document = { body, createElement: tag => makeElement(tag) };
  const context = { URL, window, document };
  vm.createContext(context);
  vm.runInContext(source, context);
  const elements = {
    "#browserUrl": makeElement("input"),
    "#browserEngine": makeElement("select"),
    "#browserMsg": makeElement("p"),
    "#browserBookmarks": makeElement("div"),
    "#browserGo": makeElement("button"),
    "#browserBookmarkAdd": makeElement("button")
  };
  elements["#browserEngine"].value = "duckduckgo";
  const root = { querySelector: selector => elements[selector] || null };
  const cleanup = registered.mount(root);
  return { elements, cleanup };
}

// A new tab is opened without the noopener feature so we can synchronously
// sever opener before navigation. This avoids treating noopener's null return
// value as a popup-blocked result.
{
  const calls = [];
  const opened = { opener: {}, location: { href: "about:blank" } };
  const mounted = mountBrowser((...args) => {
    calls.push(args);
    return opened;
  });
  mounted.elements["#browserUrl"].value = "https://example.com/";
  mounted.elements["#browserGo"].click();
  assert.equal(calls.length, 1);
  assert.deepEqual(calls[0], ["about:blank", "_blank"]);
  assert.equal(opened.opener, null, "new tab opener must be severed before navigation");
  assert.equal(opened.location.href, "https://example.com/");
  assert.match(mounted.elements["#browserMsg"].textContent, /Opened https:\/\/example\.com\/ in a new tab/);
  mounted.cleanup();
}

// A genuinely blocked popup is reported without throwing.
{
  const mounted = mountBrowser(() => null);
  mounted.elements["#browserUrl"].value = "example.com";
  mounted.elements["#browserGo"].click();
  assert.match(mounted.elements["#browserMsg"].textContent, /did not open a new tab/);
  mounted.cleanup();
}

console.log("PASS Browser URL validation, search URLs, safe new-tab launch, and popup-blocked reporting tests");
