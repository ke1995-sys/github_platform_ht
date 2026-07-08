<template>
  <div class="test-data-page">
    <el-card class="header-card">
      <div class="header-row">
        <div>
          <h2>{{ t('testData.title') }}</h2>
        </div>
      </div>
    </el-card>

    <el-tabs v-model="activeTab">
      <el-tab-pane :label="t('testData.tabs.connections')" name="connections">
        <div class="toolbar">
          <el-button type="primary" @click="openConnectionDialog()">{{ t('testData.addConnection') }}</el-button>
        </div>
        <el-table :data="connections" v-loading="loadingConnections" stripe border>
          <el-table-column prop="name" :label="t('testData.connectionName')" min-width="140" />
          <el-table-column prop="db_type" :label="t('testData.dbType')" width="100" />
          <el-table-column prop="host" :label="t('testData.host')" min-width="140" />
          <el-table-column prop="database" :label="t('testData.database')" min-width="120" />
          <el-table-column prop="username" :label="t('testData.username')" width="120" />
          <el-table-column :label="t('testData.actions')" width="220" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" @click="handleTestConnection(row)">{{ t('testData.testConnection') }}</el-button>
              <el-button link type="primary" @click="openConnectionDialog(row)">{{ t('common.edit') }}</el-button>
              <el-button link type="danger" @click="handleDeleteConnection(row)">{{ t('common.delete') }}</el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>

      <el-tab-pane :label="t('testData.tabs.sources')" name="sources">
        <div class="toolbar">
          <el-button type="primary" @click="openSourceDialog()">{{ t('testData.addSource') }}</el-button>
        </div>
        <el-table :data="sources" v-loading="loadingSources" stripe border>
          <el-table-column prop="name" :label="t('testData.sourceName')" min-width="140" />
          <el-table-column prop="source_type" :label="t('testData.sourceType')" width="120">
            <template #default="{ row }">{{ sourceTypeLabel(row.source_type) }}</template>
          </el-table-column>
          <el-table-column prop="connection_name" :label="t('testData.connection')" min-width="120" />
          <el-table-column prop="max_rows" :label="t('testData.maxRows')" width="90" />
          <el-table-column :label="t('testData.actions')" width="240" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" @click="handlePreviewSource(row)">{{ t('testData.preview') }}</el-button>
              <el-button link type="primary" @click="openSourceDialog(row)">{{ t('common.edit') }}</el-button>
              <el-button link type="danger" @click="handleDeleteSource(row)">{{ t('common.delete') }}</el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>
    </el-tabs>

    <el-dialog v-model="connectionDialogVisible" :title="connectionForm.id ? t('testData.editConnection') : t('testData.addConnection')" width="560px">
      <el-form :model="connectionForm" label-width="100px">
        <el-form-item :label="t('testData.connectionName')"><el-input v-model="connectionForm.name" /></el-form-item>
        <el-form-item :label="t('testData.host')"><el-input v-model="connectionForm.host" /></el-form-item>
        <el-form-item :label="t('testData.port')"><el-input-number v-model="connectionForm.port" :min="1" :max="65535" /></el-form-item>
        <el-form-item :label="t('testData.database')"><el-input v-model="connectionForm.database" /></el-form-item>
        <el-form-item :label="t('testData.username')"><el-input v-model="connectionForm.username" /></el-form-item>
        <el-form-item :label="t('testData.password')"><el-input v-model="connectionForm.password" type="password" show-password /></el-form-item>
        <el-form-item :label="t('testData.description')"><el-input v-model="connectionForm.description" type="textarea" :rows="2" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="connectionDialogVisible = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :loading="savingConnection" @click="saveConnection">{{ t('common.save') }}</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="sourceDialogVisible" :title="sourceForm.id ? t('testData.editSource') : t('testData.addSource')" width="720px">
      <el-form :model="sourceForm" label-width="110px">
        <el-form-item :label="t('testData.sourceName')"><el-input v-model="sourceForm.name" /></el-form-item>
        <el-form-item :label="t('testData.sourceType')">
          <el-select v-model="sourceForm.source_type" style="width: 100%">
            <el-option value="inline_json" label="内联 JSON" />
            <el-option value="csv" label="CSV" />
            <el-option value="sql" label="SQL 查询" />
          </el-select>
        </el-form-item>
        <el-form-item v-if="sourceForm.source_type === 'inline_json'" :label="t('testData.inlineJson')">
          <el-input v-model="sourceForm.inline_content" type="textarea" :rows="8" placeholder='[{"username":"a","password":"1"},{"username":"b","password":"2"}]' />
        </el-form-item>
        <template v-if="sourceForm.source_type === 'csv'">
          <el-form-item :label="t('testData.csvContent')">
            <el-input v-model="sourceForm.csv_content" type="textarea" :rows="8" placeholder="username,password&#10;a,1&#10;b,2" />
          </el-form-item>
          <el-form-item :label="t('testData.csvHasHeader')"><el-switch v-model="sourceForm.csv_has_header" /></el-form-item>
        </template>
        <template v-if="sourceForm.source_type === 'sql'">
          <el-form-item :label="t('testData.connection')">
            <el-select v-model="sourceForm.connection" style="width: 100%" clearable>
              <el-option v-for="c in connections" :key="c.id" :label="c.name" :value="c.id" />
            </el-select>
          </el-form-item>
          <el-form-item :label="t('testData.querySql')">
            <el-input v-model="sourceForm.query_sql" type="textarea" :rows="6" placeholder="SELECT username, password FROM test_users LIMIT 10" />
          </el-form-item>
        </template>
        <el-form-item :label="t('testData.maxRows')"><el-input-number v-model="sourceForm.max_rows" :min="1" :max="1000" /></el-form-item>
        <el-form-item :label="t('testData.description')"><el-input v-model="sourceForm.description" type="textarea" :rows="2" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="sourceDialogVisible = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :loading="savingSource" @click="saveSource">{{ t('common.save') }}</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="previewDialogVisible" :title="t('testData.preview')" width="800px">
      <el-table :data="previewRows" border max-height="400">
        <el-table-column v-for="col in previewColumns" :key="col" :prop="col" :label="col" min-width="120" />
      </el-table>
      <p v-if="previewError" class="preview-error">{{ previewError }}</p>
    </el-dialog>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  getDbConnections,
  createDbConnection,
  updateDbConnection,
  deleteDbConnection,
  testDbConnection,
  getParameterSources,
  createParameterSource,
  updateParameterSource,
  deleteParameterSource,
  previewParameterSource
} from '@/api/test-data'

const { t } = useI18n()

const activeTab = ref('sources')
const connections = ref([])
const sources = ref([])
const loadingConnections = ref(false)
const loadingSources = ref(false)
const connectionDialogVisible = ref(false)
const sourceDialogVisible = ref(false)
const savingConnection = ref(false)
const savingSource = ref(false)
const previewDialogVisible = ref(false)
const previewRows = ref([])
const previewColumns = ref([])
const previewError = ref('')

const connectionForm = reactive({
  id: null,
  name: '',
  description: '',
  db_type: 'mysql',
  host: '127.0.0.1',
  port: 3306,
  database: '',
  username: '',
  password: ''
})

const sourceForm = reactive({
  id: null,
  name: '',
  description: '',
  source_type: 'inline_json',
  inline_content: '',
  csv_content: '',
  csv_has_header: true,
  connection: null,
  query_sql: '',
  max_rows: 100
})

const sourceTypeLabel = (type) => ({ inline_json: 'JSON', csv: 'CSV', sql: 'SQL' }[type] || type)

const loadConnections = async () => {
  loadingConnections.value = true
  try {
    const res = await getDbConnections()
    connections.value = res.data?.results || res.data || []
  } finally {
    loadingConnections.value = false
  }
}

const loadSources = async () => {
  loadingSources.value = true
  try {
    const res = await getParameterSources()
    sources.value = res.data?.results || res.data || []
  } finally {
    loadingSources.value = false
  }
}

const openConnectionDialog = (row = null) => {
  Object.assign(connectionForm, {
    id: row?.id || null,
    name: row?.name || '',
    description: row?.description || '',
    db_type: row?.db_type || 'mysql',
    host: row?.host || '127.0.0.1',
    port: row?.port || 3306,
    database: row?.database || '',
    username: row?.username || '',
    password: ''
  })
  connectionDialogVisible.value = true
}

const saveConnection = async () => {
  savingConnection.value = true
  try {
    const payload = { ...connectionForm }
    delete payload.id
    if (connectionForm.id) {
      await updateDbConnection(connectionForm.id, payload)
    } else {
      await createDbConnection(payload)
    }
    ElMessage.success(t('common.success'))
    connectionDialogVisible.value = false
    await loadConnections()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || e.message)
  } finally {
    savingConnection.value = false
  }
}

const handleTestConnection = async (row) => {
  try {
    const res = await testDbConnection(row.id)
    ElMessage[res.data?.success ? 'success' : 'error'](res.data?.message || '')
  } catch (e) {
    ElMessage.error(e.response?.data?.message || e.message)
  }
}

const handleDeleteConnection = async (row) => {
  await ElMessageBox.confirm(t('testData.deleteConnectionConfirm', { name: row.name }), t('common.tips'))
  await deleteDbConnection(row.id)
  ElMessage.success(t('common.success'))
  loadConnections()
}

const openSourceDialog = (row = null) => {
  Object.assign(sourceForm, {
    id: row?.id || null,
    name: row?.name || '',
    description: row?.description || '',
    source_type: row?.source_type || 'inline_json',
    inline_content: row?.inline_content || '',
    csv_content: row?.csv_content || '',
    csv_has_header: row?.csv_has_header ?? true,
    connection: row?.connection || null,
    query_sql: row?.query_sql || '',
    max_rows: row?.max_rows || 100
  })
  sourceDialogVisible.value = true
}

const saveSource = async () => {
  savingSource.value = true
  try {
    const payload = { ...sourceForm }
    delete payload.id
    if (sourceForm.id) {
      await updateParameterSource(sourceForm.id, payload)
    } else {
      await createParameterSource(payload)
    }
    ElMessage.success(t('common.success'))
    sourceDialogVisible.value = false
    await loadSources()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || e.message)
  } finally {
    savingSource.value = false
  }
}

const handlePreviewSource = async (row) => {
  previewError.value = ''
  previewRows.value = []
  previewColumns.value = []
  try {
    const res = await previewParameterSource(row.id)
    if (res.data?.error) {
      previewError.value = res.data.error
    } else {
      previewRows.value = res.data?.rows || []
      if (previewRows.value.length) {
        previewColumns.value = Object.keys(previewRows.value[0])
      }
    }
    previewDialogVisible.value = true
  } catch (e) {
    ElMessage.error(e.message)
  }
}

const handleDeleteSource = async (row) => {
  await ElMessageBox.confirm(t('testData.deleteSourceConfirm', { name: row.name }), t('common.tips'))
  await deleteParameterSource(row.id)
  ElMessage.success(t('common.success'))
  loadSources()
}

onMounted(async () => {
  await loadConnections()
  await loadSources()
})
</script>

<style scoped>
.test-data-page {
  padding: 16px;
}
.header-card {
  margin-bottom: 16px;
}
.subtitle {
  color: #909399;
  margin: 8px 0 0;
}
.toolbar {
  margin-bottom: 12px;
}
.preview-error {
  color: #f56c6c;
  margin-top: 12px;
}
</style>
