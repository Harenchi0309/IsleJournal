import assert from 'node:assert/strict'
import test from 'node:test'
import { isBottleCard } from '../Client/src/api/isBottleCard.js'

const card = {
  id: 5, name: '測試酒款', kind: '威士忌', abv: 46, photo: 1,
  label: null, imageId: null, makerId: 3, makerName: '測試酒廠'
}

test('accept zero, decimal and upper bound without coercion', () => {
  for (const abv of [0, 12.5, 46, 100]) {
    assert.equal(isBottleCard({ ...card, abv }), true, String(abv))
  }
})

test('reject invalid percentages including non-JSON JavaScript values', () => {
  for (const abv of [undefined, null, '46', false, NaN, Infinity, -Infinity, -1, 101]) {
    assert.equal(isBottleCard({ ...card, abv }), false, String(abv))
  }
})

test('require all nine fields even when a nullable image value is allowed', () => {
  assert.equal(isBottleCard(null), false)
  for (const field of Object.keys(card)) {
    const partial = { ...card }
    delete partial[field]
    assert.equal(isBottleCard(partial), false, field)
  }
})
