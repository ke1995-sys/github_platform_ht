function getEnvironmentProjectId(env) {
  const projectRef = env?.ui_project ?? env?.project
  if (projectRef == null) return null
  return typeof projectRef === 'object' ? projectRef.id : Number(projectRef)
}

/**
 * Pick default environment: active LOCAL for project first, then active GLOBAL.
 */
export function resolveDefaultActiveEnvironmentId(environments, projectId = null) {
  if (!environments?.length) return null

  const normalizedProjectId = projectId != null ? Number(projectId) : null

  if (normalizedProjectId != null) {
    const localActive = environments.find(
      (env) =>
        env.scope === 'LOCAL' &&
        env.is_active &&
        getEnvironmentProjectId(env) === normalizedProjectId
    )
    if (localActive) return localActive.id
  }

  const globalActive = environments.find((env) => env.scope === 'GLOBAL' && env.is_active)
  return globalActive?.id ?? null
}

export function getEnvironmentVariableValue(variables, key) {
  if (!variables || !key) return ''
  const raw = variables[key]
  if (raw == null) return ''
  if (typeof raw === 'object') {
    if ('currentValue' in raw || 'initialValue' in raw) {
      return String(raw.currentValue ?? raw.initialValue ?? '').trim()
    }
    if ('value' in raw) {
      return String(raw.value ?? '').trim()
    }
  }
  return String(raw).trim()
}

export function validateUiEnvironmentForRun(environment, messages = {}) {
  const {
    noEnvironment = '请先选择执行环境',
    missingBaseUrl = '当前环境未配置 base_url，请在 UI 环境管理中为变量 base_url 填写项目地址',
  } = messages

  if (!environment) {
    return { ok: false, code: 'no_environment', message: noEnvironment }
  }

  const baseUrl = getEnvironmentVariableValue(environment.variables, 'base_url')
  if (!baseUrl) {
    return { ok: false, code: 'missing_base_url', message: missingBaseUrl }
  }

  return { ok: true, code: '', message: '' }
}
