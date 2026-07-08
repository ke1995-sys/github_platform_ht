<template>
  <div class="page-container">
    <div class="page-header">
      <h1 class="page-title">{{ $t('uiAutomation.ai.title') }}</h1>
    </div>

    <div class="card-container">
      <el-row :gutter="20">
        <el-col :span="24">
          <div class="section-title">{{ $t('uiAutomation.ai.taskInput') }}</div>
          <el-form :model="taskForm" label-position="top">
            <el-form-item :label="$t('uiAutomation.ai.taskDescription')" required>
              <div class="task-editor">
                <el-input
                  v-model="taskForm.description"
                  type="textarea"
                  :rows="10"
                  :placeholder="$t('uiAutomation.ai.caseList.taskDescriptionHint')"
                  maxlength="2000"
                  show-word-limit
                />
                <div class="editor-actions">
                  <el-button size="small" @click="showDataFactorySelector = true">
                    {{ $t('uiAutomation.ai.caseList.dataFactory') }}
                  </el-button>
                  <el-button size="small" @click="showVariableHelper = true">
                    {{ $t('uiAutomation.testCase.variableHelper') }}
                  </el-button>
                </div>
              </div>
            </el-form-item>

            <el-form-item :label="$t('uiAutomation.ai.gifRecording')">
              <el-switch
                v-model="taskForm.enableGif"
                :active-text="$t('uiAutomation.ai.on')"
                :inactive-text="$t('uiAutomation.ai.off')"
              />
              <span style="margin-left: 10px; color: #909399; font-size: 12px;">
                {{ $t('uiAutomation.ai.gifTip') }}
              </span>
            </el-form-item>

            <el-form-item>
              <el-button
                :type="running ? 'danger' : 'primary'"
                @click="toggleRunOrStop"
                :loading="starting || stopping"
                :disabled="!running && !taskForm.description"
              >
                <el-icon v-if="!running"><VideoPlay /></el-icon>
                <el-icon v-else><SwitchButton /></el-icon>
                {{ running ? $t('uiAutomation.ai.stopExecution') : $t('uiAutomation.ai.startExecution') }}
              </el-button>
              <el-button
                type="success"
                @click="handleSaveAsCase"
                :disabled="running || !taskForm.description"
              >
                <el-icon><DocumentAdd /></el-icon>
                {{ $t('uiAutomation.ai.saveAsCase') }}
              </el-button>
            </el-form-item>
          </el-form>

          <el-alert
            :title="$t('uiAutomation.ai.tip')"
            type="info"
            :closable="false"
            style="margin-top: 20px;"
          >
            <template #default>
              <div>{{ $t('uiAutomation.ai.tipContent1') }}</div>
              <div>{{ $t('uiAutomation.ai.tipContent2') }}</div>
            </template>
          </el-alert>
        </el-col>
      </el-row>

      <div class="section-title logs-section-title">{{ $t('uiAutomation.ai.executionLogs') }}</div>
      <div class="log-container" ref="logContainer">
        <div v-if="!logs && !running" class="empty-logs">
          {{ $t('uiAutomation.ai.noLogs') }}
        </div>
        <pre v-else class="log-content">{{ logs }}</pre>
      </div>
    </div>

    <!-- 保存为用例对话框 -->
    <el-dialog v-model="showSaveDialog" :title="$t('uiAutomation.ai.saveAsCaseTitle')" width="500px" :close-on-click-modal="false">
      <el-form :model="saveForm" :rules="saveRules" ref="saveFormRef" label-width="80px">
        <el-form-item :label="$t('uiAutomation.ai.caseName')" prop="name">
          <el-input v-model="saveForm.name" :placeholder="$t('uiAutomation.ai.caseNamePlaceholder')" />
        </el-form-item>
        <el-form-item :label="$t('uiAutomation.common.description')" prop="description">
          <el-input v-model="saveForm.description" type="textarea" :placeholder="$t('uiAutomation.ai.caseDescPlaceholder')" />
        </el-form-item>
      </el-form>
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="showSaveDialog = false">{{ $t('uiAutomation.common.cancel') }}</el-button>
          <el-button type="primary" @click="confirmSaveCase" :loading="saving">{{ $t('uiAutomation.common.save') }}</el-button>
        </span>
      </template>
    </el-dialog>

    <el-dialog
      v-model="showVariableHelper"
      :title="$t('uiAutomation.testCase.variableHelper')"
      width="920px"
      top="8vh"
      append-to-body
      destroy-on-close
      class="ai-variable-helper-dialog"
      :close-on-click-modal="false"
    >
      <el-tabs tab-position="left" class="variable-helper-tabs">
        <el-tab-pane v-for="(category, index) in variableCategories" :key="index" :label="category.label">
          <div class="variable-helper-scroll">
            <el-table
              :data="category.variables"
              style="width: 100%"
              @row-click="insertDynamicVariable"
              highlight-current-row
            >
              <el-table-column prop="name" :label="$t('uiAutomation.testCase.functionName')" width="140" show-overflow-tooltip>
                <template #default="{ row }">
                  <el-tag size="small">{{ row.name }}</el-tag>
                </template>
              </el-table-column>
              <el-table-column prop="desc" :label="$t('uiAutomation.testCase.description')" min-width="160" show-overflow-tooltip />
              <el-table-column prop="example" :label="$t('uiAutomation.testCase.example')" min-width="200" show-overflow-tooltip />
              <el-table-column :label="$t('uiAutomation.testCase.operation')" width="72" fixed="right">
                <template #default>
                  <el-button link type="primary" size="small">{{ $t('uiAutomation.testCase.insert') }}</el-button>
                </template>
              </el-table-column>
            </el-table>
          </div>
        </el-tab-pane>
      </el-tabs>
    </el-dialog>

    <DataFactorySelector v-model="showDataFactorySelector" @select="handleDataFactorySelect" />
  </div>
</template>

<script setup>
import { ref, reactive, nextTick, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { VideoPlay, DocumentAdd, SwitchButton } from '@element-plus/icons-vue'
import { useI18n } from 'vue-i18n'
import DataFactorySelector from '@/components/DataFactorySelector.vue'
import { getVariableFunctions } from '@/api/data-factory'
import { buildVariableCategories } from '@/utils/variableFunctions'
import {
  runAdhocAITask,
  createAICase,
  getAIExecutionRecordDetail,
  stopAITask
} from '@/api/ui_automation'

const { t } = useI18n()

const running = ref(false)
const starting = ref(false)
const stopping = ref(false)
const saving = ref(false)
const logs = ref('')
const currentExecutionId = ref(null)
const logContainer = ref(null)

const taskForm = reactive({
  description: '',
  enableGif: true  // GIF录制开关，默认开启
})

const showSaveDialog = ref(false)
const saveForm = reactive({
  name: '',
  description: ''
})
const saveFormRef = ref(null)
const showDataFactorySelector = ref(false)
const showVariableHelper = ref(false)
const variableCategories = ref([])

const appendToDescription = (text) => {
  taskForm.description = (taskForm.description || '') + text
}

const handleDataFactorySelect = (record) => {
  if (!record?.output_data) return
  let value = typeof record.output_data === 'string'
    ? record.output_data
    : (record.output_data.result || JSON.stringify(record.output_data))
  appendToDescription(value)
  showDataFactorySelector.value = false
  ElMessage.success(t('uiAutomation.testCase.messages.dataFactorySelected', { toolName: record.tool_name }))
}

const insertDynamicVariable = (variable) => {
  appendToDescription(variable.example || variable.syntax || '')
  showVariableHelper.value = false
}

const loadVariableFunctions = async () => {
  try {
    const res = await getVariableFunctions()
    variableCategories.value = buildVariableCategories(res.data)
  } catch {
    variableCategories.value = []
  }
}

onMounted(loadVariableFunctions)

const saveRules = computed(() => ({
  name: [{ required: true, message: t('uiAutomation.ai.rules.nameRequired'), trigger: 'blur' }]
}))

// 执行任务
const toggleRunOrStop = () => {
  if (running.value) {
    handleStop()
  } else {
    handleRun()
  }
}

const handleRun = async () => {
  starting.value = true
  running.value = true
  logs.value = t('uiAutomation.ai.messages.initAgent')

  try {
    const response = await runAdhocAITask({
      task_description: taskForm.description,
      execution_mode: 'text',
      enable_gif: taskForm.enableGif
    })

    currentExecutionId.value = response.data.execution_id
    ElMessage.success(t('uiAutomation.ai.messages.startSuccess'))
    pollLogs()
  } catch (error) {
    console.error('执行失败:', error)
    ElMessage.error(t('uiAutomation.ai.messages.startFailed') + ': ' + (error.response?.data?.error || error.message))
    running.value = false
  } finally {
    starting.value = false
  }
}

// 停止任务
const handleStop = async () => {
  if (!currentExecutionId.value) return

  stopping.value = true
  try {
    await stopAITask(currentExecutionId.value)
    ElMessage.warning(t('uiAutomation.ai.messages.stopping'))
  } catch (error) {
    console.error('停止失败:', error)
    ElMessage.error(t('uiAutomation.ai.messages.stopFailed'))
  } finally {
    stopping.value = false
  }
}

// 轮询日志
const pollLogs = () => {
  const pollInterval = setInterval(async () => {
    if (!currentExecutionId.value) {
      clearInterval(pollInterval)
      return
    }
    
    try {
      const response = await getAIExecutionRecordDetail(currentExecutionId.value)
      const record = response.data
      
      logs.value = record.logs || ''
      
      // 滚动到底部
      nextTick(() => {
        if (logContainer.value) {
          logContainer.value.scrollTop = logContainer.value.scrollHeight
        }
      })
      
      if (record.status === 'passed' || record.status === 'failed' || record.status === 'stopped') {
        clearInterval(pollInterval)
        running.value = false
        if (record.status === 'passed') {
          ElMessage.success(t('uiAutomation.ai.messages.executionSuccess'))
        } else if (record.status === 'stopped') {
          ElMessage.warning(t('uiAutomation.ai.messages.taskStopped'))
        } else {
          ElMessage.error(t('uiAutomation.ai.messages.executionFailed'))
        }
      }
    } catch (error) {
      console.error('获取日志失败:', error)
      // 不停止轮询，可能是临时网络问题
    }
  }, 2000) // 每2秒轮询一次
}

// 保存为用例
const handleSaveAsCase = () => {
  showSaveDialog.value = true
  saveForm.name = ''
  saveForm.description = ''
}

const confirmSaveCase = async () => {
  if (!saveFormRef.value) return

  await saveFormRef.value.validate(async (valid) => {
    if (valid) {
      saving.value = true
      try {
        await createAICase({
          name: saveForm.name,
          description: saveForm.description,
          task_description: taskForm.description,
          output_variables: []
        })

        ElMessage.success(t('uiAutomation.ai.messages.saveSuccess'))
        showSaveDialog.value = false
      } catch (error) {
        console.error('保存失败:', error)
        ElMessage.error(t('uiAutomation.ai.messages.saveFailed'))
      } finally {
        saving.value = false
      }
    }
  })
}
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
  min-height: calc(100vh - 140px);
}

.section-title {
  font-size: 16px;
  font-weight: 600;
  margin-bottom: 15px;
  padding-left: 10px;
  border-left: 4px solid #409eff;
}

.task-editor {
  width: 100%;
}

.editor-actions {
  margin-top: 8px;
  display: flex;
  gap: 8px;
}

:deep(.ai-variable-helper-dialog) {
  margin-bottom: 8vh;

  .el-dialog__body {
    padding: 10px 16px 16px;
    max-height: calc(84vh - 54px);
    overflow: hidden;
  }
}

.variable-helper-tabs {
  height: min(62vh, 520px);
}

.variable-helper-tabs :deep(.el-tabs__content) {
  height: calc(100% - 4px);
  overflow: hidden;
}

.variable-helper-tabs :deep(.el-tab-pane) {
  height: 100%;
}

.variable-helper-scroll {
  height: 100%;
  overflow-y: auto;
  padding: 4px 8px 8px 0;
}

.logs-section-title {
  margin-top: 24px;
}

.log-container {
  background-color: #1e1e1e;
  border-radius: 4px;
  height: calc(100vh - 520px);
  min-height: 320px;
  overflow-y: auto;
  padding: 15px;
  color: #fff;
  font-family: 'Consolas', 'Monaco', monospace;
  
  .empty-logs {
    color: #909399;
    text-align: center;
    margin-top: 100px;
  }
  
  .log-content {
    margin: 0;
    white-space: pre-wrap;
    word-wrap: break-word;
    font-size: 14px;
    line-height: 1.5;
  }
}
</style>
