const assert = require('node:assert/strict')
const { cancellationRate } = require('./cancellation')

assert.equal(cancellationRate(4320), 0)
assert.ok(cancellationRate(1440) > 0)
