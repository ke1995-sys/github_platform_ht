export function buildVariableCategories(functionsData) {
  const grouped = {}

  if (Array.isArray(functionsData)) {
    functionsData.forEach((func) => {
      const category = func.category || '未分类'
      if (!grouped[category]) grouped[category] = []
      grouped[category].push({
        name: func.name,
        syntax: func.syntax,
        desc: func.description || func.desc || '',
        example: func.example
      })
    })
  } else if (functionsData && typeof functionsData === 'object') {
    Object.entries(functionsData).forEach(([category, funcs]) => {
      if (!Array.isArray(funcs)) return
      grouped[category] = funcs.map((func) => ({
        name: func.name,
        syntax: func.syntax,
        desc: func.description || func.desc || '',
        example: func.example
      }))
    })
  }

  const categoryOrder = ['随机数', '测试数据', '字符串', '编码转换', '加密', '时间日期', 'Crontab', '未分类']
  const ordered = []
  categoryOrder.forEach((category) => {
    if (grouped[category]) {
      ordered.push({ label: category, variables: grouped[category] })
      delete grouped[category]
    }
  })
  Object.entries(grouped).forEach(([category, variables]) => {
    ordered.push({ label: category, variables })
  })
  return ordered
}

/** 从任务描述解析内联声明的变量名 */
export function parseDeclaredVariableNames(taskDescription = '') {
  const names = new Set()
  const text = taskDescription || ''

  const bracketPattern = /\[保存为\s*(\w+)\]/gi
  let match
  while ((match = bracketPattern.exec(text)) !== null) {
    if (match[1]) names.add(match[1].trim())
  }

  const bracePattern = /(?<!\{)\{(\w+)\}\s*=/g
  while ((match = bracePattern.exec(text)) !== null) {
    if (match[1]) names.add(match[1].trim())
  }

  const blockPattern = /\{\{#(\w+)\}\}/g
  while ((match = blockPattern.exec(text)) !== null) {
    if (match[1]) names.add(match[1].trim())
  }

  return Array.from(names)
}
