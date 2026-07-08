<template>
  <div class="page-container recording-assistant">
    <div class="page-header">
      <h1 class="page-title">{{ $t('uiAutomation.recording.title') }}</h1>
      <p class="page-desc">{{ $t('uiAutomation.recording.subtitle') }}</p>
    </div>

    <div class="card-container">
      <el-steps :active="currentStep" finish-status="success" align-center class="wizard-steps">
        <el-step :title="$t('uiAutomation.recording.stepConfig')" />
        <el-step :title="$t('uiAutomation.recording.stepRecord')" />
        <el-step :title="$t('uiAutomation.recording.stepPreview')" />
      </el-steps>

      <!-- Step 1: 配置 -->
      <div v-show="currentStep === 0" class="step-panel">
        <el-form :model="configForm" :rules="configRules" ref="configFormRef" label-width="120px" class="config-form">
          <el-form-item :label="$t('uiAutomation.recording.project')" prop="project_id">
            <el-select
              v-model="configForm.project_id"
              :placeholder="$t('uiAutomation.recording.selectProject')"
              filterable
              style="width: 100%"
              @change="onProjectChange"
            >
              <el-option
                v-for="p in projects"
                :key="p.id"
                :label="p.name"
                :value="p.id"
              />
            </el-select>
          </el-form-item>
          <el-form-item :label="$t('uiAutomation.recording.sessionName')" prop="name">
            <el-input v-model="configForm.name" :placeholder="$t('uiAutomation.recording.sessionNamePlaceholder')" />
          </el-form-item>
          <el-form-item :label="$t('uiAutomation.recording.startUrl')" prop="start_url">
            <el-input v-model="configForm.start_url" :placeholder="$t('uiAutomation.recording.startUrlPlaceholder')" />
          </el-form-item>
          <el-form-item :label="$t('uiAutomation.recording.pageName')" prop="page_name">
            <el-input v-model="configForm.page_name" :placeholder="$t('uiAutomation.recording.pageNamePlaceholder')" />
          </el-form-item>
          <el-form-item :label="$t('uiAutomation.recording.headless')">
            <el-switch v-model="configForm.headless" />
            <span class="form-tip">{{ $t('uiAutomation.recording.headlessTip') }}</span>
          </el-form-item>
          <el-form-item :label="$t('uiAutomation.recording.pageZoom')">
            <div class="zoom-control">
              <el-slider
                v-model="configForm.page_zoom"
                :min="50"
                :max="100"
                :step="5"
                show-stops
                style="width: 280px"
              />
              <span class="zoom-value">{{ configForm.page_zoom }}%</span>
            </div>
            <div class="form-tip block-tip">{{ $t('uiAutomation.recording.pageZoomTip') }}</div>
          </el-form-item>
        </el-form>

        <el-alert type="info" :closable="false" show-icon>
          <template #title>{{ $t('uiAutomation.recording.browserTipTitle') }}</template>
          <template #default>{{ $t('uiAutomation.recording.browserTip') }}</template>
        </el-alert>

        <div class="step-actions">
          <el-button type="primary" :loading="creating" @click="handleCreateAndNext">
            {{ $t('uiAutomation.recording.nextRecord') }}
          </el-button>
        </div>
      </div>

      <!-- Step 2: 录制 -->
      <div v-show="currentStep === 1" class="step-panel">
        <div class="record-status">
          <el-tag :type="statusTagType" size="large">{{ statusText }}</el-tag>
          <span class="event-count">{{ $t('uiAutomation.recording.eventCount', { n: session?.event_count || 0 }) }}</span>
        </div>

        <el-alert type="warning" :closable="false" show-icon class="mt-16">
          <template #title>{{ $t('uiAutomation.recording.operateInPopup') }}</template>
        </el-alert>

        <el-alert v-if="session?.error_message" type="error" :title="session.error_message" show-icon class="mt-16" />

        <div class="record-actions mt-16">
          <el-button
            type="primary"
            :loading="starting"
            :disabled="!canStart"
            @click="handleStart"
          >
            <el-icon><VideoPlay /></el-icon>
            {{ $t('uiAutomation.recording.startRecord') }}
          </el-button>
          <el-button
            type="warning"
            :loading="stopping"
            :disabled="!canStop"
            @click="handleStop"
          >
            <el-icon><VideoPause /></el-icon>
            {{ $t('uiAutomation.recording.stopRecord') }}
          </el-button>
          <el-button :disabled="!canPreview" @click="goToPreview">
            {{ $t('uiAutomation.recording.previewImport') }}
          </el-button>
        </div>

        <div class="step-actions">
          <el-button @click="currentStep = 0">{{ $t('uiAutomation.recording.prev') }}</el-button>
        </div>
      </div>

      <!-- Step 3: 预览与导入 -->
      <div v-show="currentStep === 2" class="step-panel">
        <el-form :model="importForm" label-width="100px" class="import-form">
          <el-row :gutter="16">
            <el-col :span="12">
              <el-form-item :label="$t('uiAutomation.recording.testCaseName')" required>
                <el-input v-model="importForm.test_case_name" :placeholder="$t('uiAutomation.recording.testCaseNamePlaceholder')" />
              </el-form-item>
            </el-col>
            <el-col :span="12">
              <el-form-item :label="$t('uiAutomation.recording.pageName')">
                <el-input v-model="importForm.page_name" @change="refreshPreview" />
              </el-form-item>
            </el-col>
          </el-row>
          <el-form-item :label="$t('uiAutomation.recording.testCaseDesc')">
            <el-input v-model="importForm.test_case_description" type="textarea" :rows="2" />
          </el-form-item>
        </el-form>

        <div class="preview-section">
          <div class="section-title">{{ $t('uiAutomation.recording.elementsPreview') }}</div>
          <el-table :data="previewElements" border size="small" class="preview-table">
            <el-table-column width="50" align="center">
              <template #default="{ row }">
                <el-checkbox
                  v-model="row.selected"
                  @change="(val) => onElementSelectionChange(row, val)"
                />
              </template>
            </el-table-column>
            <el-table-column :label="$t('uiAutomation.recording.elementName')" min-width="120">
              <template #default="{ row }">
                <el-input v-model="row.name" size="small" />
              </template>
            </el-table-column>
            <el-table-column :label="$t('uiAutomation.recording.locatorStrategy')" width="110">
              <template #default="{ row }">
                <el-tag size="small">{{ row.locator_strategy }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column :label="$t('uiAutomation.recording.locatorValue')" min-width="200" show-overflow-tooltip>
              <template #default="{ row }">
                <el-input v-model="row.locator_value" size="small" />
              </template>
            </el-table-column>
            <el-table-column :label="$t('uiAutomation.recording.page')" width="120">
              <template #default="{ row }">
                <el-input v-model="row.page" size="small" />
              </template>
            </el-table-column>
          </el-table>
        </div>

        <div class="preview-section">
          <div class="section-title">{{ $t('uiAutomation.recording.stepsPreview') }}</div>
          <el-table
            :data="previewSteps"
            border
            size="small"
            class="preview-table"
            :row-class-name="stepRowClassName"
          >
            <el-table-column width="50" align="center">
              <template #default="{ row }">
                <el-checkbox
                  v-model="row.selected"
                  :disabled="!isStepElementEnabled(row)"
                />
              </template>
            </el-table-column>
            <el-table-column :label="$t('uiAutomation.recording.stepNo')" width="60" type="index" />
            <el-table-column :label="$t('uiAutomation.recording.action')" width="100">
              <template #default="{ row }">
                <el-tag size="small">{{ row.action_type }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column :label="$t('uiAutomation.recording.element')" min-width="120">
              <template #default="{ row }">
                {{ elementNameMap[row.element_temp_id] || row.element_temp_id }}
              </template>
            </el-table-column>
            <el-table-column :label="$t('uiAutomation.recording.inputValue')" min-width="140">
              <template #default="{ row }">
                <el-input v-if="row.action_type === 'fill'" v-model="row.input_value" size="small" />
                <span v-else class="text-muted">-</span>
              </template>
            </el-table-column>
            <el-table-column :label="$t('uiAutomation.recording.description')" min-width="160">
              <template #default="{ row }">
                <el-input v-model="row.description" size="small" />
              </template>
            </el-table-column>
          </el-table>
        </div>

        <div class="step-actions">
          <el-button @click="currentStep = 1">{{ $t('uiAutomation.recording.prev') }}</el-button>
          <el-button type="primary" :loading="importing" @click="handleConfirm">
            {{ $t('uiAutomation.recording.confirmImport') }}
          </el-button>
          <el-button
            v-if="importResult"
            type="success"
            @click="goToTestCase"
          >
            {{ $t('uiAutomation.recording.viewTestCase') }}
          </el-button>
        </div>

        <el-result
          v-if="importResult"
          icon="success"
          :title="$t('uiAutomation.recording.importSuccess')"
          class="import-result"
        >
          <template #sub-title>
            {{ $t('uiAutomation.recording.importSummary', {
              elements: importResult.created_element_count,
              case: importResult.test_case_name
            }) }}
          </template>
        </el-result>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import { VideoPlay, VideoPause } from '@element-plus/icons-vue'
import {
  getUiProjects,
  createRecordingSession,
  getRecordingSession,
  startRecordingSession,
  stopRecordingSession,
  buildRecordingPreview,
  confirmRecordingImport
} from '@/api/ui_automation'
import api from '@/utils/api'
import {
  getEnvironmentVariableValue,
  resolveDefaultActiveEnvironmentId,
} from '@/utils/apiEnvironment'

const { t } = useI18n()
const router = useRouter()

const currentStep = ref(0)
const projects = ref([])
const session = ref(null)
const creating = ref(false)
const starting = ref(false)
const stopping = ref(false)
const importing = ref(false)
const importResult = ref(null)
let pollTimer = null

const configFormRef = ref(null)
const configForm = reactive({
  project_id: null,
  name: '',
  start_url: '',
  page_name: '录制页面',
  headless: false,
  page_zoom: 85
})

const configRules = {
  project_id: [{ required: true, message: () => t('uiAutomation.recording.selectProject'), trigger: 'change' }],
  start_url: [{ required: true, message: () => t('uiAutomation.recording.startUrlRequired'), trigger: 'blur' }]
}

const importForm = reactive({
  test_case_name: '',
  test_case_description: '',
  page_name: '录制页面'
})

const previewData = ref({ elements: [], steps: [] })

const previewElements = computed(() => previewData.value.elements || [])
const previewSteps = computed(() => previewData.value.steps || [])

function formatApiError(err) {
  const data = err?.response?.data
  if (!data) return ''
  if (typeof data === 'string') return data
  if (data.error) return data.error
  if (data.detail) return data.detail
  const parts = []
  for (const [key, val] of Object.entries(data)) {
    const msg = Array.isArray(val) ? val.join('；') : String(val)
    parts.push(`${key}: ${msg}`)
  }
  return parts.join(' | ')
}

const elementNameMap = computed(() => {
  const map = {}
  for (const el of previewElements.value) {
    map[el.temp_id] = el.name
  }
  return map
})

function isStepElementEnabled(step) {
  const el = previewElements.value.find(e => e.temp_id === step.element_temp_id)
  return !!el?.selected
}

function onElementSelectionChange(element, selected) {
  if (selected) return
  for (const step of previewSteps.value) {
    if (step.element_temp_id === element.temp_id) {
      step.selected = false
    }
  }
}

function stepRowClassName({ row }) {
  return isStepElementEnabled(row) ? '' : 'step-row-disabled'
}

const statusText = computed(() => {
  const s = session.value?.status
  if (!s) return t('uiAutomation.recording.statusDraft')
  const key = `uiAutomation.recording.status_${s}`
  return t(key)
})

const statusTagType = computed(() => {
  const map = {
    recording: 'success',
    stopped: 'info',
    failed: 'danger',
    imported: 'success',
    starting: 'warning',
    stopping: 'warning'
  }
  return map[session.value?.status] || ''
})

const canStart = computed(() => {
  const s = session.value?.status
  return s && ['draft', 'failed', 'stopped'].includes(s) && !starting.value
})

const canStop = computed(() => session.value?.status === 'recording' && !stopping.value)

const canPreview = computed(() => {
  const s = session.value?.status
  return ['stopped', 'imported'].includes(s) && (session.value?.event_count || 0) > 0
})

async function loadProjects() {
  const res = await getUiProjects({ page_size: 200 })
  projects.value = res.data?.results || res.data || []
}

async function loadActiveEnvironmentStartUrl(projectId) {
  if (!projectId) return ''
  try {
    const response = await api.get('/api-testing/environments/', {
      params: { module: 'UI', page_size: 200 },
    })
    const allEnvironments = response.data.results || response.data || []
    const projectEnvironments = allEnvironments.filter((env) =>
      env.scope === 'GLOBAL' ||
      (env.scope === 'LOCAL' && Number(env.ui_project) === Number(projectId))
    )
    const activeEnvId = resolveDefaultActiveEnvironmentId(projectEnvironments, projectId)
    const activeEnv = projectEnvironments.find((env) => env.id === activeEnvId)
    return getEnvironmentVariableValue(activeEnv?.variables, 'base_url')
  } catch (error) {
    console.error('加载 UI 环境失败:', error)
    return ''
  }
}

function onProjectChange(projectId) {
  const project = projects.value.find(p => p.id === projectId)
  if (project && !configForm.name) {
    configForm.name = `${project.name}-录制`
  }
  if (project && !importForm.test_case_name) {
    importForm.test_case_name = `${project.name}-录制用例`
  }
  loadActiveEnvironmentStartUrl(projectId).then((startUrl) => {
    if (startUrl && !configForm.start_url) {
      configForm.start_url = startUrl
    }
  })
}

async function handleCreateAndNext() {
  const valid = await configFormRef.value?.validate().catch(() => false)
  if (!valid) return

  creating.value = true
  try {
    const res = await createRecordingSession({
      project_id: configForm.project_id,
      name: configForm.name,
      start_url: configForm.start_url,
      page_name: configForm.page_name,
      headless: configForm.headless,
      page_zoom: configForm.page_zoom
    })
    session.value = res.data
    importForm.page_name = configForm.page_name
    importForm.test_case_name = importForm.test_case_name || `${configForm.name}-用例`
    currentStep.value = 1
  } catch (err) {
    ElMessage.error(formatApiError(err) || t('uiAutomation.recording.createFailed'))
  } finally {
    creating.value = false
  }
}

async function handleStart() {
  if (!session.value?.id) return
  starting.value = true
  try {
    const res = await startRecordingSession(session.value.id)
    session.value = res.data
    startPolling()
    ElMessage.success(t('uiAutomation.recording.startedTip'))
  } catch (err) {
    ElMessage.error(err.response?.data?.error || t('uiAutomation.recording.startFailed'))
  } finally {
    starting.value = false
  }
}

async function handleStop() {
  if (!session.value?.id) return
  stopping.value = true
  try {
    const res = await stopRecordingSession(session.value.id)
    session.value = res.data
    stopPolling()
    if (session.value.preview_data?.elements?.length) {
      previewData.value = session.value.preview_data
    }
    ElMessage.success(t('uiAutomation.recording.stoppedTip'))
  } catch (err) {
    ElMessage.error(err.response?.data?.error || t('uiAutomation.recording.stopFailed'))
  } finally {
    stopping.value = false
  }
}

function startPolling() {
  stopPolling()
  pollTimer = setInterval(async () => {
    if (!session.value?.id) return
    try {
      const res = await getRecordingSession(session.value.id)
      const data = res.data
      session.value = data
      if (data.status === 'failed') {
        stopPolling()
        ElMessage.error(data.error_message || t('uiAutomation.recording.startFailed'))
      } else if (['stopped', 'imported'].includes(data.status)) {
        stopPolling()
        if (data.preview_data?.elements?.length) {
          previewData.value = data.preview_data
        }
      }
    } catch {
      /* ignore poll errors */
    }
  }, 2000)
}

function stopPolling() {
  if (pollTimer) {
    clearInterval(pollTimer)
    pollTimer = null
  }
}

async function goToPreview() {
  if (!session.value?.id) return
  try {
    const res = await buildRecordingPreview(session.value.id, { page_name: importForm.page_name })
    const body = res.data
    previewData.value = body.preview_data || body
    session.value = body.session || session.value
    currentStep.value = 2
  } catch (err) {
    ElMessage.error(err.response?.data?.error || t('uiAutomation.recording.previewFailed'))
  }
}

async function refreshPreview() {
  if (!session.value?.id) return
  const res = await buildRecordingPreview(session.value.id, { page_name: importForm.page_name })
  previewData.value = res.data?.preview_data || res.data
}

async function handleConfirm() {
  if (!importForm.test_case_name?.trim()) {
    ElMessage.warning(t('uiAutomation.recording.testCaseNameRequired'))
    return
  }
  const selectedSteps = previewSteps.value.filter(s => s.selected)
  if (!selectedSteps.length) {
    ElMessage.warning(t('uiAutomation.recording.noSteps'))
    return
  }

  importing.value = true
  try {
    const res = await confirmRecordingImport(session.value.id, {
      test_case_name: importForm.test_case_name,
      test_case_description: importForm.test_case_description,
      preview_data: previewData.value
    })
    importResult.value = res.data
    session.value = res.data?.session || session.value
    ElMessage.success(t('uiAutomation.recording.importSuccess'))
  } catch (err) {
    ElMessage.error(err.response?.data?.error || t('uiAutomation.recording.importFailed'))
  } finally {
    importing.value = false
  }
}

function goToTestCase() {
  router.push('/ui-automation/test-cases')
}

onMounted(() => {
  loadProjects()
})

onBeforeUnmount(() => {
  stopPolling()
})
</script>

<style scoped>
.recording-assistant {
  height: 100%;
  display: flex;
  flex-direction: column;
  min-height: 0;
  overflow: hidden;
}

.recording-assistant .card-container {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
}

.recording-assistant .page-desc {
  color: #909399;
  margin-top: 4px;
  font-size: 14px;
}

.wizard-steps {
  margin-bottom: 32px;
}

.step-panel {
  width: 100%;
  max-width: none;
}

.config-form,
.import-form {
  margin-bottom: 20px;
}

.form-tip {
  margin-left: 12px;
  color: #909399;
  font-size: 12px;
}

.block-tip {
  margin-left: 0;
  margin-top: 8px;
}

.zoom-control {
  display: flex;
  align-items: center;
  gap: 16px;
}

.zoom-value {
  min-width: 48px;
  color: #606266;
  font-size: 14px;
}

.record-status {
  display: flex;
  align-items: center;
  gap: 16px;
}

.event-count {
  color: #606266;
  font-size: 14px;
}

.record-actions {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}

.step-actions {
  margin-top: 24px;
  display: flex;
  gap: 12px;
}

.preview-section {
  margin-top: 20px;
}

.preview-table {
  width: 100%;
}

.preview-section :deep(.preview-table) {
  max-height: min(420px, calc(100vh - 380px));
}

.section-title {
  font-weight: 600;
  margin-bottom: 10px;
  color: #303133;
}

.mt-16 {
  margin-top: 16px;
}

.text-muted {
  color: #c0c4cc;
}

.import-result {
  margin-top: 24px;
}

:deep(.step-row-disabled) {
  opacity: 0.55;
  background-color: #fafafa;
}
</style>
