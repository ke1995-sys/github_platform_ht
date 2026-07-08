<template>
  <DataFactorySelector
    v-model="showDataFactorySelector"
    @select="handleDataFactorySelect"
  />
  <VariableHelperDialog
    v-model="showVariableHelper"
    :categories="variableCategories"
    :loading="loading"
    @select="handleVariableSelect"
  />
</template>

<script setup>
import DataFactorySelector from '@/components/DataFactorySelector.vue'
import VariableHelperDialog from '@/components/VariableHelperDialog.vue'
import { useTestDataInsert } from '@/composables/useTestDataInsert'

const props = defineProps({
  environmentVariables: { type: Object, default: () => ({}) },
  onParameterSourceBind: { type: Function, default: null },
})

const {
  showDataFactorySelector,
  showVariableHelper,
  variableCategories,
  loading,
  openDataFactory,
  openVariableHelper,
  handleDataFactorySelect,
  handleVariableSelect,
  targetFromField,
  targetFromNestedField,
  bindTarget,
  refreshVariableCategories,
  setEnvironmentVariables,
  setParameterSourceBindHandler,
} = useTestDataInsert({
  environmentVariables: () => props.environmentVariables,
  onParameterSourceBind: (sourceId, variable) => {
    props.onParameterSourceBind?.(sourceId, variable)
  },
})

defineExpose({
  openDataFactory,
  openVariableHelper,
  handleDataFactorySelect,
  handleVariableSelect,
  targetFromField,
  targetFromNestedField,
  bindTarget,
  refreshVariableCategories,
  setEnvironmentVariables,
  setParameterSourceBindHandler,
})
</script>
