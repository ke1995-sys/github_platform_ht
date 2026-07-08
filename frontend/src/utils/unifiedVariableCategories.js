/**
 * 统一变量助手分类：数据工厂函数 + 环境变量 + 参数化列
 */
export function buildUnifiedVariableCategories({
  functionCategories = [],
  environmentVariables = {},
  parameterSources = [],
  t = (key) => key,
}) {
  const categories = []

  if (functionCategories.length) {
    categories.push(...functionCategories)
  }

  const envRows = flattenEnvironmentVariables(environmentVariables).map((item) => ({
    kind: 'env',
    name: item.key,
    desc: t('common.testDataTools.envVariableDesc'),
    syntax: `{{${item.key}}}`,
    example: `{{${item.key}}}`,
    value: item.value,
  }))
  if (envRows.length) {
    categories.unshift({
      label: t('common.testDataTools.envVariables'),
      variables: envRows,
    })
  }

  const paramRows = []
  for (const source of parameterSources) {
    const columns = source.columns || []
    for (const column of columns) {
      paramRows.push({
        kind: 'param',
        name: column,
        sourceId: source.id,
        sourceName: source.name,
        desc: t('common.testDataTools.paramColumnDesc', { source: source.name }),
        syntax: `{{${column}}}`,
        example: `{{${column}}}`,
      })
    }
  }
  if (paramRows.length) {
    categories.unshift({
      label: t('common.testDataTools.paramColumns'),
      variables: paramRows,
    })
  }

  return categories
}

export function flattenEnvironmentVariables(variables) {
  const rows = []
  if (!variables || typeof variables !== 'object') {
    return rows
  }
  for (const [key, value] of Object.entries(variables)) {
    if (!key) continue
    if (value && typeof value === 'object' && ('currentValue' in value || 'initialValue' in value)) {
      rows.push({
        key,
        value: value.currentValue ?? value.initialValue ?? '',
      })
    } else {
      rows.push({ key, value })
    }
  }
  return rows
}

export async function loadParameterSourceColumns(getParameterSources, previewParameterSource) {
  const res = await getParameterSources({ is_active: 1 })
  const sources = res.data?.results || res.data || []
  const enriched = []

  for (const source of sources) {
    let columns = []
    try {
      const preview = await previewParameterSource(source.id)
      const rows = preview.data?.rows || []
      if (rows.length) {
        columns = Object.keys(rows[0]).filter((key) => key && key !== 'null')
      }
    } catch (error) {
      console.warn('preview parameter source failed', source.id, error)
    }
    enriched.push({
      id: source.id,
      name: source.name,
      source_type: source.source_type,
      columns,
    })
  }
  return enriched
}
