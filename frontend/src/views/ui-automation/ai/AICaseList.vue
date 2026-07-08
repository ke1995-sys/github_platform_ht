<template>
  <div class="page-container">
    <div class="page-header">
      <h1 class="page-title">{{ $t('uiAutomation.ai.caseList.title') }}</h1>
    </div>

    <div class="card-container">
      <el-tabs v-model="activeTab">
        <el-tab-pane :label="$t('uiAutomation.ai.caseList.tabCases')" name="cases">
          <div class="tab-toolbar">
            <el-input
              v-model="searchText"
              :placeholder="$t('uiAutomation.ai.caseList.searchPlaceholder')"
              clearable
              @input="handleSearch"
              style="width: 300px;"
            >
              <template #prefix>
                <el-icon><Search /></el-icon>
              </template>
            </el-input>
            <el-button type="primary" @click="openCreateDialog">
              <el-icon><Plus /></el-icon>
              {{ $t('uiAutomation.ai.caseList.newCase') }}
            </el-button>
          </div>

          <el-table :data="cases" v-loading="loading" style="width: 100%; margin-top: 16px;">
            <el-table-column prop="name" :label="$t('uiAutomation.ai.caseList.caseName')" min-width="180" show-overflow-tooltip />
            <el-table-column prop="description" :label="$t('uiAutomation.common.description')" min-width="180" show-overflow-tooltip />
            <el-table-column prop="task_description" :label="$t('uiAutomation.ai.caseList.taskDescription')" min-width="280" show-overflow-tooltip />
            <el-table-column :label="$t('uiAutomation.ai.caseList.outputVariables')" width="120">
              <template #default="{ row }">
                {{ (row.output_variables || []).length }}
              </template>
            </el-table-column>
            <el-table-column prop="created_at" :label="$t('uiAutomation.common.createTime')" width="180" :formatter="formatDate" />
              <el-table-column :label="$t('uiAutomation.common.operation')" width="380" fixed="right">
              <template #default="{ row }">
                <div class="action-buttons">
                  <div class="gif-switch" @click.stop>
                    <span class="gif-label">{{ $t('uiAutomation.ai.gifRecording') }}</span>
                    <el-switch
                      v-model="gifEnabledMap[row.id]"
                      size="small"
                    />
                  </div>
                  <el-button
                    v-if="!isCaseRunning(row)"
                    link
                    type="success"
                    @click="runCase(row)"
                    :loading="startingCaseId === row.id"
                  >
                    {{ $t('uiAutomation.common.run') }}
                  </el-button>
                  <el-button
                    v-else
                    link
                    type="danger"
                    @click="handleStopCase(row)"
                    :loading="stoppingCaseId === row.id"
                  >
                    {{ $t('uiAutomation.ai.stopExecution') }}
                  </el-button>
                  <el-button
                    v-if="isCaseRunning(row)"
                    link
                    type="primary"
                    @click="openMonitorForCase(row)"
                  >
                    {{ $t('uiAutomation.ai.executionMonitor.viewProgress') }}
                  </el-button>
                  <el-button link type="primary" @click="editCase(row)">{{ $t('uiAutomation.common.edit') }}</el-button>
                  <el-button link type="danger" @click="deleteCase(row.id)">{{ $t('uiAutomation.common.delete') }}</el-button>
                </div>
              </template>
            </el-table-column>
          </el-table>

          <div class="pagination-container">
            <el-pagination
              v-model:current-page="pagination.currentPage"
              v-model:page-size="pagination.pageSize"
              :page-sizes="[10, 20, 50, 100]"
              layout="total, sizes, prev, pager, next, jumper"
              :total="total"
              @size-change="handleSizeChange"
              @current-change="handleCurrentChange"
            />
          </div>
        </el-tab-pane>

        <el-tab-pane :label="$t('uiAutomation.ai.suite.tabSuites')" name="suites">
          <AISuitePanel />
        </el-tab-pane>
      </el-tabs>
    </div>

    <AICaseFormDialog
      v-model="showFormDialog"
      :mode="formMode"
      :initial-data="formInitialData"
      :saving="saving"
      :suite-variable-names="suiteVariableNames"
      @submit="confirmSaveCase"
    />

    <AIExecutionMonitor
      v-model="showMonitor"
      mode="single"
      :execution-id="monitorExecutionId"
      :title="monitorTitle"
      @finished="handleMonitorFinished"
    />
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, onUnmounted, computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search, Plus } from '@element-plus/icons-vue'
import {
  getAICases,
  createAICase,
  updateAICase,
  deleteAICase,
  runAICase,
  getAIExecutionRecordDetail,
  stopAITask
} from '@/api/ui_automation'
import AICaseFormDialog from './AICaseFormDialog.vue'
import AISuitePanel from './AISuitePanel.vue'
import AIExecutionMonitor from './AIExecutionMonitor.vue'

const { t } = useI18n()
const activeTab = ref('cases')
const cases = ref([])
const loading = ref(false)
const searchText = ref('')
const total = ref(0)
const pagination = reactive({
  currentPage: 1,
  pageSize: 20
})

const showFormDialog = ref(false)
const formMode = ref('create')
const formInitialData = ref({})
const saving = ref(false)
const currentCaseId = ref(null)
const gifEnabledMap = reactive({})
const activeExecutionMap = reactive({})
const startingCaseId = ref(null)
const stoppingCaseId = ref(null)
const showMonitor = ref(false)
const monitorExecutionId = ref(null)
const monitorTitle = ref('')
let pollTimer = null

const isCaseRunning = (row) => !!activeExecutionMap[row.id]

const suiteVariableNames = computed(() => {
  const names = new Set()
  cases.value.forEach(item => {
    ;(item.output_variables || []).forEach(rule => {
      if (rule?.name) names.add(rule.name.trim())
    })
  })
  return Array.from(names)
})

const loadCases = async () => {
  loading.value = true
  try {
    const response = await getAICases({
      page: pagination.currentPage,
      page_size: pagination.pageSize,
      search: searchText.value
    })
    cases.value = response.data.results || []
    total.value = response.data.count || 0
    cases.value.forEach((item) => {
      if (gifEnabledMap[item.id] === undefined) {
        gifEnabledMap[item.id] = true
      }
    })
  } catch (error) {
    console.error('获取用例列表失败:', error)
    ElMessage.error(t('uiAutomation.ai.caseList.messages.loadFailed'))
  } finally {
    loading.value = false
  }
}

const handleSearch = () => {
  pagination.currentPage = 1
  loadCases()
}

const handleSizeChange = () => {
  pagination.currentPage = 1
  loadCases()
}

const handleCurrentChange = () => {
  loadCases()
}

const openCreateDialog = () => {
  formMode.value = 'create'
  currentCaseId.value = null
  formInitialData.value = {}
  showFormDialog.value = true
}

const editCase = (row) => {
  formMode.value = 'edit'
  currentCaseId.value = row.id
  formInitialData.value = {
    name: row.name,
    description: row.description,
    task_description: row.task_description,
    output_variables: row.output_variables || []
  }
  showFormDialog.value = true
}

const confirmSaveCase = async (payload) => {
  saving.value = true
  try {
    if (formMode.value === 'create') {
      await createAICase(payload)
      ElMessage.success(t('uiAutomation.ai.caseList.messages.createSuccess'))
    } else {
      await updateAICase(currentCaseId.value, payload)
      ElMessage.success(t('uiAutomation.ai.caseList.messages.updateSuccess'))
    }
    showFormDialog.value = false
    loadCases()
  } catch (error) {
    console.error('保存失败:', error)
    ElMessage.error(
      formMode.value === 'create'
        ? t('uiAutomation.ai.caseList.messages.createFailed')
        : t('uiAutomation.ai.caseList.messages.updateFailed')
    )
  } finally {
    saving.value = false
  }
}

const deleteCase = async (id) => {
  try {
    await ElMessageBox.confirm(
      t('uiAutomation.ai.caseList.messages.deleteConfirm'),
      t('uiAutomation.messages.confirm.tip'),
      {
        confirmButtonText: t('uiAutomation.common.confirm'),
        cancelButtonText: t('uiAutomation.common.cancel'),
        type: 'warning'
      }
    )
    await deleteAICase(id)
    ElMessage.success(t('uiAutomation.ai.caseList.messages.deleteSuccess'))
    loadCases()
  } catch (error) {
    if (error !== 'cancel') {
      console.error('删除失败:', error)
      ElMessage.error(t('uiAutomation.ai.caseList.messages.deleteFailed'))
    }
  }
}

const runCase = async (row) => {
  startingCaseId.value = row.id
  try {
    const enableGif = gifEnabledMap[row.id] !== false
    const response = await runAICase(row.id, { enable_gif: enableGif })
    activeExecutionMap[row.id] = response.data.execution_id
    monitorExecutionId.value = response.data.execution_id
    monitorTitle.value = row.name
    showMonitor.value = true
    ElMessage.success(t('uiAutomation.ai.caseList.messages.runSuccess'))
  } catch (error) {
    console.error('执行失败:', error)
    ElMessage.error(t('uiAutomation.ai.caseList.messages.runFailed'))
  } finally {
    startingCaseId.value = null
  }
}

const openMonitorForCase = (row) => {
  monitorExecutionId.value = activeExecutionMap[row.id] || null
  monitorTitle.value = row.name
  showMonitor.value = true
}

const handleStopCase = async (row) => {
  const executionId = activeExecutionMap[row.id]
  if (!executionId) return

  stoppingCaseId.value = row.id
  try {
    await stopAITask(executionId)
    ElMessage.warning(t('uiAutomation.ai.messages.stopping'))
  } catch (error) {
    console.error('停止失败:', error)
    ElMessage.error(t('uiAutomation.ai.messages.stopFailed'))
  } finally {
    stoppingCaseId.value = null
  }
}

const clearCaseExecution = (caseId) => {
  if (caseId && activeExecutionMap[caseId]) {
    delete activeExecutionMap[caseId]
  }
}

const pollActiveExecutions = async () => {
  const entries = Object.entries(activeExecutionMap)
  if (!entries.length) return

  for (const [caseId, executionId] of entries) {
    try {
      const response = await getAIExecutionRecordDetail(executionId)
      const status = response.data?.status
      if (['passed', 'failed', 'stopped'].includes(status)) {
        clearCaseExecution(Number(caseId))
      }
    } catch (error) {
      console.error('轮询 AI 用例执行状态失败:', error)
    }
  }
}

const handleMonitorFinished = (payload = {}) => {
  if (payload.executionId) {
    const caseId = Object.keys(activeExecutionMap).find(
      (id) => activeExecutionMap[id] === payload.executionId
    )
    if (caseId) {
      clearCaseExecution(Number(caseId))
    }
  }
  loadCases()
}

const formatDate = (row, column, cellValue) => {
  if (!cellValue) return ''
  return new Date(cellValue).toLocaleString()
}

onMounted(() => {
  loadCases()
  pollTimer = setInterval(pollActiveExecutions, 3000)
})

onUnmounted(() => {
  if (pollTimer) {
    clearInterval(pollTimer)
    pollTimer = null
  }
})
</script>

<style lang="scss" scoped>
.page-container {
  padding: 20px;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;

  .page-title {
    font-size: 20px;
    font-weight: 600;
    margin: 0;
  }
}

.card-container {
  background-color: #fff;
  border-radius: 4px;
  padding: 20px;
  box-shadow: 0 2px 12px 0 rgba(0, 0, 0, 0.1);
}

.tab-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.pagination-container {
  margin-top: 20px;
  display: flex;
  justify-content: flex-end;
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
</style>
