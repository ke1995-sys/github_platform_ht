import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import { useI18n } from 'vue-i18n'
import { getVariableFunctions } from '@/api/data-factory'
import { getParameterSources, previewParameterSource } from '@/api/test-data'
import { buildVariableCategories } from '@/utils/variableFunctions'
import {
  buildUnifiedVariableCategories,
  loadParameterSourceColumns,
} from '@/utils/unifiedVariableCategories'
import { extractDataFactoryValue } from '@/utils/dataFactoryValue'

/**
 * 统一「数据工厂 / 变量助手」插入逻辑，供 API / UI / AI / App 编辑器共用
 */
export function useTestDataInsert(options = {}) {
  const { t } = useI18n()

  const showDataFactorySelector = ref(false)
  const showVariableHelper = ref(false)
  const variableCategories = ref([])
  const parameterSources = ref([])
  const loading = ref(false)

  let insertTarget = null
  let onParameterSourceBind = options.onParameterSourceBind || null
  let environmentVariablesRef = options.environmentVariables || ref({})

  const resolveEnvironmentVariables = () => {
    if (typeof environmentVariablesRef === 'function') {
      return environmentVariablesRef() || {}
    }
    if (environmentVariablesRef && typeof environmentVariablesRef === 'object' && 'value' in environmentVariablesRef) {
      return environmentVariablesRef.value || {}
    }
    return environmentVariablesRef || {}
  }

  const bindTarget = (target) => {
    insertTarget = target || null
  }

  const targetFromField = (obj, field, mode = 'append') => ({
    getValue: () => obj?.[field] ?? '',
    setValue: (value) => {
      if (obj) obj[field] = value
    },
    mode,
  })

  const targetFromNestedField = (obj, parentField, field, mode = 'append') => ({
    getValue: () => obj?.[parentField]?.[field] ?? '',
    setValue: (value) => {
      if (obj && obj[parentField]) obj[parentField][field] = value
    },
    mode,
  })

  const openDataFactory = (target) => {
    if (target) bindTarget(target)
    showDataFactorySelector.value = true
  }

  const openVariableHelper = async (target) => {
    if (target) bindTarget(target)
    await refreshVariableCategories()
    showVariableHelper.value = true
  }

  const applyText = (text, mode) => {
    if (!insertTarget || text == null) return false

    if (typeof insertTarget.insert === 'function') {
      insertTarget.insert(text)
      return true
    }

    if (typeof insertTarget.setValue === 'function') {
      const current = typeof insertTarget.getValue === 'function' ? insertTarget.getValue() : ''
      const insertMode = mode || insertTarget.mode || 'append'
      if (insertMode === 'replace' || current === '' || current == null) {
        insertTarget.setValue(text)
      } else {
        insertTarget.setValue(String(current) + text)
      }
      return true
    }

    return false
  }

  const handleDataFactorySelect = (record) => {
    const value = extractDataFactoryValue(record)
    if (value == null) return

    if (!applyText(value)) {
      ElMessage.warning(t('common.testDataTools.noInsertTarget'))
      return
    }

    ElMessage.success(
      t('common.testDataTools.dataFactoryInserted', { name: record.tool_name || record.tool_name_display || '' })
    )
    showDataFactorySelector.value = false
  }

  const handleVariableSelect = (variable) => {
    if (!variable) return

    let text = variable.example || variable.syntax || ''
    let insertMode = 'append'

    if (variable.kind === 'env' || variable.kind === 'param') {
      text = variable.syntax || `{{${variable.name}}}`
    }

    if (!applyText(text, insertMode)) {
      ElMessage.warning(t('common.testDataTools.noInsertTarget'))
      return
    }

    if (variable.kind === 'param' && variable.sourceId && onParameterSourceBind) {
      onParameterSourceBind(variable.sourceId, variable)
    }

    const label = variable.kind === 'param'
      ? t('common.testDataTools.paramInserted', { name: variable.name })
      : variable.kind === 'env'
        ? t('common.testDataTools.envInserted', { name: variable.name })
        : t('common.testDataTools.variableInserted', { name: variable.name || '' })

    ElMessage.success(label)
    showVariableHelper.value = false
  }

  const loadVariableFunctions = async () => {
    try {
      const response = await getVariableFunctions()
      let functionsData = null

      if (response?.data) {
        if (Array.isArray(response.data)) {
          functionsData = response.data
        } else if (response.data.functions) {
          functionsData = response.data.functions
        } else if (typeof response.data === 'object') {
          functionsData = response.data
        }
      }

      return buildVariableCategories(functionsData || [])
    } catch (error) {
      console.error('加载变量函数失败:', error)
      return buildVariableCategories([])
    }
  }

  const loadParameterSourcesWithColumns = async () => {
    parameterSources.value = await loadParameterSourceColumns(getParameterSources, previewParameterSource)
    return parameterSources.value
  }

  const refreshVariableCategories = async () => {
    loading.value = true
    try {
      const functionCategories = await loadVariableFunctions()
      await loadParameterSourcesWithColumns()
      variableCategories.value = buildUnifiedVariableCategories({
        functionCategories,
        environmentVariables: resolveEnvironmentVariables(),
        parameterSources: parameterSources.value,
        t,
      })
    } finally {
      loading.value = false
    }
  }

  const setEnvironmentVariables = (vars) => {
    environmentVariablesRef = vars
  }

  const setParameterSourceBindHandler = (handler) => {
    onParameterSourceBind = handler
  }

  return {
    showDataFactorySelector,
    showVariableHelper,
    variableCategories,
    parameterSources,
    loading,
    bindTarget,
    targetFromField,
    targetFromNestedField,
    openDataFactory,
    openVariableHelper,
    handleDataFactorySelect,
    handleVariableSelect,
    loadVariableFunctions,
    loadParameterSourcesWithColumns,
    refreshVariableCategories,
    setEnvironmentVariables,
    setParameterSourceBindHandler,
  }
}
