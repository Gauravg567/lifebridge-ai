// Tests for deterministic presentation-only question filtering and risk styling.
const test = require('node:test');
const assert = require('node:assert/strict');
const {compactQuestions,severityClass} = require('../static/js/incident_logic.js');
const compact=(a,b,c,raw="I report that flooding is happening now. Two people need help.")=>Array.from(compactQuestions(a,b,c,raw));
const flood={ai_analyzed:true,category:'flood',temporality:'current',immediate_danger:true,reported_facts:[{evidence_verified_in_input:true,evidence:'two people need help'}]};
const count='How many people need rescue or help moving, including anyone with limited mobility?';
const need='Does anyone currently need emergency assistance?';
const timing='Is this happening now, or is this older or illustrative material?';
test('equivalent route prompts combine, other safety questions retained',()=>{assert.deepEqual(compact(['If already known, is a dry, safe route to a higher floor available?','Has anyone been able to contact emergency responders?'],['If already known, is a dry and safe route to higher ground available?'],flood),['If already known, is a dry, safe route to a higher floor or higher ground available?','Has anyone been able to contact emergency responders?']);});
test('matched explicit count removes repeat but preserves mobility',()=>{assert.deepEqual(compact([count],[need],flood),['Does anyone need help moving to safety, including anyone with limited mobility?']);});
test('unmatched quote does not remove count or emergency need',()=>{const uncertain={...flood,reported_facts:[{evidence_verified_in_input:false,evidence:'two people need help'}]};assert.deepEqual(compact([count],[need],uncertain),[count,need]);});
test('uncertain or negated count is not treated as known',()=>{for(const q of ['maybe two people need help','two people need help or three','not two people need help'])assert.deepEqual(compact([count],[need],{...flood,reported_facts:[{evidence_verified_in_input:true,evidence:q}]}),[count,need]);});
test('fragment of a negated or corrected full report does not suppress a count question',()=>{for(const raw of ['It is not true that two people need help.','Two people need help. Actually nobody needs help now.','Two people need help. Three people need help.'])assert.deepEqual(compact([count],[need],flood,raw),[count,need]);});
test('typed incident current does not establish attachment timing',()=>{assert.deepEqual(compact([],[timing],flood),['Do the attachments show this current incident, or are they older or illustrative?']);});
test('manual and media-only paths preserve questions',()=>{assert.deepEqual(compact([count],[need],{}),[count,need]);});
test('unrecognized distinct hazard prompts remain separate',()=>{assert.deepEqual(compact(['Is anyone injured?','Is anyone trapped?'],['is anyone injured?'],flood),['Is anyone injured?','Is anyone trapped?']);});
test('severity styles are allowlisted and not green',()=>{assert.equal(severityClass('HIGH'),'risk-level-high');assert.equal(severityClass('critical'),'risk-level-critical');assert.equal(severityClass('bogus'),'risk-level-unknown');});
