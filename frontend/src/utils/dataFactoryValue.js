/**
 * 从数据工厂历史记录中提取可插入的文本值
 */
export function extractDataFactoryValue(record) {
  if (!record?.output_data) return null

  const output = record.output_data

  if (typeof output === 'string') {
    return output
  }

  const directFields = ['result', 'output_data', 'value', 'data', 'output', 'content']
  for (const field of directFields) {
    if (output[field] !== undefined && output[field] !== null) {
      return typeof output[field] === 'string' ? output[field] : JSON.stringify(output[field])
    }
  }

  if (typeof output === 'object') {
    return JSON.stringify(output)
  }

  return String(output)
}
