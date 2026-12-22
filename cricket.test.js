import test from 'node:test';
import assert from 'node:assert';
import { nextBall, score } from './cricket.js';

test('wide does not count as a legal ball', () => {
  const b = nextBall(null, () => .96);
  assert.equal(b.total, 1); assert.equal(b.overs, '0.0');
});
test('over ends after six legal balls', () => {
  let b = null;
  for (let i = 0; i < 6; i++) b = nextBall(b, () => .5);
  assert.equal(b.overEnd, true); assert.equal(b.overRuns, 6);
});
test('prediction scoring', () => {
  assert.equal(score('6-10', 7), 10); assert.equal(score('0-5', 7), 3); assert.equal(score('0-5', 12), 0);
});
