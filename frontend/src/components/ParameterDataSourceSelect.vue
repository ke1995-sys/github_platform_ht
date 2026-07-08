<template>
  <el-select
    v-model="selectedId"
    :placeholder="placeholder"
    clearable
    filterable
    style="width: 100%"
    @change="handleChange"
  >
    <el-option
      v-for="item in options"
      :key="item.id"
      :label="item.name"
      :value="item.id"
    >
      <span>{{ item.name }}</span>
      <span class="option-meta">{{ sourceTypeLabel(item.source_type) }}</span>
    </el-option>
  </el-select>
</template>

<script setup>
import { onMounted, ref, watch } from 'vue'
import { getParameterSources } from '@/api/test-data'

const props = defineProps({
  modelValue: { type: [Number, String, null], default: null },
  placeholder: { type: String, default: '选择参数数据源（可选）' }
})

const emit = defineEmits(['update:modelValue', 'change'])

const options = ref([])
const selectedId = ref(props.modelValue)

watch(() => props.modelValue, (val) => {
  selectedId.value = val
})

const sourceTypeLabel = (type) => {
  const map = { inline_json: 'JSON', csv: 'CSV', sql: 'SQL' }
  return map[type] || type
}

const loadOptions = async () => {
  const res = await getParameterSources({ is_active: 1 })
  options.value = res.data?.results || res.data || []
}

const handleChange = (val) => {
  emit('update:modelValue', val)
  emit('change', val)
}

onMounted(loadOptions)
</script>

<style scoped>
.option-meta {
  float: right;
  color: #909399;
  font-size: 12px;
}
</style>
