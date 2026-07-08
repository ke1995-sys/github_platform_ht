<template>
  <el-dialog
    v-model="visible"
    :title="dialogTitle"
    width="960px"
    top="5vh"
    :close-on-click-modal="false"
    destroy-on-close
    @closed="handleClosed"
  >
    <div v-if="suiteProgress" class="suite-progress">
      <el-tag type="info">{{ suiteProgress.suiteName }}</el-tag>
      <span>{{ suiteProgress.text }}</span>
    </div>

    <div class="section-title">{{ t('uiAutomation.ai.executionLogs') }}</div>
    <div class="log-container" ref="logContainerRef">
      <div v-if="!logs && running" class="empty-block">{{ t('uiAutomation.ai.messages.initAgent') }}</div>
      <pre v-else class="log-content">{{ logs || t('uiAutomation.ai.noLogs') }}</pre>
    </div>

    <template #footer>
      <el-button
        v-if="running"
        type="danger"
        @click="handleStop"
        :loading="stopping"
      >
        <el-icon><SwitchButton /></el-icon>
        {{ t('uiAutomation.ai.stopExecution') }}
      </el-button>
      <el-button @click="visible = false">{{ t('uiAutomation.common.close') }}</el-button>
    </template>
  </el-dialog>
</template>

<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import { SwitchButton } from '@element-plus/icons-vue'
import {
  getAIExecutionRecordDetail,
  getAIExecutionRecords,
  getAISuite,
  stopAITask,
  stopAISuite
} from '@/api/ui_automation'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  mode: { type: String, default: 'single' }, // single | suite
  executionId: { type: [Number, String], default: null },
  suiteId: { type: [Number, String], default: null },
  batchId: { type: String, default: '' },
  title: { type: String, default: '' }
})

const emit = defineEmits(['update:modelValue', 'finished'])

const { t } = useI18n()

const visible = ref(false)
const running = ref(false)
const stopping = ref(false)
const logs = ref('')
const currentExecutionId = ref(null)
const suiteProgress = ref(null)
const logContainerRef = ref(null)
let pollTimer = null

const dialogTitle = computed(() => props.title || t('uiAutomation.ai.executionMonitor.title'))

const scrollLogs = () => {
  nextTick(() => {
    if (logContainerRef.value) {
      logContainerRef.value.scrollTop = logContainerRef.value.scrollHeight
    }
  })
}

const isTerminalStatus = (status) => ['passed', 'failed', 'stopped'].includes(status)

const applyRecord = (record) => {
  if (!record) return
  logs.value = record.logs || ''
  scrollLogs()
}

const pollSingle = async () => {
  if (!currentExecutionId.value) return false
  const response = await getAIExecutionRecordDetail(currentExecutionId.value)
  const record = response.data
  applyRecord(record)
  if (isTerminalStatus(record.status)) {
    running.value = false
    emit('finished', { status: record.status, executionId: record.id })
    return true
  }
  return false
}

const pollSuite = async () => {
  if (!props.suiteId) return false

  const suiteRes = await getAISuite(props.suiteId)
  const suite = suiteRes.data
  const totalCases = suite.case_count || 0
  const doneCount = (suite.passed_count || 0) + (suite.failed_count || 0)

  let records = []
  if (props.batchId) {
    const recordsRes = await getAIExecutionRecords({
      suite_execution_batch: props.batchId,
      page_size: 100,
      ordering: 'start_time'
    })
    records = recordsRes.data.results || []
  }

  const runningRecord = [...records].reverse().find(item => item.status === 'running')
    || records[records.length - 1]

  if (runningRecord) {
    currentExecutionId.value = runningRecord.id
    applyRecord(runningRecord)
  }

  suiteProgress.value = {
    suiteName: suite.name,
    text: t('uiAutomation.ai.executionMonitor.suiteProgress', {
      current: Math.min(doneCount + (runningRecord?.status === 'running' ? 1 : 0), totalCases),
      total: totalCases,
      passed: suite.passed_count || 0,
      failed: suite.failed_count || 0
    })
  }

  if (suite.execution_status !== 'running') {
    running.value = false
    emit('finished', { status: suite.execution_status, suiteId: props.suiteId, batchId: props.batchId })
    return true
  }
  return false
}

const poll = async () => {
  try {
    const done = props.mode === 'suite' ? await pollSuite() : await pollSingle()
    if (done) {
      clearInterval(pollTimer)
      pollTimer = null
    }
  } catch (error) {
    console.error('轮询执行状态失败:', error)
  }
}

const startPolling = () => {
  stopPolling()
  running.value = true
  logs.value = ''
  currentExecutionId.value = props.executionId
  suiteProgress.value = props.mode === 'suite' ? { suiteName: '', text: '' } : null
  poll()
  pollTimer = setInterval(poll, 2000)
}

const stopPolling = () => {
  if (pollTimer) {
    clearInterval(pollTimer)
    pollTimer = null
  }
}

const handleStop = async () => {
  stopping.value = true
  try {
    if (props.mode === 'suite' && props.suiteId) {
      await stopAISuite(props.suiteId)
    } else if (currentExecutionId.value) {
      await stopAITask(currentExecutionId.value)
    }
    ElMessage.warning(t('uiAutomation.ai.messages.stopping'))
  } catch (error) {
    console.error('停止失败:', error)
    ElMessage.error(t('uiAutomation.ai.messages.stopFailed'))
  } finally {
    stopping.value = false
  }
}

const handleClosed = () => {
  stopPolling()
  running.value = false
  emit('update:modelValue', false)
}

watch(() => props.modelValue, (val) => {
  visible.value = val
  if (val) {
    startPolling()
  }
})

watch(visible, (val) => {
  if (val !== props.modelValue) {
    emit('update:modelValue', val)
  }
})
</script>

<style scoped lang="scss">
.section-title {
  font-size: 14px;
  font-weight: 600;
  margin-bottom: 10px;
  padding-left: 8px;
  border-left: 3px solid #409eff;
}

.suite-progress {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
  font-size: 13px;
  color: #606266;
}

.log-container {
  background-color: #1e1e1e;
  border-radius: 4px;
  height: 480px;
  overflow-y: auto;
  padding: 12px;
  color: #fff;
  font-family: Consolas, Monaco, monospace;

  .log-content {
    margin: 0;
    white-space: pre-wrap;
    word-break: break-word;
    font-size: 13px;
    line-height: 1.5;
  }
}

.empty-block {
  color: #909399;
  text-align: center;
  padding: 40px 16px;
}
</style>
