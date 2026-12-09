// Regression tests for the actual shared request module.
const test = require('node:test');
const assert = require('node:assert/strict');
const {requestJson} = require('../static/js/incident_logic.js');

test('shared request preserves status, options, signal and JSON body', async () => {
  const controller = new AbortController();
  const options = {method: 'POST', body: 'report'};
  const result = await requestJson(async (url, actual) => {
    assert.equal(url, '/api/v1/analyze');
    assert.equal(actual.signal, controller.signal);
    assert.equal(actual.body, options.body);
    return {status: 503, json: async () => ({error: 'unavailable'})};
  }, '/api/v1/analyze', options, controller.signal);
  assert.deepEqual(result, {status: 503, body: {error: 'unavailable'}});
});

test('aborted and invalid JSON requests reject rather than masquerading as success', async () => {
  const controller = new AbortController();
  controller.abort();
  await assert.rejects(requestJson(async (_url, opts) => {
    opts.signal.throwIfAborted();
  }, '/test', {}, controller.signal), {name: 'AbortError'});
  await assert.rejects(requestJson(async () => ({status: 200, json: async () => {throw new SyntaxError('invalid');}}), '/test', {}), SyntaxError);
});


test('browser global exports the same helper contract as Node', () => {
  const fs = require('node:fs');
  const vm = require('node:vm');
  const path = require('node:path');
  const source = fs.readFileSync(path.join(__dirname, '../static/js/incident_logic.js'), 'utf8');
  const context = vm.createContext({});
  vm.runInContext(source, context);
  const browserApi = context.LifeBridgeLogic;
  assert.ok(browserApi);
  assert.equal(browserApi.severityClass('high'), 'risk-level-high');
  assert.equal(typeof browserApi.requestJson, 'function');
});
