import assert from "node:assert/strict";
import { test } from "node:test";
import { readFile, mkdir, mkdtemp, writeFile } from "node:fs/promises";
import { resolve, join } from "node:path";
import { pathToFileURL } from "node:url";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { transformWithEsbuild } from "vite";

// Rendering checks only; these do not establish popup, clipboard or login acceptance.
test("provider address stays selectable without a popup or clipboard permission", async () => {
  const filename = resolve("shell/BrowserAddress.tsx");
  const source = await readFile(filename, "utf8");
  const transformed = await transformWithEsbuild(source, filename, {loader: "tsx", jsx: "automatic"});
  const cache = resolve("node_modules/.cache");
  await mkdir(cache, {recursive: true});
  const directory = await mkdtemp(join(cache, "provider-address-"));
  const module = join(directory, "BrowserAddress.mjs");
  await writeFile(module, transformed.code);
  const { BrowserAddress } = await import(pathToFileURL(module).href);
  const html = renderToStaticMarkup(createElement(BrowserAddress, {url: "https://example.invalid/authorize?state=unit-test", label: "Sign-in address"}));
  assert.match(html, /readonly=""/);
  assert.match(html, /https:\/\/example\.invalid\/authorize\?state=unit-test/);
  assert.match(html, /Copy address/);
  assert.match(html, /If the sign-in page does not open here/);
  assert.doesNotMatch(html, /<a |<iframe|<script/);
});
