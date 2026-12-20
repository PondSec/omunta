// Run from the repository root with node tests/ux/wan_balance.cjs.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const js = fs.readFileSync("src/omunta/wallet/static/app.js", "utf8");
const fields = {};
const env = {
  $: id => fields[id] ??= {replaceChildren(value) {this.textContent = value;}},
  fmt: n => String(n), el: () => ({}), L: x => x, OV: null, preview: null
};
vm.runInNewContext(js.slice(js.indexOf("function renderBalances("), js.indexOf("function renderOverview(")), env);
env.renderBalances(false);
for (const n of [0, 123]) {
  env.OV = {balance:{spendable:n, largest_coin:n, coins:1, unverified_incoming:0, pending_outgoing:0}};
  env.renderBalances(true);
  for (const id of ["#bal-spendable", "#side-balance", "#send-available"]) {
    assert.equal(fields[id].textContent, String(n));
  }
  env.renderBalances(false);
  for (const id of ["#bal-spendable", "#side-balance", "#send-available", "#bal-unverified", "#bal-pending"]) {
    assert.equal(fields[id].textContent, "–");
  }
  assert.match(fields["#bal-coins"].textContent, /unavailable/);
}
env.preview = {amount: 456, step: 426, observed: 1700000000};
env.renderBalances(false);
assert.equal(fields["#bal-spendable"].textContent, "456");
assert.match(fields["#balance-label"].textContent, /426/);
assert.equal(fields["#send-available"].textContent, "–");
env.renderBalances(true);
assert.equal(fields["#bal-spendable"].textContent, "123");
