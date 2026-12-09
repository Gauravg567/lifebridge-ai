// Pure helper tests, no browser, API key or npm packages needed.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const script = fs.readFileSync(path.join(__dirname, '../static/js/script.js'), 'utf8');
const helpers = script.split('// BEGIN reliability helpers')[1].split('\n').slice(1).join('\n').split('// END reliability helpers')[0];
const {sameAttachments, followupText, typedViewWithMedia} = vm.runInNewContext(helpers + '\n;({sameAttachments, followupText, typedViewWithMedia})');
test('unchanged attachments use object identity', () => { const f = {}; assert.equal(sameAttachments([f], [f]), true); assert.equal(sameAttachments([f], [{}]), false); assert.equal(sameAttachments([f], []), false); });
test('media-only update requires user confirmation', () => { assert.equal(followupText('', 'Stairs are dry.', 'flood', false), null); assert.equal(followupText('', 'Stairs are dry.', 'flood', true), 'I report that flooding is happening now.\n\nStairs are dry.'); });
test('unknown category cannot be promoted to a report', () => assert.equal(followupText('', 'Dry stairs.', 'unknown', true), null));
test('typed report context is retained', () => assert.equal(followupText('Water is rising.', 'Stairs are dry.', 'flood', false), 'Water is rising.\n\nStairs are dry.'));
test('failed or relevant media cannot yield a LOW badge', () => { assert.equal(typedViewWithMedia({urgency:'low'}, null).urgency, 'unknown'); assert.equal(typedViewWithMedia({urgency:'low'}, {possible_category:'flood'}).urgency, 'unknown'); });
test('critical typed warnings are not downgraded', () => assert.equal(typedViewWithMedia({urgency:'critical'}, null).urgency, 'critical'));
