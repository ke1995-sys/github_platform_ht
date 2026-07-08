<template>
  <el-dialog
    v-model="visible"
    :title="dialogTitle"
    width="720px"
    :close-on-click-modal="false"
    @closed="handleClosed"
  >
    <el-form :model="form" :rules="formRules" ref="formRef" label-width="100px">
      <el-form-item :label="t('uiAutomation.ai.caseList.caseName')" prop="name">
        <el-input v-model="form.name" :placeholder="t('uiAutomation.ai.caseNamePlaceholder')" />
      </el-form-item>
      <el-form-item :label="t('uiAutomation.common.description')" prop="description">
        <el-input v-model="form.description" type="textarea" :placeholder="t('uiAutomation.ai.caseDescPlaceholder')" />
      </el-form-item>
      <el-form-item prop="task_description">
        <template #label>
          <span>{{ t('uiAutomation.ai.caseList.taskDescription') }}</span>
          <el-tooltip placement="top" :show-after="200">
            <template #content>
              <div class="tip-block">{{ t('uiAutomation.ai.caseList.taskDescriptionTooltip') }}</div>
            </template>
            <el-icon class="help-icon"><QuestionFilled /></el-icon>
          </el-tooltip>
        </template>
        <div class="task-editor">
          <el-input
            v-model="form.task_description"
            type="textarea"
            :rows="8"
            :placeholder="t('uiAutomation.ai.caseList.taskDescriptionHint')"
            @blur="syncDeclaredVariables"
          />
          <div class="editor-actions">
            <TestDataInsertButtons
              @data-factory="openTaskDataFactory"
              @variable-helper="openTaskVariableHelper"
            />
          </div>
        </div>
      </el-form-item>

      <el-form-item>
        <template #label>
          <span>{{ t('uiAutomation.ai.caseList.outputVariables') }}</span>
          <el-tooltip placement="top" :show-after="200">
            <template #content>
              <div class="tip-block">{{ t('uiAutomation.ai.caseList.outputVariablesHelp') }}</div>
            </template>
            <el-icon class="help-icon"><QuestionFilled /></el-icon>
          </el-tooltip>
        </template>
        <div class="output-vars">
          <el-button size="small" type="primary" plain @click="addOutputVariable">
            <el-icon><Plus /></el-icon>
            {{ t('uiAutomation.ai.caseList.addOutputVariable') }}
          </el-button>

          <el-table
            v-if="form.output_variables.length"
            :data="form.output_variables"
            size="small"
            class="var-table"
          >
            <el-table-column min-width="110">
              <template #header>
                <span>{{ t('uiAutomation.ai.caseList.variableName') }}</span>
                <el-tooltip :content="t('uiAutomation.ai.caseList.variableNameTip')" placement="top">
                  <el-icon class="help-icon"><QuestionFilled /></el-icon>
                </el-tooltip>
              </template>
              <template #default="{ row }">
                <el-input v-model="row.name" size="small" :placeholder="t('uiAutomation.ai.caseList.variableNamePlaceholder')" />
              </template>
            </el-table-column>
            <el-table-column width="130">
              <template #header>
                <span>{{ t('uiAutomation.ai.caseList.extractSource') }}</span>
                <el-tooltip placement="top" :show-after="200">
                  <template #content>
                    <div class="tip-block">
                      <div v-for="item in outputSourceOptions" :key="item.value" class="tip-item">
                        <b>{{ item.label }}</b>：{{ item.tip }}
                      </div>
                    </div>
                  </template>
                  <el-icon class="help-icon"><QuestionFilled /></el-icon>
                </el-tooltip>
              </template>
              <template #default="{ row }">
                <el-select v-model="row.source" size="small">
                  <el-option
                    v-for="item in outputSourceOptions"
                    :key="item.value"
                    :value="item.value"
                    :label="item.label"
                  />
                </el-select>
              </template>
            </el-table-column>
            <el-table-column min-width="140">
              <template #header>
                <span>{{ t('uiAutomation.ai.caseList.extractRule') }}</span>
                <el-tooltip :content="t('uiAutomation.ai.caseList.extractRuleTip')" placement="top">
                  <el-icon class="help-icon"><QuestionFilled /></el-icon>
                </el-tooltip>
              </template>
              <template #default="{ row }">
                <el-input
                  v-if="row.source === 'regex'"
                  v-model="row.expression"
                  size="small"
                  :placeholder="t('uiAutomation.ai.caseList.regexPlaceholder')"
                />
                <el-input
                  v-else-if="row.source === 'keyword'"
                  v-model="row.keyword"
                  size="small"
                  :placeholder="t('uiAutomation.ai.caseList.keywordPlaceholder')"
                />
                <span v-else class="muted-text">—</span>
              </template>
            </el-table-column>
            <el-table-column :label="t('uiAutomation.common.operation')" width="64">
              <template #default="{ $index }">
                <el-button type="danger" link @click="removeOutputVariable($index)">
                  {{ t('uiAutomation.common.delete') }}
                </el-button>
              </template>
            </el-table-column>
          </el-table>

          <div v-if="referenceVariables.length" class="ref-vars">
            <span class="ref-label">{{ t('uiAutomation.ai.caseList.referenceVariables') }}：</span>
            <el-tag
              v-for="item in referenceVariables"
              :key="item"
              size="small"
              class="ref-tag"
              @click="insertVariableRef(item)"
            >
              {{ item }}
            </el-tag>
          </div>
        </div>
      </el-form-item>
    </el-form>

    <template #footer>
      <el-button @click="visible = false">{{ t('uiAutomation.common.cancel') }}</el-button>
      <el-button type="primary" @click="handleSubmit" :loading="saving">{{ t('uiAutomation.common.save') }}</el-button>
    </template>

    <TestDataToolsHost ref="testDataToolsRef" />
  </el-dialog>
</template>

<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { Plus, QuestionFilled } from '@element-plus/icons-vue'
import TestDataInsertButtons from '@/components/TestDataInsertButtons.vue'
import TestDataToolsHost from '@/components/TestDataToolsHost.vue'
import { parseDeclaredVariableNames } from '@/utils/variableFunctions'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  mode: { type: String, default: 'create' },
  initialData: { type: Object, default: () => ({}) },
  saving: { type: Boolean, default: false },
  suiteVariableNames: { type: Array, default: () => [] }
})

const emit = defineEmits(['update:modelValue', 'submit'])

const { t } = useI18n()
const formRef = ref(null)
const testDataToolsRef = ref(null)

const visible = computed({
  get: () => props.modelValue,
  set: (val) => emit('update:modelValue', val)
})

const dialogTitle = computed(() =>
  props.mode === 'create'
    ? t('uiAutomation.ai.caseList.createCase')
    : t('uiAutomation.ai.caseList.editCase')
)

const defaultForm = () => ({
  name: '',
  description: '',
  task_description: '',
  output_variables: []
})

const form = reactive(defaultForm())

const formRules = computed(() => ({
  name: [{ required: true, message: t('uiAutomation.ai.rules.nameRequired'), trigger: 'blur' }],
  task_description: [{ required: true, message: t('uiAutomation.ai.caseList.rules.taskDescriptionRequired'), trigger: 'blur' }]
}))

const outputSourceOptions = computed(() => [
  {
    value: 'inline_save',
    label: t('uiAutomation.ai.caseList.sourceInlineSave'),
    tip: t('uiAutomation.ai.caseList.sourceInlineSaveTip')
  },
  {
    value: 'keyword',
    label: t('uiAutomation.ai.caseList.sourceKeyword'),
    tip: t('uiAutomation.ai.caseList.sourceKeywordTip')
  },
  {
    value: 'regex',
    label: t('uiAutomation.ai.caseList.sourceRegex'),
    tip: t('uiAutomation.ai.caseList.sourceRegexTip')
  },
  {
    value: 'last_step',
    label: t('uiAutomation.ai.caseList.sourceLastStep'),
    tip: t('uiAutomation.ai.caseList.sourceLastStepTip')
  }
])

const referenceVariables = computed(() => {
  const names = new Set([
    ...props.suiteVariableNames,
    ...form.output_variables.map(item => item.name?.trim()).filter(Boolean)
  ])
  return Array.from(names).map(name => `{{${name}}}`)
})

const syncDeclaredVariables = () => {
  const declared = parseDeclaredVariableNames(form.task_description)
  declared.forEach((name) => {
    const exists = form.output_variables.some(item => item.name?.trim() === name)
    if (!exists) {
      form.output_variables.push({ name, source: 'inline_save', enabled: true })
    }
  })
}

watch(
  () => props.modelValue,
  (val) => {
    if (val) {
      Object.assign(form, defaultForm(), {
        name: props.initialData.name || '',
        description: props.initialData.description || '',
        task_description: props.initialData.task_description || '',
        output_variables: JSON.parse(JSON.stringify(props.initialData.output_variables || []))
      })
      syncDeclaredVariables()
    }
  }
)

watch(
  () => form.task_description,
  () => syncDeclaredVariables()
)

const taskDescriptionTarget = () => ({
  getValue: () => form.task_description || '',
  setValue: (value) => { form.task_description = value },
  mode: 'append'
})

const openTaskDataFactory = () => {
  testDataToolsRef.value?.openDataFactory(taskDescriptionTarget())
}

const openTaskVariableHelper = () => {
  testDataToolsRef.value?.openVariableHelper(taskDescriptionTarget())
}

const insertVariableRef = (refText) => {
  form.task_description = (form.task_description || '') + refText
}

const addOutputVariable = () => {
  form.output_variables.push({ name: '', source: 'inline_save', enabled: true })
}

const removeOutputVariable = (index) => {
  form.output_variables.splice(index, 1)
}

const handleSubmit = async () => {
  if (!formRef.value) return
  syncDeclaredVariables()
  await formRef.value.validate((valid) => {
    if (!valid) return
    emit('submit', {
      name: form.name,
      description: form.description,
      task_description: form.task_description,
      output_variables: form.output_variables.filter(item => item.name?.trim())
    })
  })
}

const handleClosed = () => {
  Object.assign(form, defaultForm())
}
</script>

<style scoped lang="scss">
.task-editor {
  width: 100%;
}

.editor-actions {
  margin-top: 8px;
  display: flex;
  gap: 8px;
}

.output-vars {
  width: 100%;
}

.var-table {
  margin-top: 10px;
}

.help-icon {
  margin-left: 4px;
  font-size: 14px;
  color: #909399;
  vertical-align: middle;
  cursor: help;
}

.ref-vars {
  margin-top: 12px;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.ref-label {
  font-size: 13px;
  color: #606266;
}

.ref-tag {
  cursor: pointer;
}

.muted-text {
  color: #c0c4cc;
  font-size: 12px;
}

.tip-block {
  max-width: 360px;
  line-height: 1.6;
  white-space: pre-wrap;
}

.tip-item + .tip-item {
  margin-top: 8px;
}
</style>
