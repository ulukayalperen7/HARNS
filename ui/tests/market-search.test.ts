import assert from "node:assert/strict"
import test from "node:test"
import { matchesMarketQuery } from "../src/lib/market-search.ts"

test("Markets searches by ticker, Turkish company name, sector, and prior ticker", () => {
  const listing = { symbol: "TRALT", name: "Türk Altın", sector_label: "Mining", aliases: ["KOZAL"] }
  for (const query of [" tralt ", "turk altin", "TÜRK ALTIN", "mining", "kozal", ""]) {
    assert.ok(matchesMarketQuery(listing, query), query)
  }
  assert.equal(matchesMarketQuery(listing, "KOZAA"), false)
})
