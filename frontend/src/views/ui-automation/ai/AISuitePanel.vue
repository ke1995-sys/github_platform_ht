<template>
  <div class="ai-suite-panel">
    <div class="panel-header">
      <el-input
        v-model="searchText"
        :placeholder="t('uiAutomation.ai.suite.searchPlaceholder')"
        clearable
        style="width: 280px;"
        @input="loadSuites"
      >
        <template #prefix><el-icon><Search /></el-icon></template>
      </el-input>
      <el-button type="primary" @click="openCreateDialog">
        <el-icon><Plus /></el-icon>
        {{ t('uiAutomation.ai.suite.newSuite') }}
      </el-button>
    </div>

    <el-table :data="suites" v-loading="loading" style="width: 100%; margin-top: 16px;">
      <el-table-column prop="name" :label="t('uiAutomation.ai.suite.suiteName')" min-width="180" />
      <el-table-column prop="description" :label="t('uiAutomation.common.description')" min-width="200" show-overflow-tooltip />
      <el-table-column :label="t('uiAutomation.ai.suite.caseCount')" width="100">
        <template #default="{ row }">{{ row.case_count || 0 }}</template>
      </el-table-column>
      <el-table-column :label="t('uiAutomation.ai.suite.executionStatus')" width="100">
        <template #default="{ row }">
          <el-tag :type="statusTagType(row.execution_status)" size="small">
            {{ statusText(row.execution_status) }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column :label="t('uiAutomation.ai.suite.passFail')" width="100">
        <template #default="{ row }">
          <span style="color:#67c23a">{{ row.passed_count || 0 }}</span>
          /
          <span style="color:#f56c6c">{{ row.failed_count || 0 }}</span>
        </template>
      </el-table-column>
      <el-table-column :label="t('uiAutomation.common.operation')" width="340" fixed="right">
        <template #default="{ row }">
          <div class="action-buttons">
            <div class="gif-switch" @click.stop>
              <span class="gif-label">{{ t('uiAutomation.ai.gifRecording') }}</span>
              <el-switch
                v-model="gifEnabledMap[row.id]"
                size="small"
              />
            </div>
            <el-button link type="primary" @click="editSuite(row)">{{ t('uiAutomation.common.edit') }}</el-button>
            <el-button
              v-if="row.execution_status !== 'running'"
              link
              type="success"
              @click="runSuite(row)"
              :loading="runningSuiteId === row.id"
            >
              {{ t('uiAutomation.common.run') }}
            </el-button>
            <el-button
              v-else
              link
              type="danger"
              @click="handleStopSuite(row)"
              :loading="stoppingSuiteId === row.id"
            >
              {{ t('uiAutomation.ai.stopExecution') }}
            </el-button>
            <el-button
              v-if="row.execution_status === 'running'"
              link
              type="primary"
              @click="openMonitorForSuite(row)"
            >
              {{ t('uiAutomation.ai.executionMonitor.viewProgress') }}
            </el-button>
            <el-button link type="danger" @click="deleteSuite(row.id)">{{ t('uiAutomation.common.delete') }}</el-button>
          </div>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog
      v-model="showDialog"
      :title="isEditing ? t('uiAutomation.ai.suite.editSuite') : t('uiAutomation.ai.suite.createSuite')"
      width="900px"
      :close-on-click-modal="false"
    >
      <el-form :model="form" :rules="formRules" ref="formRef" label-width="120px" class="suite-form">
        <el-form-item :label="t('uiAutomation.ai.suite.suiteName')" prop="name">
          <el-input v-model="form.name" />
        </el-form-item>
        <el-form-item :label="t('uiAutomation.common.description')">
          <el-input v-model="form.description" type="textarea" />
        </el-form-item>
        <el-form-item :label="t('testData.bindDataSource')">
          <ParameterDataSourceSelect v-model="form.parameter_data_source" />
        </el-form-item>
        <el-form-item :label="t('testData.failFast')" class="fail-fast-item">
          <div class="fail-fast-control">
            <el-switch v-model="form.data_driven_fail_fast" />
            <p class="form-hint">{{ t('testData.dataDrivenHint') }}</p>
          </div>
        </el-form-item>
        <el-form-item :label="t('uiAutomation.ai.suite.caseList')">
          <div class="case-selector">
            <div class="selector-panel">
              <div class="panel-title">{{ t('uiAutomation.ai.suite.availableCases') }}</div>
              <el-input v-model="caseSearchText" size="small" clearable :placeholder="t('uiAutomation.ai.caseList.searchPlaceholder')" />
              <el-table :data="filteredAvailableCases" height="280" style="margin-top: 8px;" @row-click="addCase">
                <el-table-column prop="name" :label="t('uiAutomation.ai.caseList.caseName')" min-width="160" />
                <el-table-column width="60">
                  <template #default="{ row }">
                    <el-button size="small" text @click.stop="addCase(row)">
                      <el-icon><ArrowRight /></el-icon>
                    </el-button>
                  </template>
                </el-table-column>
              </el-table>
            </div>
            <div class="selector-panel">
              <div class="panel-title">{{ t('uiAutomation.ai.suite.selectedCases') }} ({{ selectedCases.length }})</div>
              <el-table :data="selectedCases" height="320">
                <el-table-column prop="name" :label="t('uiAutomation.ai.caseList.caseName')" min-width="160" />
                <el-table-column width="120">
                  <template #default="{ $index }">
                    <el-button size="small" text :disabled="$index === 0" @click="moveUp($index)"><el-icon><Top /></el-icon></el-button>
                    <el-button size="small" text :disabled="$index === selectedCases.length - 1" @click="moveDown($index)"><el-icon><Bottom /></el-icon></el-button>
                    <el-button size="small" text type="danger" @click="removeCase($index)"><el-icon><Delete /></el-icon></el-button>
                  </template>
                </el-table-column>
              </el-table>
              <div class="suite-tip">{{ t('uiAutomation.ai.suite.variablePassTip') }}</div>
            </div>
          </div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showDialog = false">{{ t('uiAutomation.common.cancel') }}</el-button>
        <el-button type="primary" :loading="saving" @click="saveSuite">{{ t('uiAutomation.common.save') }}</el-button>
      </template>
    </el-dialog>

    <AIExecutionMonitor
      v-model="showMonitor"
      mode="suite"
      :suite-id="monitorSuiteId"
      :batch-id="monitorBatchId"
      :title="monitorTitle"
      @finished="handleMonitorFinished"
    />
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search, Plus, ArrowRight, Top, Bottom, Delete } from '@element-plus/icons-vue'
import AIExecutionMonitor from './AIExecutionMonitor.vue'
import ParameterDataSourceSelect from '@/components/ParameterDataSourceSelect.vue'
import {
  getAICases,
  getAISuites,
  createAISuite,
  updateAISuite,
  deleteAISuite,
  getAISuiteCases,
  addCaseToAISuite,
  removeCaseFromAISuite,
  updateAISuiteCaseOrder,
  runAISuite,
  stopAISuite
} from '@/api/ui_automation'

const { t } = useI18n()

const loading = ref(false)
const saving = ref(false)
const suites = ref([])
const allCases = ref([])
const searchText = ref('')
const caseSearchText = ref('')
const showDialog = ref(false)
const isEditing = ref(false)
const currentSuiteId = ref(null)
const selectedCases = ref([])
const runningSuiteId = ref(null)
const stoppingSuiteId = ref(null)
const gifEnabledMap = reactive({})
const showMonitor = ref(false)
const monitorSuiteId = ref(null)
const monitorBatchId = ref('')
const monitorTitle = ref('')
const activeBatchMap = ref({})
let pollTimer = null
const formRef = ref(null)

const form = reactive({ name: '', description: '', parameter_data_source: null, data_driven_fail_fast: false })
const formRules = computed(() => ({
  name: [{ required: true, message: t('uiAutomation.ai.suite.rules.nameRequired'), trigger: 'blur' }]
}))

const filteredAvailableCases = computed(() => {
  const selectedIds = new Set(selectedCases.value.map(item => item.id))
  const keyword = caseSearchText.value.trim().toLowerCase()
  return allCases.value.filter(item => {
    if (selectedIds.has(item.id)) return false
    if (!keyword) return true
    return item.name.toLowerCase().includes(keyword)
  })
})

const statusTagType = (status) => ({ passed: 'success', failed: 'danger', running: 'warning', stopped: 'warning' }[status] || 'info')
const statusText = (status) => ({
  not_run: t('uiAutomation.ai.suite.statusNotRun'),
  passed: t('uiAutomation.ai.suite.statusPassed'),
  failed: t('uiAutomation.ai.suite.statusFailed'),
  running: t('uiAutomation.ai.suite.statusRunning'),
  stopped: t('uiAutomation.ai.suite.statusStopped')
}[status] || status)

const loadSuites = async () => {
  loading.value = true
  try {
    const res = await getAISuites({ search: searchText.value })
    suites.value = res.data.results || res.data || []
    suites.value.forEach((item) => {
      if (gifEnabledMap[item.id] === undefined) {
        gifEnabledMap[item.id] = true
      }
    })
  } catch {
    ElMessage.error(t('uiAutomation.ai.suite.messages.loadFailed'))
  } finally {
    loading.value = false
  }
}

const loadAllCases = async () => {
  try {
    const res = await getAICases({ page_size: 1000 })
    allCases.value = res.data.results || []
  } catch {
    allCases.value = []
  }
}

const openCreateDialog = () => {
  isEditing.value = false
  currentSuiteId.value = null
  form.name = ''
  form.description = ''
  form.parameter_data_source = null
  form.data_driven_fail_fast = false
  selectedCases.value = []
  showDialog.value = true
}

const editSuite = async (row) => {
  isEditing.value = true
  currentSuiteId.value = row.id
  form.name = row.name
  form.description = row.description || ''
  form.parameter_data_source = row.parameter_data_source || null
  form.data_driven_fail_fast = row.data_driven_fail_fast === true
  showDialog.value = true
  try {
    const res = await getAISuiteCases(row.id)
    selectedCases.value = (res.data || []).map(item => ({
      id: item.ai_case?.id || item.ai_case_id,
      name: item.ai_case?.name || '',
      output_variables: item.ai_case?.output_variables || []
    }))
  } catch {
    selectedCases.value = []
  }
}

const addCase = (row) => {
  if (selectedCases.value.some(item => item.id === row.id)) return
  selectedCases.value.push({ id: row.id, name: row.name, output_variables: row.output_variables || [] })
}

const removeCase = (index) => selectedCases.value.splice(index, 1)
const moveUp = (index) => {
  const list = selectedCases.value
  ;[list[index - 1], list[index]] = [list[index], list[index - 1]]
}
const moveDown = (index) => {
  const list = selectedCases.value
  ;[list[index], list[index + 1]] = [list[index + 1], list[index]]
}

const syncSuiteCases = async (suiteId) => {
  const existing = await getAISuiteCases(suiteId)
  const existingList = existing.data || []
  const existingIds = existingList.map(item => item.ai_case?.id || item.ai_case_id)
  const targetIds = selectedCases.value.map(item => item.id)

  for (const item of existingList) {
    const caseId = item.ai_case?.id || item.ai_case_id
    if (!targetIds.includes(caseId)) {
      await removeCaseFromAISuite(suiteId, caseId)
    }
  }

  for (let index = 0; index < selectedCases.value.length; index += 1) {
    const caseId = selectedCases.value[index].id
    if (!existingIds.includes(caseId)) {
      await addCaseToAISuite(suiteId, { ai_case_id: caseId, order: index })
    }
  }

  await updateAISuiteCaseOrder(suiteId, {
    case_orders: selectedCases.value.map((item, order) => ({ ai_case_id: item.id, order }))
  })
}

const saveSuite = async () => {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    if (selectedCases.value.length === 0) {
      ElMessage.warning(t('uiAutomation.ai.suite.messages.caseRequired'))
      return
    }
    saving.value = true
    try {
      let suiteId = currentSuiteId.value
      if (isEditing.value) {
        await updateAISuite(suiteId, {
          name: form.name,
          description: form.description,
          parameter_data_source: form.parameter_data_source,
          data_driven_fail_fast: form.data_driven_fail_fast
        })
      } else {
        const res = await createAISuite({
          name: form.name,
          description: form.description,
          parameter_data_source: form.parameter_data_source,
          data_driven_fail_fast: form.data_driven_fail_fast
        })
        suiteId = res.data.id
      }
      await syncSuiteCases(suiteId)
      ElMessage.success(t('uiAutomation.ai.suite.messages.saveSuccess'))
      showDialog.value = false
      loadSuites()
    } catch {
      ElMessage.error(t('uiAutomation.ai.suite.messages.saveFailed'))
    } finally {
      saving.value = false
    }
  })
}

const runSuite = async (row) => {
  runningSuiteId.value = row.id
  try {
    const enableGif = gifEnabledMap[row.id] !== false
    const response = await runAISuite(row.id, { enable_gif: enableGif })
    monitorSuiteId.value = row.id
    monitorBatchId.value = response.data.batch_id || ''
    monitorTitle.value = row.name
    activeBatchMap.value[row.id] = monitorBatchId.value
    showMonitor.value = true
    ElMessage.success(t('uiAutomation.ai.suite.messages.runSuccess'))
    loadSuites()
  } catch {
    ElMessage.error(t('uiAutomation.ai.suite.messages.runFailed'))
    runningSuiteId.value = null
  }
}

const openMonitorForSuite = (row) => {
  monitorSuiteId.value = row.id
  monitorBatchId.value = activeBatchMap.value[row.id] || ''
  monitorTitle.value = row.name
  showMonitor.value = true
}

const handleStopSuite = async (row) => {
  stoppingSuiteId.value = row.id
  try {
    await stopAISuite(row.id)
    ElMessage.warning(t('uiAutomation.ai.messages.stopping'))
  } catch {
    ElMessage.error(t('uiAutomation.ai.messages.stopFailed'))
  } finally {
    stoppingSuiteId.value = null
  }
}

const handleMonitorFinished = () => {
  runningSuiteId.value = null
  loadSuites()
}

const startSuitePolling = () => {
  pollTimer = setInterval(() => {
    const hasRunning = suites.value.some(item => item.execution_status === 'running')
    if (hasRunning && !loading.value) {
      loadSuites()
    }
  }, 5000)
}

const deleteSuite = async (id) => {
  try {
    await ElMessageBox.confirm(
      t('uiAutomation.ai.suite.messages.deleteConfirm'),
      t('uiAutomation.messages.confirm.tip'),
      { type: 'warning' }
    )
    await deleteAISuite(id)
    ElMessage.success(t('uiAutomation.ai.suite.messages.deleteSuccess'))
    loadSuites()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error(t('uiAutomation.ai.suite.messages.deleteFailed'))
    }
  }
}

onMounted(() => {
  loadSuites()
  loadAllCases()
  startSuitePolling()
})

onUnmounted(() => {
  if (pollTimer) {
    clearInterval(pollTimer)
  }
})
</script>

<style scoped lang="scss">
.panel-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.case-selector {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
  width: 100%;
}

.selector-panel {
  border: 1px solid #ebeef5;
  border-radius: 4px;
  padding: 12px;
}

.panel-title {
  font-weight: 600;
  margin-bottom: 8px;
}

.suite-tip {
  margin-top: 8px;
  font-size: 12px;
  color: #909399;
  line-height: 1.5;
}

.action-buttons {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px;
  white-space: nowrap;

  .el-button {
    margin-left: 0;
    padding: 4px 6px;
  }
}

.gif-switch {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  margin-right: 4px;

  .gif-label {
    font-size: 12px;
    color: #606266;
    white-space: nowrap;
  }
}

.suite-form :deep(.el-form-item__label) {
  white-space: nowrap;
}

.fail-fast-item :deep(.el-form-item__content) {
  line-height: 1.5;
}

.fail-fast-control {
  display: flex;
  flex-direction: column;
  gap: 8px;
  width: 100%;
}

.form-hint {
  margin: 0;
  color: #909399;
  font-size: 12px;
  line-height: 1.6;
}
</style>
