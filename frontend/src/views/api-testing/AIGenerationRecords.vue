<template>
  <div class="ai-generation-records">
    <div class="page-header">
      <h2>{{ $t('apiTesting.aiGeneration.title') }}</h2>
      <el-button @click="loadRecords">
        <el-icon><Refresh /></el-icon>
        {{ $t('apiTesting.common.refresh') }}
      </el-button>
    </div>

    <div class="filter-bar">
      <el-select v-model="filters.status" :placeholder="$t('apiTesting.aiGeneration.statusFilter')" clearable style="width: 150px" @change="loadRecords">
        <el-option :label="$t('apiTesting.aiGeneration.statusPending')" value="pending" />
        <el-option :label="$t('apiTesting.aiGeneration.statusRunning')" value="running" />
        <el-option :label="$t('apiTesting.aiGeneration.statusSuccess')" value="success" />
        <el-option :label="$t('apiTesting.aiGeneration.statusFailed')" value="failed" />
        <el-option :label="$t('apiTesting.aiGeneration.statusPartial')" value="partial" />
      </el-select>
      <el-select v-model="filters.task_type" :placeholder="$t('apiTesting.aiGeneration.taskTypeFilter')" clearable style="width: 180px; margin-left: 10px" @change="loadRecords">
        <el-option :label="$t('apiTesting.aiGeneration.taskSwaggerImport')" value="swagger_import" />
        <el-option :label="$t('apiTesting.aiGeneration.taskSwaggerAi')" value="swagger_ai_generate" />
        <el-option :label="$t('apiTesting.aiGeneration.taskDocGenerate')" value="doc_generate" />
      </el-select>
      <el-input
        v-model="filters.search"
        :placeholder="$t('apiTesting.aiGeneration.searchPlaceholder')"
        clearable
        style="width: 240px; margin-left: 10px"
        @keyup.enter="loadRecords"
      >
        <template #append>
          <el-button @click="loadRecords">
            <el-icon><Search /></el-icon>
          </el-button>
        </template>
      </el-input>
    </div>

    <el-table :data="records" v-loading="loading" stripe>
      <el-table-column prop="name" :label="$t('apiTesting.aiGeneration.taskName')" min-width="200" show-overflow-tooltip />
      <el-table-column prop="task_type_display" :label="$t('apiTesting.aiGeneration.taskType')" width="150" />
      <el-table-column :label="$t('apiTesting.aiGeneration.status')" width="100">
        <template #default="{ row }">
          <el-tag :type="getStatusType(row.status)">{{ row.status_display }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="project_name" :label="$t('apiTesting.aiGeneration.project')" width="140" show-overflow-tooltip />
      <el-table-column :label="$t('apiTesting.aiGeneration.progress')" width="120">
        <template #default="{ row }">
          {{ row.success_count }}/{{ row.total_count }}
        </template>
      </el-table-column>
      <el-table-column prop="source_name" :label="$t('apiTesting.aiGeneration.source')" min-width="160" show-overflow-tooltip />
      <el-table-column prop="created_by_name" :label="$t('apiTesting.aiGeneration.creator')" width="100" />
      <el-table-column prop="created_at" :label="$t('apiTesting.aiGeneration.createdAt')" width="170">
        <template #default="{ row }">{{ formatDate(row.created_at) }}</template>
      </el-table-column>
      <el-table-column :label="$t('apiTesting.aiGeneration.operation')" width="160" fixed="right">
        <template #default="{ row }">
          <el-button size="small" @click="viewDetail(row)">{{ $t('apiTesting.aiGeneration.viewDetail') }}</el-button>
          <el-button size="small" type="danger" @click="deleteRecord(row)">{{ $t('apiTesting.common.delete') }}</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="showDetailDialog" :title="$t('apiTesting.aiGeneration.recordDetail')" width="900px" :close-on-click-modal="false">
      <div v-if="currentRecord" class="record-detail">
        <el-descriptions :column="2" border>
          <el-descriptions-item :label="$t('apiTesting.aiGeneration.taskName')">{{ currentRecord.name }}</el-descriptions-item>
          <el-descriptions-item :label="$t('apiTesting.aiGeneration.taskType')">{{ currentRecord.task_type_display }}</el-descriptions-item>
          <el-descriptions-item :label="$t('apiTesting.aiGeneration.status')">
            <el-tag :type="getStatusType(currentRecord.status)">{{ currentRecord.status_display }}</el-tag>
          </el-descriptions-item>
          <el-descriptions-item :label="$t('apiTesting.aiGeneration.progress')">
            {{ currentRecord.success_count }}/{{ currentRecord.total_count }}
            <span v-if="currentRecord.failed_count"> ({{ $t('apiTesting.aiGeneration.failed') }}: {{ currentRecord.failed_count }})</span>
          </el-descriptions-item>
          <el-descriptions-item :label="$t('apiTesting.aiGeneration.project')">{{ currentRecord.project_name || '-' }}</el-descriptions-item>
          <el-descriptions-item :label="$t('apiTesting.aiGeneration.source')">{{ currentRecord.source_name || '-' }}</el-descriptions-item>
          <el-descriptions-item :label="$t('apiTesting.aiGeneration.createdAt')" :span="2">{{ formatDate(currentRecord.created_at) }}</el-descriptions-item>
          <el-descriptions-item v-if="currentRecord.error_message" :label="$t('apiTesting.aiGeneration.errorMessage')" :span="2">
            <span class="error-text">{{ currentRecord.error_message }}</span>
          </el-descriptions-item>
        </el-descriptions>

        <div v-if="currentRecord.generated_request_ids?.length" class="detail-section">
          <h4>{{ $t('apiTesting.aiGeneration.generatedRequests') }}</h4>
          <el-tag v-for="id in currentRecord.generated_request_ids" :key="id" style="margin: 4px">{{ id }}</el-tag>
        </div>

        <div v-if="currentRecord.documentation" class="detail-section">
          <h4>{{ $t('apiTesting.aiGeneration.generatedDoc') }}</h4>
          <el-input type="textarea" :rows="12" :model-value="currentRecord.documentation" readonly />
        </div>

        <div v-if="currentRecord.logs" class="detail-section">
          <h4>{{ $t('apiTesting.aiGeneration.logs') }}</h4>
          <pre class="log-content">{{ currentRecord.logs }}</pre>
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Refresh, Search } from '@element-plus/icons-vue'
import { useI18n } from 'vue-i18n'
import { getAIGenerationRecords, deleteAIGenerationRecord } from '@/api/api-testing'
import dayjs from 'dayjs'

const { t } = useI18n()
const records = ref([])
const loading = ref(false)
const showDetailDialog = ref(false)
const currentRecord = ref(null)
const filters = reactive({
  status: '',
  task_type: '',
  search: ''
})

const formatDate = (date) => date ? dayjs(date).format('YYYY-MM-DD HH:mm:ss') : '-'

const getStatusType = (status) => {
  const map = {
    pending: 'info',
    running: 'warning',
    success: 'success',
    failed: 'danger',
    partial: 'warning'
  }
  return map[status] || 'info'
}

const loadRecords = async () => {
  loading.value = true
  try {
    const params = {}
    if (filters.status) params.status = filters.status
    if (filters.task_type) params.task_type = filters.task_type
    if (filters.search) params.search = filters.search
    const res = await getAIGenerationRecords(params)
    records.value = res.data.results || res.data || []
  } catch (error) {
    ElMessage.error(t('apiTesting.aiGeneration.messages.loadFailed'))
  } finally {
    loading.value = false
  }
}

const viewDetail = (row) => {
  currentRecord.value = row
  showDetailDialog.value = true
}

const deleteRecord = async (row) => {
  try {
    await ElMessageBox.confirm(
      t('apiTesting.aiGeneration.messages.deleteConfirm'),
      t('apiTesting.common.confirm'),
      { type: 'warning' }
    )
    await deleteAIGenerationRecord(row.id)
    ElMessage.success(t('apiTesting.aiGeneration.messages.deleteSuccess'))
    loadRecords()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error(t('apiTesting.aiGeneration.messages.deleteFailed'))
    }
  }
}

onMounted(loadRecords)
</script>

<style scoped>
.ai-generation-records {
  padding: 20px;
}
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}
.filter-bar {
  margin-bottom: 16px;
}
.detail-section {
  margin-top: 20px;
}
.detail-section h4 {
  margin-bottom: 10px;
}
.log-content {
  background: #f5f7fa;
  padding: 12px;
  border-radius: 4px;
  max-height: 300px;
  overflow: auto;
  white-space: pre-wrap;
  font-size: 12px;
}
.error-text {
  color: #f56c6c;
}
</style>
