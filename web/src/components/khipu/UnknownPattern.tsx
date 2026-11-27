/** Hatched pattern used for codes with no RGB in the source catalog. Render once per SVG. */
export function UnknownPatternDef() {
  return (
    <pattern id="kv-unknown" width="4" height="4" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
      <rect width="4" height="4" fill="#504945" />
      <line x1="0" y1="0" x2="0" y2="4" stroke="#928374" strokeWidth="1.5" />
    </pattern>
  )
}
