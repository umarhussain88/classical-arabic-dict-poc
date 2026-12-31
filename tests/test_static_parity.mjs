import assert from "node:assert/strict";
import fs from "node:fs";

global.window = {};
global.performance = { now: () => Date.now() };
global.fetch = async (url) => {
  const path = url.replace(/^\.\//, "dist/");
  if (!fs.existsSync(path)) {
    return { ok: false, status: 404 };
  }
  return {
    ok: true,
    json: async () => JSON.parse(fs.readFileSync(path, "utf8")),
  };
};

await import("../app/static/search_client.js");

const ok = await window.MujamStaticClient.tryInit();
assert.equal(ok, true, "Static search_index_slim.json failed to initialize");

const golden = JSON.parse(fs.readFileSync("tests/eval_queries.json", "utf8"));
let top1 = 0;

for (const item of golden) {
  const res = window.MujamStaticClient.search(item.query, 3);
  const got = res.results.map((r) => r.root_ar);
  assert.ok(
    got.includes(item.expected_root),
    `Static query '${item.query}' (${item.category}) expected '${item.expected_root}' in ${JSON.stringify(got)}`
  );
  if (got[0] === item.expected_root) top1 += 1;
}

assert.ok(top1 >= 47, `Expected >= 47/50 Top-1 accuracy in static JS client, got ${top1}/50`);

// Verify featured empty query parity & O(1) Buckwalter lookup
const featured = window.MujamStaticClient.search("", 5);
assert.equal(featured.mode, "featured");
assert.equal(featured.results.length, 5);

const nasr = await window.MujamStaticClient.getRootEntry("نصر");
assert.ok(nasr && nasr.lane_groups.length > 0 && nasr.lisan_entries.length > 0 && nasr.taj_entries.length > 0);
assert.equal("raw_text" in nasr.lisan_entries[0], false, "raw_text should be stripped from static entry JSON");
assert.equal("plain_text" in nasr.lane_groups[0].entries[0], false, "plain_text should be stripped from static entry JSON");

const nasrBw = await window.MujamStaticClient.getRootEntry("nSr");
assert.equal(nasrBw.summary.root_ar, "نصر");

console.log(`Static JS parity passed: ${golden.length}/${golden.length} Top-3, ${top1}/${golden.length} Top-1.`);
