/** Spanish labels for backend feature ids (definitions live in core/compare.py). */
export const FEATURE_LABELS: Record<string, string> = {
  log_n_cords: 'log10(nº de cuerdas colgantes)',
  n_groups: 'Nº de grupos validados',
  group_size_cv: 'Coef. de variación del tamaño de grupo',
  value_completeness: 'Proporción de cuerdas con valor completo',
  color_completeness: 'Proporción de cuerdas con color completo',
  mean_log10_value: 'Media de log10(valor)',
  max_decimal_place: 'Posición decimal del mayor valor (0 = unidades)',
  share_multiple_of_10: 'Proporción de valores ≥ 10 múltiplos de 10',
  sum_cord_share: 'Proporción de objetivos que son cuerdas suma',
  color_entropy_norm: 'Entropía normalizada de los colores',
  n_distinct_colors: 'Nº de símbolos de color distintos',
  compound_color_share: 'Proporción de cuerdas con color compuesto',
}
