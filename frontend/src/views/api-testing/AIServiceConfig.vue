<template>
  <div class="ai-service-config">
    <div class="page-header">
      <h1>{{ $t('apiTesting.aiServiceConfig.title') }}</h1>
      <p>{{ $t('apiTesting.aiServiceConfig.description') }}</p>
    </div>

    <div class="main-content">
      <div class="configs-section">
        <div class="section-header">
          <h2>{{ $t('apiTesting.aiServiceConfig.configList') }}</h2>
          <div class="header-actions">
            <el-button type="success" :loading="syncing" @click="syncFromPlatform">
              {{ $t('apiTesting.aiServiceConfig.syncFromPlatform') }}
            </el-button>
            <button class="add-config-btn" type="button" @click="openAddModal">
              {{ $t('apiTesting.aiServiceConfig.addConfig') }}
            </button>
          </div>
        </div>

        <div v-loading="loading" class="configs-grid">
          <div v-for="config in configs" :key="config.id" class="config-card">
            <div class="config-header">
              <div class="config-title">
                <h3>{{ config.name || $t('apiTesting.aiServiceConfig.unnamed') }}</h3>
                <div class="config-badges">
                  <span class="provider-badge" :class="config.service_type">
                    {{ getServiceTypeLabel(config.service_type) }}
                  </span>
                  <span class="role-badge">{{ config.role_display }}</span>
                  <span class="status-badge" :class="{ active: config.is_active }">
                    {{ config.is_active ? $t('apiTesting.aiServiceConfig.enabled') : $t('apiTesting.aiServiceConfig.disabled') }}
                  </span>
                </div>
              </div>
              <div class="config-actions">
                <el-switch
                  v-model="config.is_active"
                  :loading="config.toggling"
                  :active-text="$t('apiTesting.aiServiceConfig.enabled')"
                  :inactive-text="$t('apiTesting.aiServiceConfig.disabled')"
                  @change="toggleActive(config)"
                />
                <button class="test-btn" type="button" :disabled="config.testing" @click="testConnection(config)">
                  {{ config.testing ? $t('apiTesting.aiServiceConfig.testing') : $t('apiTesting.aiServiceConfig.testConnection') }}
                </button>
                <button class="edit-btn" type="button" @click="editConfig(config)">{{ $t('apiTesting.aiServiceConfig.edit') }}</button>
                <button class="delete-btn" type="button" @click="deleteConfig(config.id)">{{ $t('apiTesting.aiServiceConfig.delete') }}</button>
              </div>
            </div>

            <div class="config-details">
              <div class="detail-item">
                <label>{{ $t('apiTesting.aiServiceConfig.modelName') }}:</label>
                <span>{{ config.model_name }}</span>
              </div>
              <div class="detail-item">
                <label>{{ $t('apiTesting.aiServiceConfig.apiBaseUrl') }}:</label>
                <span>{{ config.base_url }}</span>
              </div>
              <div class="detail-item">
                <label>{{ $t('apiTesting.aiServiceConfig.maxTokens') }}:</label>
                <span>{{ config.max_tokens }}</span>
              </div>
              <div class="detail-item">
                <label>{{ $t('apiTesting.aiServiceConfig.temperature') }}:</label>
                <span>{{ config.temperature }}</span>
              </div>
              <div class="detail-item">
                <label>{{ $t('apiTesting.aiServiceConfig.createdAt') }}:</label>
                <span>{{ formatDate(config.created_at) }}</span>
              </div>
            </div>
          </div>
        </div>

        <div v-if="!loading && configs.length === 0" class="empty-state">
          <h3>{{ $t('apiTesting.aiServiceConfig.emptyTitle') }}</h3>
          <p>{{ $t('apiTesting.aiServiceConfig.emptyDescription') }}</p>
          <button class="add-first-config-btn" type="button" @click="openAddModal">
            {{ $t('apiTesting.aiServiceConfig.addFirstConfig') }}
          </button>
        </div>
      </div>
    </div>

    <!-- 添加/编辑弹窗 -->
    <div v-show="showModal" class="config-modal" @keydown.esc="closeModal">
      <div class="modal-content" @click.stop>
        <div class="modal-header">
          <h3>{{ isEditing ? $t('apiTesting.aiServiceConfig.editConfig') : $t('apiTesting.aiServiceConfig.addConfig') }}</h3>
          <button class="close-btn" type="button" @click="closeModal">×</button>
        </div>
        <div class="modal-body">
          <el-form ref="formRef" :model="form" :rules="rules" label-width="120px">
            <el-form-item :label="$t('apiTesting.aiServiceConfig.configName')" prop="name">
              <el-input v-model="form.name" :placeholder="$t('apiTesting.aiServiceConfig.inputConfigName')" />
            </el-form-item>
            <el-form-item :label="$t('apiTesting.aiServiceConfig.serviceType')" prop="service_type">
              <el-select v-model="form.service_type" style="width: 100%" @change="onServiceTypeChange">
                <el-option :label="$t('apiTesting.aiServiceConfig.serviceTypes.openai')" value="openai" />
                <el-option :label="$t('apiTesting.aiServiceConfig.serviceTypes.azure')" value="azure" />
                <el-option :label="$t('apiTesting.aiServiceConfig.serviceTypes.anthropic')" value="anthropic" />
                <el-option :label="$t('apiTesting.aiServiceConfig.serviceTypes.deepseek')" value="deepseek" />
                <el-option :label="$t('apiTesting.aiServiceConfig.serviceTypes.qwen')" value="qwen" />
                <el-option :label="$t('apiTesting.aiServiceConfig.serviceTypes.siliconflow')" value="siliconflow" />
                <el-option :label="$t('apiTesting.aiServiceConfig.serviceTypes.other')" value="other" />
              </el-select>
            </el-form-item>
            <el-form-item prop="role">
              <template #label>
                <span>{{ $t('apiTesting.aiServiceConfig.roleType') }}</span>
                <el-tooltip :content="roleTypeTooltip" placement="top" :show-after="200">
                  <el-icon style="margin-left:4px;cursor:help"><QuestionFilled /></el-icon>
                </el-tooltip>
              </template>
              <el-select v-model="form.role" style="width: 100%">
                <el-option :label="$t('apiTesting.aiServiceConfig.roleTypes.docExtractor')" value="doc_extractor">
                  <el-tooltip :content="$t('apiTesting.aiServiceConfig.roleHints.docExtractor')" placement="right">
                    <span>{{ $t('apiTesting.aiServiceConfig.roleTypes.docExtractor') }}</span>
                  </el-tooltip>
                </el-option>
                <el-option :label="$t('apiTesting.aiServiceConfig.roleTypes.naming')" value="naming">
                  <el-tooltip :content="$t('apiTesting.aiServiceConfig.roleHints.naming')" placement="right">
                    <span>{{ $t('apiTesting.aiServiceConfig.roleTypes.naming') }}</span>
                  </el-tooltip>
                </el-option>
                <el-option :label="$t('apiTesting.aiServiceConfig.roleTypes.mockData')" value="mock_data">
                  <el-tooltip :content="$t('apiTesting.aiServiceConfig.roleHints.mockData')" placement="right">
                    <span>{{ $t('apiTesting.aiServiceConfig.roleTypes.mockData') }}</span>
                  </el-tooltip>
                </el-option>
                <el-option :label="$t('apiTesting.aiServiceConfig.roleTypes.description')" value="description">
                  <el-tooltip :content="$t('apiTesting.aiServiceConfig.roleHints.description')" placement="right">
                    <span>{{ $t('apiTesting.aiServiceConfig.roleTypes.description') }}</span>
                  </el-tooltip>
                </el-option>
              </el-select>
              <div v-if="roleHint(form.role)" class="form-hint">{{ roleHint(form.role) }}</div>
            </el-form-item>
            <el-form-item :label="$t('apiTesting.aiServiceConfig.apiKey')" prop="api_key">
              <el-input
                v-model="form.api_key"
                type="password"
                show-password
                :placeholder="isEditing ? $t('apiTesting.aiServiceConfig.apiKeyPlaceholderEdit') : $t('apiTesting.aiServiceConfig.inputApiKey')"
              />
              <div v-if="isEditing && form.api_key && form.api_key.includes('*')" class="form-hint">
                {{ $t('apiTesting.aiServiceConfig.apiKeyMaskHint') }}
              </div>
            </el-form-item>
            <el-form-item :label="$t('apiTesting.aiServiceConfig.apiBaseUrl')" prop="base_url">
              <el-input v-model="form.base_url" :placeholder="$t('apiTesting.aiServiceConfig.inputApiBaseUrl')" />
            </el-form-item>
            <el-form-item :label="$t('apiTesting.aiServiceConfig.modelName')" prop="model_name">
              <div class="model-name-row">
                <el-input v-model="form.model_name" :placeholder="$t('apiTesting.aiServiceConfig.inputModelName')" />
                <el-button :loading="fetchingModels" @click="fetchAvailableModels">
                  {{ $t('apiTesting.aiServiceConfig.fetchModels') }}
                </el-button>
              </div>
              <div v-if="availableModels.length" class="model-list-panel">
                <el-tag
                  v-for="model in availableModels.slice(0, 20)"
                  :key="model"
                  class="model-tag"
                  :type="form.model_name === model ? 'primary' : 'info'"
                  @click="form.model_name = model"
                >
                  {{ model }}
                </el-tag>
              </div>
            </el-form-item>
            <el-form-item :label="$t('apiTesting.aiServiceConfig.maxTokens')" prop="max_tokens">
              <el-input-number v-model="form.max_tokens" :min="100" :max="32000" :step="100" />
            </el-form-item>
            <el-form-item :label="$t('apiTesting.aiServiceConfig.temperature')" prop="temperature">
              <el-slider v-model="form.temperature" :min="0" :max="2" :step="0.1" show-input />
            </el-form-item>
            <el-form-item :label="$t('apiTesting.aiServiceConfig.isActive')" prop="is_active">
              <el-switch v-model="form.is_active" />
            </el-form-item>
          </el-form>
          <div class="modal-actions">
            <el-button @click="closeModal">{{ $t('apiTesting.aiServiceConfig.cancel') }}</el-button>
            <el-button :loading="testingInModal" @click="testConnectionInModal">
              {{ $t('apiTesting.aiServiceConfig.testConnection') }}
            </el-button>
            <el-button type="primary" :loading="saving" @click="saveConfig">
              {{ $t('apiTesting.aiServiceConfig.save') }}
            </el-button>
          </div>
        </div>
      </div>
    </div>

    <!-- 测试结果弹窗 -->
    <el-dialog
      v-model="showTestResult"
      :title="$t('apiTesting.aiServiceConfig.testResult')"
      width="520px"
      :close-on-click-modal="false"
    >
      <div class="test-result" :class="{ success: testResult.success, error: !testResult.success }">
        <h4>{{ testResult.success ? $t('apiTesting.aiServiceConfig.connectionSuccess') : $t('apiTesting.aiServiceConfig.connectionFailed') }}</h4>
        <p>{{ testResult.message }}</p>
        <p v-if="testResult.response" class="ai-response">{{ testResult.response }}</p>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { QuestionFilled } from '@element-plus/icons-vue'
import { useI18n } from 'vue-i18n'
import api from '@/utils/api'
import { syncAiServiceConfigs } from '@/api/api-testing'

const { t } = useI18n()

const loading = ref(false)
const syncing = ref(false)
const configs = ref([])
const showModal = ref(false)
const showTestResult = ref(false)
const isEditing = ref(false)
const editingConfigId = ref(null)
const saving = ref(false)
const testingInModal = ref(false)
const fetchingModels = ref(false)
const availableModels = ref([])
const formRef = ref(null)

const testResult = ref({
  success: false,
  message: '',
  response: ''
})

const serviceBaseUrlMap = {
  openai: 'https://api.openai.com/v1',
  azure: '',
  anthropic: 'https://api.anthropic.com/v1',
  deepseek: 'https://api.deepseek.com',
  qwen: 'https://dashscope.aliyuncs.com/compatible-mode/v1',
  siliconflow: 'https://api.siliconflow.cn/v1',
  other: ''
}

const form = reactive({
  name: '',
  service_type: '',
  role: '',
  api_key: '',
  base_url: '',
  model_name: '',
  max_tokens: 4096,
  temperature: 0.7,
  is_active: true
})

const rules = computed(() => ({
  name: [{ required: true, message: t('apiTesting.aiServiceConfig.validation.configNameRequired'), trigger: 'blur' }],
  service_type: [{ required: true, message: t('apiTesting.aiServiceConfig.validation.serviceTypeRequired'), trigger: 'change' }],
  role: [{ required: true, message: t('apiTesting.aiServiceConfig.validation.roleTypeRequired'), trigger: 'change' }],
  api_key: [{ required: !isEditing.value, message: t('apiTesting.aiServiceConfig.validation.apiKeyRequired'), trigger: 'blur' }],
  base_url: [{ required: true, message: t('apiTesting.aiServiceConfig.validation.apiBaseUrlRequired'), trigger: 'blur' }],
  model_name: [{ required: true, message: t('apiTesting.aiServiceConfig.validation.modelNameRequired'), trigger: 'blur' }]
}))

const getServiceTypeLabel = (serviceType) => {
  const key = `apiTesting.aiServiceConfig.serviceTypes.${serviceType}`
  const label = t(key)
  return label !== key ? label : serviceType
}

const formatDate = (dateString) => {
  if (!dateString) return ''
  return new Date(dateString).toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit'
  })
}

const resetForm = () => {
  editingConfigId.value = null
  availableModels.value = []
  Object.assign(form, {
    name: '',
    service_type: '',
    role: '',
    api_key: '',
    base_url: '',
    model_name: '',
    max_tokens: 4096,
    temperature: 0.7,
    is_active: true
  })
  formRef.value?.resetFields()
}

const openAddModal = () => {
  isEditing.value = false
  resetForm()
  showModal.value = true
}

const closeModal = () => {
  showModal.value = false
  isEditing.value = false
  resetForm()
}

const roleHint = (role) => {
  const key = {
    doc_extractor: 'docExtractor',
    naming: 'naming',
    mock_data: 'mockData',
    description: 'description',
  }[role]
  return key ? t(`apiTesting.aiServiceConfig.roleHints.${key}`) : ''
}

const roleTypeTooltip = computed(() => {
  return roleHint(form.role) || t('apiTesting.aiServiceConfig.roleTypeOverview')
})

const syncFromPlatform = async () => {
  syncing.value = true
  try {
    const res = await syncAiServiceConfigs()
    ElMessage.success(res.data.message || t('apiTesting.aiServiceConfig.syncSuccess'))
    await loadConfigs()
  } catch (error) {
    ElMessage.error(error.response?.data?.error || t('apiTesting.aiServiceConfig.syncFailed'))
  } finally {
    syncing.value = false
  }
}

const loadConfigs = async () => {
  loading.value = true
  try {
    const res = await api.get('/api-testing/ai-service-configs/')
    const list = res.data.results || res.data || []
    configs.value = list.map(item => ({ ...item, toggling: false, testing: false }))
  } catch (error) {
    ElMessage.error(t('apiTesting.aiServiceConfig.messages.loadFailed'))
  } finally {
    loading.value = false
  }
}

const editConfig = (config) => {
  isEditing.value = true
  editingConfigId.value = config.id
  const maskedKey = '*'.repeat(Math.max((config.api_key || '').length, 8))
  Object.assign(form, {
    name: config.name,
    service_type: config.service_type,
    role: config.role,
    api_key: maskedKey,
    base_url: config.base_url,
    model_name: config.model_name,
    max_tokens: config.max_tokens,
    temperature: config.temperature,
    is_active: config.is_active
  })
  showModal.value = true
}

const onServiceTypeChange = () => {
  if (serviceBaseUrlMap[form.service_type]) {
    form.base_url = serviceBaseUrlMap[form.service_type]
  }
}

const buildSavePayload = () => {
  const payload = { ...form }
  if (isEditing.value && (!payload.api_key || payload.api_key.includes('*'))) {
    delete payload.api_key
  }
  return payload
}

const saveConfig = async () => {
  if (!formRef.value) return
  try {
    await formRef.value.validate()
  } catch {
    return
  }

  saving.value = true
  try {
    const payload = buildSavePayload()
    if (isEditing.value) {
      await api.put(`/api-testing/ai-service-configs/${editingConfigId.value}/`, payload)
      ElMessage.success(t('apiTesting.aiServiceConfig.messages.updateSuccess'))
    } else {
      await api.post('/api-testing/ai-service-configs/', payload)
      ElMessage.success(t('apiTesting.aiServiceConfig.messages.createSuccess'))
    }
    closeModal()
    await loadConfigs()
  } catch (error) {
    ElMessage.error(error.response?.data?.detail || error.response?.data?.message || t('apiTesting.aiServiceConfig.messages.saveFailed'))
  } finally {
    saving.value = false
  }
}

const deleteConfig = async (id) => {
  try {
    await ElMessageBox.confirm(t('apiTesting.aiServiceConfig.messages.confirmDelete'), t('apiTesting.common.tip'), { type: 'warning' })
    await api.delete(`/api-testing/ai-service-configs/${id}/`)
    ElMessage.success(t('apiTesting.aiServiceConfig.messages.deleteSuccess'))
    await loadConfigs()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error(t('apiTesting.aiServiceConfig.messages.deleteFailed'))
    }
  }
}

const showTestResultDialog = (result) => {
  testResult.value = {
    success: !!result.success,
    message: result.message || (result.success ? t('apiTesting.aiServiceConfig.messages.testSuccess') : t('apiTesting.aiServiceConfig.messages.testFailed')),
    response: result.response || ''
  }
  showTestResult.value = true
}

const testConnection = async (config) => {
  config.testing = true
  try {
    const res = await api.post('/api-testing/ai-service-configs/test_connection/', { config_id: config.id }, { timeout: 90000 })
    showTestResultDialog(res.data)
  } catch (error) {
    showTestResultDialog({
      success: false,
      message: error.response?.data?.message || error.response?.data?.error || t('apiTesting.aiServiceConfig.messages.testFailed')
    })
  } finally {
    config.testing = false
  }
}

const testConnectionInModal = async () => {
  if (!form.api_key && !isEditing.value) {
    ElMessage.warning(t('apiTesting.aiServiceConfig.validation.apiKeyRequired'))
    return
  }
  if (!form.base_url || !form.model_name) {
    ElMessage.warning(t('apiTesting.aiServiceConfig.messages.fillRequiredForTest'))
    return
  }

  testingInModal.value = true
  try {
    let res
    if (isEditing.value && form.api_key.includes('*')) {
      res = await api.post('/api-testing/ai-service-configs/test_connection/', { config_id: editingConfigId.value }, { timeout: 90000 })
    } else {
      res = await api.post('/api-testing/ai-service-configs/test_connection/', {
        api_key: form.api_key,
        base_url: form.base_url,
        model_name: form.model_name,
        max_tokens: form.max_tokens
      }, { timeout: 90000 })
    }
    showTestResultDialog(res.data)
  } catch (error) {
    showTestResultDialog({
      success: false,
      message: error.response?.data?.message || error.response?.data?.error || t('apiTesting.aiServiceConfig.messages.testFailed')
    })
  } finally {
    testingInModal.value = false
  }
}

const fetchAvailableModels = async () => {
  if (!form.base_url) {
    ElMessage.warning(t('apiTesting.aiServiceConfig.validation.apiBaseUrlRequired'))
    return
  }
  if (!form.api_key && !isEditing.value) {
    ElMessage.warning(t('apiTesting.aiServiceConfig.validation.apiKeyRequired'))
    return
  }

  fetchingModels.value = true
  try {
    const payload = isEditing.value && form.api_key.includes('*')
      ? { config_id: editingConfigId.value }
      : { api_key: form.api_key, base_url: form.base_url }
    const res = await api.post('/api-testing/ai-service-configs/available_models/', payload)
    availableModels.value = res.data.models || []
    ElMessage.success(t('apiTesting.aiServiceConfig.messages.fetchModelsSuccess', { count: availableModels.value.length }))
  } catch (error) {
    ElMessage.error(error.response?.data?.message || t('apiTesting.aiServiceConfig.messages.fetchModelsFailed'))
  } finally {
    fetchingModels.value = false
  }
}

const toggleActive = async (config) => {
  if (config.is_active) {
    const sameRoleActive = configs.value.filter(c => c.id !== config.id && c.role === config.role && c.is_active)
    if (sameRoleActive.length) {
      try {
        await ElMessageBox.confirm(
          t('apiTesting.aiServiceConfig.messages.toggleConfirm', { name: config.name, role: config.role_display }),
          t('apiTesting.common.tip'),
          { type: 'warning' }
        )
      } catch {
        config.is_active = false
        return
      }
    }
  }

  config.toggling = true
  try {
    await api.patch(`/api-testing/ai-service-configs/${config.id}/`, { is_active: config.is_active })
    ElMessage.success(t('apiTesting.aiServiceConfig.messages.toggleSuccess'))
    await loadConfigs()
  } catch (error) {
    config.is_active = !config.is_active
    ElMessage.error(error.response?.data?.message || t('apiTesting.aiServiceConfig.messages.toggleFailed'))
  } finally {
    config.toggling = false
  }
}

onMounted(loadConfigs)
</script>

<style scoped>
.ai-service-config {
  padding: 20px;
  max-width: 1400px;
  margin: 0 auto;
}

.page-header {
  text-align: center;
  margin-bottom: 32px;
}

.page-header h1 {
  margin: 0 0 8px;
  font-size: 28px;
  color: #2c3e50;
}

.page-header p {
  margin: 0;
  color: #7f8c8d;
}

.section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.header-actions {
  display: flex;
  gap: 10px;
  align-items: center;
}

.add-config-btn,
.add-first-config-btn {
  background: #409eff;
  color: #fff;
  border: none;
  border-radius: 6px;
  padding: 10px 18px;
  cursor: pointer;
}

.configs-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(420px, 1fr));
  gap: 20px;
}

.config-card {
  background: #fff;
  border: 1px solid #ebeef5;
  border-radius: 12px;
  padding: 20px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
}

.config-header {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 16px;
}

.config-title h3 {
  margin: 0 0 10px;
  font-size: 18px;
}

.config-badges {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.provider-badge,
.role-badge,
.status-badge {
  display: inline-block;
  padding: 2px 10px;
  border-radius: 12px;
  font-size: 12px;
  background: #f0f2f5;
  color: #606266;
}

.status-badge.active {
  background: #e1f3d8;
  color: #67c23a;
}

.config-actions {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 8px;
}

.test-btn,
.edit-btn,
.delete-btn {
  border: none;
  border-radius: 6px;
  padding: 6px 12px;
  cursor: pointer;
  font-size: 13px;
}

.test-btn {
  background: #ecf5ff;
  color: #409eff;
}

.edit-btn {
  background: #f4f4f5;
  color: #606266;
}

.delete-btn {
  background: #fef0f0;
  color: #f56c6c;
}

.config-details {
  display: grid;
  gap: 8px;
}

.detail-item {
  display: flex;
  gap: 8px;
  font-size: 13px;
  color: #606266;
}

.detail-item label {
  min-width: 88px;
  color: #909399;
}

.empty-state {
  text-align: center;
  padding: 60px 20px;
  color: #909399;
}

.config-modal {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.45);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 2000;
}

.modal-content {
  width: 720px;
  max-height: 90vh;
  overflow: auto;
  background: #fff;
  border-radius: 12px;
}

.modal-header,
.modal-body {
  padding: 20px 24px;
}

.modal-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  border-bottom: 1px solid #ebeef5;
}

.close-btn {
  border: none;
  background: transparent;
  font-size: 24px;
  cursor: pointer;
}

.modal-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 16px;
}

.model-name-row {
  display: flex;
  gap: 10px;
  width: 100%;
}

.model-list-panel {
  margin-top: 10px;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.model-tag {
  cursor: pointer;
}

.form-hint {
  margin-top: 6px;
  font-size: 12px;
  color: #909399;
}

.test-result.success h4 {
  color: #67c23a;
}

.test-result.error h4 {
  color: #f56c6c;
}

.ai-response {
  margin-top: 10px;
  padding: 10px;
  background: #f5f7fa;
  border-radius: 6px;
  white-space: pre-wrap;
}
</style>
