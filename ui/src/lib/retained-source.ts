import type { ArtifactReference } from "./desktop"

export function artifactReference(value: unknown): ArtifactReference {
  if (!value || typeof value !== "object" || !("key" in value && "digest" in value && "size" in value) || Object.keys(value).length !== 3) throw new Error("The artifact reference requires a key, digest and byte size.")
  const { key, digest, size } = value
  if (typeof key !== "string" || !/^[0-9a-f]{64}$/.test(key) || digest !== key || typeof size !== "number" || !Number.isSafeInteger(size) || size < 1) throw new Error("Use a matching SHA-256 key and digest and a positive byte size.")
  return { key, digest, size }
}

export function canonicalInstant(input: string, label: string): string {
  const match = /^(\d{4}-\d{2}-\d{2}T(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d)(?:\.(\d{1,6}))?(Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)$/.exec(input.trim())
  const error = `${label} requires an ISO timestamp with seconds and an explicit UTC offset or Z.`
  if (!match) throw new Error(error)
  const [, clock, digits = "", zone] = match
  const parsed = new Date(`${clock}Z`)
  if (clock.startsWith("0000") || !Number.isFinite(parsed.getTime()) || parsed.toISOString().slice(0, 19) !== clock) throw new Error(error)
  const minutes = zone === "Z" ? 0 : (zone[0] === "-" ? -1 : 1) * (60 * Number(zone.slice(1, 3)) + Number(zone.slice(4)))
  const utc = new Date(parsed.getTime() - minutes * 60_000).toISOString().slice(0, 19)
  if (!/^\d{4}-/.test(utc) || utc.startsWith("0000")) throw new Error(error)
  const fraction = /[1-9]/.test(digits) ? `.${digits.padEnd(6, "0")}` : ""
  return `${utc}${fraction}+00:00`
}

export function encodeLocalFile(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    const unreadable = () => reject(new Error("The local file could not be read."))
    reader.onerror = unreadable
    reader.onabort = unreadable
    reader.onload = () => {
      const payload = typeof reader.result === "string" ? reader.result.split(",", 2)[1] : null
      if (payload) resolve(payload)
      else unreadable()
    }
    reader.readAsDataURL(file)
  })
}
