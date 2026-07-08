<template>
  <el-dialog
    v-model="visible"
    :title="dialogTitle"
    width="920px"
    top="8vh"
    append-to-body
    destroy-on-close
    class="variable-helper-dialog"
    :close-on-click-modal="false"
    :close-on-press-escape="false"
  >
    <div v-if="loading" class="variable-helper-loading">
      {{ t('common.testDataTools.loading') }}
    </div>
    <div v-else-if="categories.length === 0" class="variable-helper-empty">
      {{ t('common.testDataTools.noFunctions') }}
    </div>
    <el-tabs v-else tab-position="left" class="variable-helper-tabs">
      <el-tab-pane
        v-for="(category, index) in categories"
        :key="index"
        :label="category.label"
      >
        <div class="variable-helper-scroll">
          <el-table
            :data="category.variables"
            style="width: 100%"
            highlight-current-row
            @row-click="handleRowClick"
          >
            <el-table-column
              prop="name"
              :label="t('common.testDataTools.functionName')"
              width="140"
              show-overflow-tooltip
            >
              <template #default="{ row }">
                <el-tag size="small" :type="rowTagType(row)">{{ row.name }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column
              prop="desc"
              :label="t('common.testDataTools.description')"
              min-width="160"
              show-overflow-tooltip
            />
            <el-table-column
              prop="syntax"
              :label="t('common.testDataTools.syntax')"
              min-width="180"
              show-overflow-tooltip
            />
            <el-table-column
              prop="example"
              :label="t('common.testDataTools.example')"
              min-width="200"
              show-overflow-tooltip
            />
            <el-table-column
              :label="t('common.testDataTools.operation')"
              width="80"
              fixed="right"
            >
              <template #default>
                <el-button link type="primary" size="small">
                  {{ t('common.testDataTools.insert') }}
                </el-button>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </el-tab-pane>
    </el-tabs>
  </el-dialog>
</template>

<script setup>
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  categories: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
  title: { type: String, default: '' }
})

const emit = defineEmits(['update:modelValue', 'select'])

const { t } = useI18n()

const visible = computed({
  get: () => props.modelValue,
  set: (val) => emit('update:modelValue', val)
})

const dialogTitle = computed(() => props.title || t('common.testDataTools.variableHelperTitle'))

const handleRowClick = (row) => {
  emit('select', row)
}

const rowTagType = (row) => {
  if (row.kind === 'param') return 'success'
  if (row.kind === 'env') return 'warning'
  return 'info'
}
</script>

<style scoped>
.variable-helper-tabs {
  height: 450px;
}

.variable-helper-scroll {
  height: 450px;
  overflow-y: auto;
  padding: 10px;
}

.variable-helper-loading,
.variable-helper-empty {
  padding: 24px;
  text-align: center;
  color: #909399;
}
</style>
