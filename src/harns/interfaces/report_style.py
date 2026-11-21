"""Typography and interaction styles embedded in offline HTML reports."""

REPORT_STYLE = """
* { box-sizing: border-box }
html { color-scheme: light }
body { max-width: 68rem; margin: auto; padding: clamp(1rem,4vw,3rem);
  background: white; color: #172633; font: 1rem/1.55 system-ui,sans-serif;
  font-variant-numeric: tabular-nums; overflow-wrap: anywhere }
h1 { font-size: clamp(1.7rem,4vw,2.65rem); font-weight: 640; letter-spacing: -.04em;
  line-height: 1.14; margin: 0 0 .5rem; text-wrap: balance }
h2 { margin: 2rem 0 .5rem; font-size: 1.25rem; letter-spacing: -.02em }
h3 { font-size: 1rem; margin-bottom: .35rem }
p,aside { max-width: 76ch }
.dateline,aside,.banner,.footer { color: #465963; font-size: .88rem }
.dateline { margin: 0 0 .65rem }
.table-scroll { overflow-x: auto }
table { border-collapse: collapse; width: 100%; font-size: .9rem }
th,td { padding: .55rem .7rem; border-bottom: 1px solid #dce2e5;
  text-align: start; vertical-align: top; overflow-wrap: normal }
thead th,.data tr:first-child th { background: #edf2f4; font-weight: 600 }
dl,.meta { display: grid; gap: .45rem 1rem; font-size: .92rem }
dl { grid-template-columns: minmax(6rem, 1fr) 3fr }
dd { margin: 0 }
.meta { grid-template-columns: repeat(auto-fit,minmax(min(14rem,100%),1fr)) }
.meta b { display: block }
details { margin: 1rem 0; border-top: 1px solid #ced8dd }
summary { cursor: pointer; color: #244c60; padding: .65rem .1rem; width: fit-content }
summary:hover { text-decoration: underline }
summary:focus-visible { outline: 2px solid #206686; outline-offset: 2px }
pre { white-space: pre-wrap; overflow-wrap: anywhere; font-size: .82rem }
@media print { body { max-width: none; padding: 0 } tr,h2,h3 { break-inside: avoid }
  h2,h3 { break-after: avoid } .table-scroll { overflow: visible } }
"""
