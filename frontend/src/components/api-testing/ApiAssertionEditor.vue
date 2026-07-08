<template>
  <div class="assertions-editor">
    <div class="assertions-header">
      <el-button size="small" type="primary" @click="addAssertion">
        <el-icon><Plus /></el-icon>
        {{ $t('apiTesting.interface.addAssertion') }}
      </el-button>
    </div>

    <div class="assertions-list">
      <div
        v-for="(assertion, index) in localAssertions"
        :key="index"
        class="assertion-item"
      >
        <div class="assertion-header">
          <el-input
            v-model="assertion.name"
            :placeholder="$t('apiTesting.interface.assertionName')"
            size="small"
            class="assertion-name"
          />
          <el-button
            size="small"
            type="danger"
            circle
            @click="removeAssertion(index)"
          >
            <el-icon><Delete /></el-icon>
          </el-button>
        </div>

        <div class="assertion-config">
          <el-select
            v-model="assertion.type"
            :placeholder="$t('apiTesting.interface.selectAssertionType')"
            size="small"
            @change="onAssertionTypeChange(assertion)"
          >
            <el-option :label="$t('apiTesting.interface.assertionTypes.statusCode')" value="status_code" />
            <el-option :label="$t('apiTesting.interface.assertionTypes.responseTime')" value="response_time" />
            <el-option :label="$t('apiTesting.interface.assertionTypes.contains')" value="contains" />
            <el-option :label="$t('apiTesting.interface.assertionTypes.jsonPath')" value="json_path" />
            <el-option :label="$t('apiTesting.interface.assertionTypes.header')" value="header" />
            <el-option :label="$t('apiTesting.interface.assertionTypes.equals')" value="equals" />
            <el-option :label="$t('apiTesting.interface.assertionTypes.dbQuery')" value="db_query" />
          </el-select>

          <div v-if="assertion.type" class="assertion-params">
            <div v-if="assertion.type === 'status_code'">
              <el-input-number
                v-model="assertion.expected"
                :min="100"
                :max="599"
                size="small"
                :placeholder="$t('apiTesting.interface.expectedStatusCode')"
              />
            </div>

            <div v-else-if="assertion.type === 'response_time'">
              <el-input-number
                v-model="assertion.expected"
                :min="1"
                size="small"
                :placeholder="$t('apiTesting.interface.maxResponseTime')"
              />
            </div>

            <div v-else-if="assertion.type === 'contains'">
              <el-input
                v-model="assertion.expected"
                :placeholder="$t('apiTesting.interface.expectedContains')"
                size="small"
              />
            </div>

            <div v-else-if="assertion.type === 'json_path'">
              <el-input
                v-model="assertion.json_path"
                :placeholder="$t('apiTesting.interface.jsonPathExample')"
                size="small"
                class="assertion-input"
              />
              <el-input
                v-model="assertion.expected"
                :placeholder="$t('apiTesting.interface.expectedValue')"
                size="small"
              />
            </div>

            <div v-else-if="assertion.type === 'header'">
              <el-input
                v-model="assertion.header_name"
                :placeholder="$t('apiTesting.interface.headerNameLabel')"
                size="small"
                class="assertion-input"
              />
              <el-input
                v-model="assertion.expected_value"
                :placeholder="$t('apiTesting.interface.expectedValue')"
                size="small"
              />
            </div>

            <div v-else-if="assertion.type === 'equals'">
              <el-input
                v-model="assertion.expected"
                :placeholder="$t('apiTesting.interface.expectedMatch')"
                size="small"
              />
            </div>

            <div v-else-if="assertion.type === 'db_query'" class="db-assertion-config">
              <p class="db-assertion-tip">{{ $t('apiTesting.interface.dbAssertionTip') }}</p>
              <el-select
                v-model="assertion.connection_id"
                :placeholder="$t('apiTesting.interface.selectDbConnection')"
                size="small"
                filterable
                style="width: 100%; margin-bottom: 8px"
              >
                <el-option
                  v-for="conn in dbConnections"
                  :key="conn.id"
                  :label="conn.name"
                  :value="conn.id"
                />
              </el-select>
              <el-input
                v-model="assertion.sql"
                type="textarea"
                :rows="3"
                :placeholder="$t('apiTesting.interface.dbAssertionSqlPlaceholder')"
                size="small"
                class="assertion-input"
              />
              <el-input
                v-model="assertion.field"
                :placeholder="$t('apiTesting.interface.dbAssertionField')"
                size="small"
                class="assertion-input"
              />
              <el-select
                v-model="assertion.operator"
                :placeholder="$t('apiTesting.interface.dbAssertionOperator')"
                size="small"
                style="width: 100%; margin-bottom: 8px"
              >
                <el-option :label="$t('apiTesting.interface.dbOperators.equals')" value="equals" />
                <el-option :label="$t('apiTesting.interface.dbOperators.contains')" value="contains" />
                <el-option :label="$t('apiTesting.interface.dbOperators.rowCount')" value="row_count" />
                <el-option :label="$t('apiTesting.interface.dbOperators.gt')" value="gt" />
                <el-option :label="$t('apiTesting.interface.dbOperators.gte')" value="gte" />
              </el-select>
              <el-input
                v-model="assertion.expected"
                :placeholder="$t('apiTesting.interface.dbAssertionExpected')"
                size="small"
              />
            </div>
          </div>
        </div>
      </div>

      <div v-if="!localAssertions.length" class="no-assertions">
        <p>{{ emptyHint || $t('apiTesting.interface.noAssertions') }}</p>
        <el-button size="small" type="primary" @click="addAssertion">
          <el-icon><Plus /></el-icon>
          {{ $t('apiTesting.interface.addFirstAssertion') }}
        </el-button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref, watch } from 'vue'
import { Plus, Delete } from '@element-plus/icons-vue'
import { useI18n } from 'vue-i18n'
import { getDbConnections } from '@/api/test-data'

const props = defineProps({
  modelValue: { type: Array, default: () => [] },
  emptyHint: { type: String, default: '' }
})

const emit = defineEmits(['update:modelValue'])

const { t } = useI18n()
const localAssertions = ref([])
const dbConnections = ref([])
const syncingFromParent = ref(false)

const syncFromParent = (value) => {
  syncingFromParent.value = true
  localAssertions.value = JSON.parse(JSON.stringify(value || []))
  syncingFromParent.value = false
}

watch(() => props.modelValue, (value) => {
  syncFromParent(value)
}, { immediate: true, deep: true })

watch(localAssertions, (value) => {
  if (syncingFromParent.value) return
  emit('update:modelValue', JSON.parse(JSON.stringify(value)))
}, { deep: true })

const addAssertion = () => {
  localAssertions.value.push({
    name: `${t('apiTesting.interface.assertion')}${localAssertions.value.length + 1}`,
    type: 'status_code',
    expected: 200
  })
}

const removeAssertion = (index) => {
  localAssertions.value.splice(index, 1)
}

const onAssertionTypeChange = (assertion) => {
  if (assertion.type === 'status_code') {
    assertion.expected = 200
  } else if (assertion.type === 'response_time') {
    assertion.expected = 1000
  } else if (assertion.type === 'contains') {
    assertion.expected = ''
  } else if (assertion.type === 'json_path') {
    assertion.json_path = ''
    assertion.expected = ''
  } else if (assertion.type === 'header') {
    assertion.header_name = ''
    assertion.expected_value = ''
  } else if (assertion.type === 'equals') {
    assertion.expected = ''
  } else if (assertion.type === 'db_query') {
    assertion.connection_id = dbConnections.value[0]?.id || null
    assertion.sql = ''
    assertion.field = ''
    assertion.operator = 'equals'
    assertion.expected = ''
    assertion.max_rows = 1
  }
}

const loadDbConnections = async () => {
  try {
    const res = await getDbConnections()
    dbConnections.value = res.data?.results || res.data || []
  } catch {
    dbConnections.value = []
  }
}

onMounted(loadDbConnections)
</script>

<style scoped>
.assertions-editor {
  padding: 16px;
  background: #f8f9fa;
  border-radius: 12px;
  border: 1px solid #e9ecef;
}

.assertions-header {
  display: flex;
  justify-content: flex-end;
  margin-bottom: 16px;
}

.assertions-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
  max-height: 55vh;
  overflow-y: auto;
}

.assertion-item {
  background: white;
  border: 1px solid #e9ecef;
  border-radius: 10px;
  padding: 16px;
}

.assertion-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
}

.assertion-name {
  flex: 1;
}

.assertion-config {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.assertion-params {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.assertion-input {
  margin-bottom: 4px;
}

.db-assertion-tip {
  margin: 0 0 8px;
  color: #909399;
  font-size: 12px;
  line-height: 1.6;
}

.no-assertions {
  text-align: center;
  padding: 24px 12px;
  color: #909399;
}

.no-assertions p {
  margin: 0 0 12px;
}
</style>
