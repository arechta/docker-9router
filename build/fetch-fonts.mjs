#!/usr/bin/env node
// Saves the Google font files the dashboard needs, so the image build can run without network.
// Run it only when a new upstream version uses another font: the offline build then stops with
// "Missing mocked response for URL: <url>". Usage: node build/fetch-fonts.mjs <url> [<url> ...]
import fs from "node:fs";
import path from "node:path";
import { createHash } from "node:crypto";

const OUT = path.join(import.meta.dirname, "fonts");
// Google picks the file format by browser; this one gets WOFF2, the same as Next.js asks for.
const headers = {
  "User-Agent":
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/104.0.0.0 Safari/537.36",
};

async function get(url) {
  const res = await fetch(url, { headers, signal: AbortSignal.timeout(20000) });
  if (!res.ok) throw new Error(`${res.status} for ${url}`);
  return Buffer.from(await res.arrayBuffer());
}

const urls = process.argv.slice(2);
if (urls.length === 0) urls.push("https://fonts.googleapis.com/css2?family=Inter:wght@100..900&display=swap");
fs.mkdirSync(OUT, { recursive: true });

const responses = {};
for (const url of urls) {
  let css = (await get(url)).toString("utf8");
  for (const src of new Set([...css.matchAll(/url\((https:\/\/fonts\.gstatic\.com\/[^)]+\.woff2)\)/g)].map((m) => m[1]))) {
    const data = await get(src);
    if (data.subarray(0, 4).toString("latin1") !== "wOF2") throw new Error(`not a WOFF2 file: ${src}`);
    const name = `${createHash("sha256").update(data).digest("hex").slice(0, 16)}.woff2`;
    fs.writeFileSync(path.join(OUT, name), data);
    css = css.replaceAll(src, `@DIR@/${name}`);
    console.log(name, data.length, src);
  }
  if (/url\(https?:/.test(css)) throw new Error("a font address was not replaced");
  responses[url] = css;
}
fs.writeFileSync(
  path.join(OUT, "google-fonts.cjs"),
  "// Written by build/fetch-fonts.mjs. Next.js reads it through NEXT_FONT_GOOGLE_MOCKED_RESPONSES.\n" +
    `const saved = ${JSON.stringify(responses, null, 2)};\n` +
    'module.exports = Object.fromEntries(Object.entries(saved).map(([k, v]) => [k, v.replaceAll("@DIR@", __dirname)]));\n',
);
