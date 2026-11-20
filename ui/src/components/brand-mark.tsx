type BrandMarkProps = {
  className?: string
  labelled?: boolean
}

export function BrandMark({ className, labelled = false }: BrandMarkProps) {
  return (
    <svg
      aria-hidden={labelled ? undefined : true}
      aria-label={labelled ? "HARNS gated H mark" : undefined}
      className={className}
      role={labelled ? "img" : undefined}
      viewBox="0 0 318 297"
    >
      {labelled && <title>HARNS gated H mark</title>}
      <path fill="currentColor" fillRule="evenodd" d="M16 16 H100 V147 H124 V109 H199 V147 H221 V16 H302 V281 H221 V184 H176 V129 H146 V184 H100 V281 H16 Z M37 36 H61 V259 H37 Z M259 36 H282 V259 H259 Z" />
      <rect x="158" y="158" width="7" height="13" rx="1.5" fill="currentColor" />
    </svg>
  )
}
