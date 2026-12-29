import type { Asset } from "./desktop"

function searchText(value: string): string {
  return value.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase().replaceAll("ı", "i")
}

export function matchesMarketQuery(asset: Pick<Asset, "symbol" | "name" | "sector_label" | "aliases">, query: string): boolean {
  const available = [asset.symbol, asset.name, asset.sector_label, ...asset.aliases]
  const target = searchText(query.trim())
  return available.some(value => searchText(value).includes(target))
}
