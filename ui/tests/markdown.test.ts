import test from "node:test"
import assert from "node:assert/strict"
import { createElement } from "react"
import { renderToStaticMarkup } from "react-dom/server"
import Markdown from "react-markdown"
import { ExternalMarkdownLink, markdownComponents } from "../src/lib/markdown.ts"

test("model Markdown HTTPS links open outside the bridged webview", () => {
  const html = renderToStaticMarkup(createElement(Markdown, { components: markdownComponents }, "[Research source](https://example.org/research)"))
  assert.match(html, /href="https:\/\/example\.org\/research"/)
  assert.match(html, /target="_blank"/)
  assert.match(html, /rel="noopener noreferrer"/)
})

test("supplied anchor props cannot replace external-target isolation", () => {
  const html = renderToStaticMarkup(createElement(ExternalMarkdownLink, {
    href: "https://example.org", target: "_self", rel: "opener",
  }, "Source"))
  assert.match(html, /target="_blank"/)
  assert.match(html, /rel="noopener noreferrer"/)
  assert.doesNotMatch(html, /target="_self"|rel="opener"/)
})

test("React Markdown still removes javascript URLs before the anchor renderer", () => {
  const html = renderToStaticMarkup(createElement(Markdown, { components: markdownComponents }, "[Bad link](javascript:alert%281%29)"))
  assert.doesNotMatch(html, /href="javascript:/)
  assert.match(html, /target="_blank"/)
  assert.match(html, /rel="noopener noreferrer"/)
})
