import { createElement, type ComponentPropsWithoutRef } from "react"
import type { ExtraProps } from "react-markdown"

export function ExternalMarkdownLink({ node: _node, ...props }: ComponentPropsWithoutRef<"a"> & ExtraProps) {
  return createElement("a", { ...props, target: "_blank", rel: "noopener noreferrer" })
}

export const markdownComponents = { a: ExternalMarkdownLink }
