#!/usr/bin/env node
// check-locks.mjs <time> <package-lock.json> ...  Exit code 1: a package without checksum or from another source.
// Report: size, sources, integrity, install scripts, musl binaries, and every version younger than the cutoff.
import fs from "node:fs";
const [cut, ...files] = process.argv.slice(2);
const cutoff = Date.parse(cut);
let bad = 0;
for (const f of files) {
  const pk = JSON.parse(fs.readFileSync(f)).packages;
  const list = Object.entries(pk).filter(([k]) => k);
  const noInt = list.filter(([, v]) => !v.integrity?.startsWith("sha512-") && !v.inBundle && !v.link).map(([k]) => k);
  const foreign = list.filter(([, v]) => v.resolved && !v.resolved.startsWith("https://registry.npmjs.org/")).map(([k]) => k);
  const scripts = list.filter(([, v]) => v.hasInstallScript).map(([k, v]) => `${k}@${v.version}`);
  const musl = list.filter(([k]) => /linux-x64-musl/.test(k)).map(([k, v]) => `${k.replace(/^.*node_modules\//, "")}@${v.version}`);
  console.log(`\n${f}\n  packages ${list.length}, without sha512 ${noInt.length} ${noInt}, not from npmjs ${foreign.length} ${foreign}`);
  console.log(`  install scripts: ${scripts.join(", ") || "none"}\n  musl x64: ${musl.join(", ") || "none"}`);
  bad += noInt.length + foreign.length;
  const names = new Map();
  for (const [k, v] of list) { if (v.inBundle) continue; const n = v.name ?? k.replace(/^.*node_modules\//, ""); (names.get(n) ?? names.set(n, new Set()).get(n)).add(v.version); }
  const q = [...names]; const young = []; let unknown = 0;
  await Promise.all(Array.from({ length: 16 }, async () => {
    for (let e; (e = q.pop()); ) {
      let j; for (let i = 0; i < 4 && !j; i++) try { j = await (await fetch("https://registry.npmjs.org/" + e[0].replace("/", "%2f"), { signal: AbortSignal.timeout(20000) })).json(); } catch {}
      for (const v of e[1]) { const t = j?.time?.[v]; if (!t) { unknown++; console.log("  no date", e[0], v); } else if (Date.parse(t) > cutoff) young.push(`${t.slice(0, 16)} ${e[0]}@${v}`); }
    }
  }));
  console.log(`  names ${names.size}, date unknown ${unknown}, younger than ${cut}: ${young.length}`);
  for (const y of young.sort()) console.log("   ", y);
}
process.exit(bad ? 1 : 0);
