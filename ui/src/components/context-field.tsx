import { cloneElement, useId, type ReactElement } from "react"

export function ContextField({ name, children, hint }: { name: string; children: ReactElement<{ id?: string; "aria-describedby"?: string }>; hint?: string }) {
  const id = useId()
  return <div className="field">
    <label htmlFor={id}>{name}</label>
    {cloneElement(children, { id, "aria-describedby": hint ? `${id}-hint` : undefined })}
    {hint && <small id={`${id}-hint`}>{hint}</small>}
  </div>
}
