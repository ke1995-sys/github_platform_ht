<template>
  <div class="test-data-insert-buttons">
    <el-tooltip :content="t('common.testDataTools.dataFactory')" placement="top">
      <el-button
        size="small"
        :icon="MagicStick"
        class="data-factory-btn"
        @click="$emit('data-factory')"
      />
    </el-tooltip>
    <el-tooltip :content="t('common.testDataTools.variableHelper')" placement="top">
      <el-button
        size="small"
        class="variable-helper-btn"
        @click="$emit('variable-helper')"
      >
        {{ t('common.testDataTools.variableHelperShort') }}
      </el-button>
    </el-tooltip>
  </div>
</template>

<script setup>
import { MagicStick } from '@element-plus/icons-vue'
import { useI18n } from 'vue-i18n'

defineEmits(['data-factory', 'variable-helper'])

const { t } = useI18n()
</script>

<style scoped>
.test-data-insert-buttons {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  margin-left: 6px;
  vertical-align: middle;
}

.data-factory-btn,
.variable-helper-btn {
  padding: 5px 8px;
}
</style>
