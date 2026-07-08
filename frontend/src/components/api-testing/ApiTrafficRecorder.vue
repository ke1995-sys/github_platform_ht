<template>
  <el-dialog
    v-model="visible"
    width="960px"
    class="recorder-dialog"
    :close-on-click-modal="false"
    @closed="handleClosed"
  >
    <template #header>
      <span class="dialog-title">{{ $t('apiTesting.recorder.title') }}</span>
      <el-popover
        placement="bottom-start"
        :width="400"
        trigger="hover"
        :show-after="200"
      >
        <template #reference>
          <el-icon class="help-icon" :title="$t('apiTesting.recorder.setupGuideTitle')">
            <QuestionFilled />
          </el-icon>
        </template>
        <div class="setup-guide">
          <p class="guide-title">{{ $t('apiTesting.recorder.setupGuideTitle') }}</p>
          <ol class="guide-steps">
            <li v-for="(step, i) in setupSteps" :key="'s'+i">{{ step }}</li>
          </ol>
        </div>
      </el-popover>
    </template>
    <div class="workflow-section">
      <el-alert type="info" :closable="false" show-icon class="workflow-alert">
        {{ $t('apiTesting.recorder.workflowHint') }}
      </el-alert>
      <div class="primary-actions">
        <el-button type="success" :disabled="!canSave" @click="openSaveDialog">
          {{ $t('apiTesting.recorder.confirmSave') }}
        </el-button>
        <el-button type="primary" :disabled="!canAnalyze" :loading="analyzing" @click="analyzeRecording">
          {{ $t('apiTesting.recorder.generateScenario') }}
        </el-button>
        <span v-if="canAnalyze" class="toolbar-scope-tip">
          {{ stagedEventsMap.size ? $t('apiTesting.recorder.stagingScopeTip', { count: stagedEventsMap.size }) : $t('apiTesting.recorder.analyzeScopeTip') }}
        </span>
      </div>
    </div>

    <el-alert
      v-if="isRecording && proxyInfo?.active"
      type="success"
      show-icon
      :closable="false"
      class="proxy-panel"
    >
      <template #title>
        {{ $t('apiTesting.recorder.proxyTitle') }}
      </template>
      <div class="proxy-content">
        <p>{{ $t('apiTesting.recorder.proxyAddress') }}：<code>{{ proxyInfo.address }}</code>
          <el-button link type="primary" @click="copyProxyAddress">{{ $t('apiTesting.recorder.copy') }}</el-button>
        </p>
        <p>{{ $t('apiTesting.recorder.proxyStep2') }}
          <el-button link type="primary" @click="downloadCaCert">{{ $t('apiTesting.recorder.downloadCa') }}</el-button>
          <el-popover
            placement="bottom"
            :width="380"
            trigger="hover"
            :show-after="200"
          >
            <template #reference>
              <el-icon class="help-icon help-icon-inline">
                <QuestionFilled />
              </el-icon>
            </template>
            <div class="setup-guide">
              <p class="guide-title">{{ $t('apiTesting.recorder.caGuideTitle') }}</p>
              <ol class="guide-steps">
                <li v-for="(step, i) in caSteps" :key="'c'+i">{{ step }}</li>
              </ol>
            </div>
          </el-popover>
        </p>
        <p v-if="isHttpsBaseUrl" class="https-ca-warn">{{ $t('apiTesting.recorder.httpsCaRequired') }}</p>
        <p>{{ $t('apiTesting.recorder.proxyStep3') }}</p>
        <p class="pause-hint">{{ $t('apiTesting.recorder.pauseHint') }}</p>
      </div>
    </el-alert>

    <el-alert
      v-else-if="isPaused"
      type="warning"
      show-icon
      :closable="false"
      class="proxy-panel proxy-panel-paused"
    >
      <template #title>
        {{ $t('apiTesting.recorder.proxyTitlePaused') }}
      </template>
      <div class="proxy-content">
        <p>{{ $t('apiTesting.recorder.pauseProxyTip') }}</p>
        <p v-if="proxyInfo?.address">
          {{ $t('apiTesting.recorder.lastProxyAddress') }}：<code>{{ proxyInfo.address }}</code>
        </p>
      </div>
    </el-alert>

    <el-alert
      v-else-if="isRecording && proxyInfo?.error"
      :title="proxyInfo.error"
      type="warning"
      show-icon
      :closable="false"
      style="margin-bottom: 12px"
    />

    <el-form inline class="session-form-compact" label-width="72px">
      <el-form-item :label="$t('apiTesting.recorder.sessionName')">
        <el-input v-model="sessionName" :disabled="isActiveSession" style="width: 160px" />
      </el-form-item>
      <el-form-item :label="$t('apiTesting.recorder.baseUrl')">
        <el-input v-model="baseUrl" placeholder="http://127.0.0.1:8000" :disabled="isActiveSession" style="width: 280px" />
      </el-form-item>
      <el-form-item label=" ">
        <template v-if="isRecording">
          <el-button type="warning" size="small" :loading="pausing" @click="pauseRecording">{{ $t('apiTesting.recorder.pause') }}</el-button>
          <el-button type="danger" size="small" :loading="stopping" @click="finishRecording">{{ $t('apiTesting.recorder.finish') }}</el-button>
        </template>
        <template v-else-if="isPaused">
          <el-button type="primary" size="small" :loading="resuming" @click="resumeRecording">{{ $t('apiTesting.recorder.resume') }}</el-button>
          <el-button type="danger" size="small" :loading="stopping" @click="finishRecording">{{ $t('apiTesting.recorder.finish') }}</el-button>
        </template>
        <template v-else>
          <el-button type="primary" size="small" :loading="starting" @click="startRecording">
            {{ hasFinishedSession ? $t('apiTesting.recorder.newRecording') : $t('apiTesting.recorder.start') }}
          </el-button>
          <el-button size="small" @click="triggerHarUpload">{{ $t('apiTesting.recorder.importHar') }}</el-button>
        </template>
        <span v-if="isRecording" class="recording-hint is-active">
          {{ $t('apiTesting.recorder.recording') }}
          <template v-if="events.length">（{{ events.length }}）</template>
        </span>
        <span v-else-if="isPaused" class="recording-hint paused-hint">
          {{ $t('apiTesting.recorder.paused') }}
        </span>
        <span v-else-if="hasFinishedSession && events.length" class="recording-hint">
          {{ $t('apiTesting.recorder.capturedCount', { count: events.length }) }}
        </span>
        <input ref="harInputRef" type="file" accept=".har,application/json" style="display:none" @change="onHarFileChange" />
      </el-form-item>
    </el-form>

    <el-alert
      v-if="hasFinishedSession && !events.length"
      :title="$t('apiTesting.recorder.noEventsTip')"
      type="warning"
      show-icon
      :closable="false"
      style="margin-bottom: 12px"
    />

    <div v-if="stagedEvents.length" class="staging-panel">
      <div class="staging-header">
        <span class="staging-title">{{ $t('apiTesting.recorder.stagingTitle', { count: stagedEvents.length }) }}</span>
        <span class="staging-tip">{{ $t('apiTesting.recorder.stagingTip') }}</span>
        <el-button link type="danger" @click="clearStaging">{{ $t('apiTesting.recorder.clearStaging') }}</el-button>
      </div>
      <el-table :data="stagedEvents" size="small" max-height="120" row-key="id">
        <el-table-column prop="method" label="Method" width="72">
          <template #default="{ row }">
            <el-tag size="small" :type="methodTagType(row.method)">{{ row.method }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column :label="$t('apiTesting.recorder.eventSummary')" min-width="140" show-overflow-tooltip>
          <template #default="{ row }">
            <span>{{ row.summary || '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column :label="$t('apiTesting.recorder.urlPath')" show-overflow-tooltip min-width="200">
          <template #default="{ row }">{{ formatUrlPath(row.url) }}</template>
        </el-table-column>
        <el-table-column :label="$t('apiTesting.common.operation')" width="56" fixed="right">
          <template #default="{ row }">
            <el-button link type="danger" @click="removeFromStaging(row.id)">{{ $t('apiTesting.recorder.removeFromStaging') }}</el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <div v-if="currentSession && unstagedEvents.length" class="events-panel">
      <div class="events-panel-head">
        <span class="events-panel-title">{{ $t('apiTesting.recorder.capturedListTitle') }}</span>
        <span class="filter-count">{{ $t('apiTesting.recorder.filteredCount', { shown: displayEvents.length, total: unstagedEvents.length }) }}</span>
      </div>

      <div class="filter-bar-primary">
        <div class="search-bar">
          <el-input
            v-model="searchInput"
            :placeholder="$t('apiTesting.recorder.searchPlaceholderAll')"
            clearable
            class="search-bar-input"
            :prefix-icon="Search"
            @keyup.enter="applySearch"
            @clear="resetSearch"
          />
          <el-button type="primary" size="small" @click="applySearch">{{ $t('apiTesting.recorder.searchQuery') }}</el-button>
        </div>
        <el-button link type="primary" @click="showMoreFilters = !showMoreFilters">
          {{ showMoreFilters ? $t('apiTesting.recorder.hideMoreFilters') : $t('apiTesting.recorder.showMoreFilters') }}
        </el-button>
        <el-button type="success" plain size="small" :disabled="!selectedEventIds.length" @click="addSelectedToStaging">
          {{ $t('apiTesting.recorder.addToStaging') }}{{ selectedEventIds.length ? ` (${selectedEventIds.length})` : '' }}
        </el-button>
        <el-button
          type="warning"
          link
          size="small"
          :disabled="clearing || (!unstagedEvents.length && !selectedEventIds.length)"
          :loading="clearing"
          @click="clearEvents"
        >
          {{ selectedEventIds.length ? $t('apiTesting.recorder.deleteSelected') : $t('apiTesting.recorder.clearEvents') }}
        </el-button>
      </div>

      <div v-show="showMoreFilters" class="filter-bar-secondary">
        <el-checkbox v-model="hideOptions">{{ $t('apiTesting.recorder.hideOptions') }}</el-checkbox>
        <el-checkbox v-model="hideNoise">{{ $t('apiTesting.recorder.hideNoise') }}</el-checkbox>
        <el-checkbox v-model="hideInit">{{ $t('apiTesting.recorder.hideInit') }}</el-checkbox>
        <el-checkbox v-model="dedupeUrl">{{ $t('apiTesting.recorder.dedupeUrl') }}</el-checkbox>
        <el-button size="small" :loading="annotatingRule" @click="runAnnotate('rule')">{{ $t('apiTesting.recorder.refreshRuleSummary') }}</el-button>
        <el-button size="small" type="primary" plain :loading="annotatingAi" :disabled="!filteredEvents.length" @click="runAnnotate('ai')">{{ $t('apiTesting.recorder.aiEnrichSummary') }}</el-button>
        <el-button v-if="displayEvents.length" size="small" type="success" plain link @click="addAllDisplayedToStaging">{{ $t('apiTesting.recorder.addAllDisplayedToStaging') }}</el-button>
        <div class="ai-filter-inline">
          <el-input v-model="intentText" :placeholder="$t('apiTesting.recorder.intentPlaceholder')" clearable class="intent-input" @keyup.enter="runAiFilter" />
          <el-button plain size="small" :loading="aiFiltering" :disabled="!filteredEvents.length" @click="runAiFilter">{{ $t('apiTesting.recorder.aiSearch') }}</el-button>
          <el-button v-if="aiFilterActive" link type="info" size="small" @click="clearAiFilter">{{ $t('apiTesting.recorder.clearAiFilter') }}</el-button>
        </div>
      </div>
    </div>
    <el-alert
      v-if="aiFilterSummary"
      :title="aiFilterSummary"
      :type="aiFilterComplete ? 'success' : 'warning'"
      show-icon
      :closable="true"
      style="margin-bottom: 8px"
      @close="aiFilterSummary = ''"
    />
    <div v-if="aiFilterHints.length" class="ai-filter-hints">
      <p v-for="(hint, i) in aiFilterHints" :key="'h'+i" class="hint-line">{{ hint }}</p>
      <div v-if="aiSuggestedQuery" class="suggested-query-row">
        <span class="suggested-label">{{ $t('apiTesting.recorder.suggestedQuery') }}：</span>
        <code class="suggested-text">{{ aiSuggestedQuery }}</code>
        <el-button link type="primary" @click="applySuggestedQuery">{{ $t('apiTesting.recorder.useSuggestedQuery') }}</el-button>
      </div>
    </div>

    <el-table
      v-if="currentSession && unstagedEvents.length"
      ref="eventsTableRef"
      :data="displayEvents"
      size="small"
      max-height="300"
      empty-text="暂无录制事件"
      row-key="id"
      class="events-table"
      @selection-change="onSelectionChange"
    >
      <el-table-column type="selection" width="42" :reserve-selection="true" />
      <el-table-column :label="$t('apiTesting.recorder.eventSummary')" min-width="150" show-overflow-tooltip>
        <template #default="{ row }">
          <div class="summary-cell">
            <el-tag size="small" :type="methodTagType(row.method)" class="method-tag-inline">{{ row.method }}</el-tag>
            <span :class="summaryClass(row)">{{ row.summary || $t('apiTesting.recorder.summaryPending') }}</span>
          </div>
        </template>
      </el-table-column>
      <el-table-column :label="$t('apiTesting.recorder.urlPath')" show-overflow-tooltip min-width="220">
        <template #default="{ row }">
          <span :class="{ 'ai-matched-url': aiMatchedIds.has(row.id), 'staged-url': stagedEventsMap.has(row.id) }">{{ formatUrlPath(row.url) }}</span>
        </template>
      </el-table-column>
      <el-table-column :label="$t('apiTesting.common.operation')" width="56" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openEventDetail(row)">{{ $t('apiTesting.recorder.detail') }}</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-drawer
      v-model="detailVisible"
      :title="$t('apiTesting.recorder.eventDetail')"
      size="520px"
      destroy-on-close
    >
      <template v-if="detailEvent">
        <div class="detail-meta">
          <el-tag :type="methodTagType(detailEvent.method)">{{ detailEvent.method }}</el-tag>
          <el-tag v-if="detailEvent.status_code" type="info">{{ detailEvent.status_code }}</el-tag>
          <span v-if="detailEvent.duration_ms != null" class="detail-duration">
            {{ $t('apiTesting.recorder.duration') }}: {{ detailEvent.duration_ms }}ms
          </span>
        </div>
        <p class="detail-url">{{ detailEvent.url }}</p>
        <p v-if="detailEvent.summary" class="detail-summary">
          <strong>{{ $t('apiTesting.recorder.eventSummary') }}:</strong> {{ detailEvent.summary }}
        </p>
        <el-tabs v-model="detailTab">
          <el-tab-pane :label="$t('apiTesting.recorder.request')" name="request">
            <div class="detail-block">
              <div class="detail-block-head">
                <span>{{ $t('apiTesting.recorder.reqHeaders') }}</span>
                <el-button link type="primary" @click="copyText(formatHeaders(detailEvent.headers))">{{ $t('apiTesting.recorder.copyJson') }}</el-button>
              </div>
              <pre class="detail-pre">{{ formatHeaders(detailEvent.headers) }}</pre>
            </div>
            <div v-if="hasParams(detailEvent.params)" class="detail-block">
              <div class="detail-block-head">
                <span>{{ $t('apiTesting.recorder.reqParams') }}</span>
                <el-button link type="primary" @click="copyText(formatJson(detailEvent.params))">{{ $t('apiTesting.recorder.copyJson') }}</el-button>
              </div>
              <pre class="detail-pre">{{ formatJson(detailEvent.params) }}</pre>
            </div>
            <div class="detail-block">
              <div class="detail-block-head">
                <span>{{ $t('apiTesting.recorder.reqBody') }}</span>
                <el-button link type="primary" @click="copyText(formatBody(detailEvent.body))">{{ $t('apiTesting.recorder.copyJson') }}</el-button>
              </div>
              <pre class="detail-pre">{{ formatBody(detailEvent.body) || $t('apiTesting.recorder.noBody') }}</pre>
            </div>
          </el-tab-pane>
          <el-tab-pane :label="$t('apiTesting.recorder.response')" name="response">
            <div class="detail-block">
              <div class="detail-block-head">
                <span>{{ $t('apiTesting.recorder.respBody') }}</span>
                <el-button link type="primary" @click="copyText(formatResponseBody(detailEvent.response_body))">{{ $t('apiTesting.recorder.copyJson') }}</el-button>
              </div>
              <pre class="detail-pre">{{ formatResponseBody(detailEvent.response_body) || $t('apiTesting.recorder.noBody') }}</pre>
            </div>
          </el-tab-pane>
        </el-tabs>
      </template>
    </el-drawer>

    <el-dialog v-model="showSaveDialog" :title="$t('apiTesting.recorder.saveDialogTitle')" width="760px" append-to-body>
      <el-form label-width="110px">
        <el-form-item :label="$t('apiTesting.recorder.targetCollection')">
          <el-select
            v-model="saveForm.collectionId"
            filterable
            clearable
            :placeholder="$t('apiTesting.recorder.targetCollectionPlaceholder')"
            style="width: 100%"
          >
            <el-option
              v-for="c in collectionOptions"
              :key="c.id"
              :label="c.name"
              :value="c.id"
            />
          </el-select>
          <p class="form-item-hint">{{ $t('apiTesting.recorder.targetCollectionOptional') }}</p>
        </el-form-item>
        <el-form-item :label="$t('apiTesting.recorder.suiteName')">
          <el-input
            v-model="saveForm.scenarioName"
            :placeholder="saveForm.collectionId ? $t('apiTesting.recorder.suiteNamePlaceholderOptional') : $t('apiTesting.recorder.suiteNamePlaceholder')"
            clearable
          />
          <p v-if="saveCollectionOnly" class="form-item-hint">{{ $t('apiTesting.recorder.suiteNameOptionalWhenCollection') }}</p>
        </el-form-item>
        <el-form-item v-if="hasAnalysisSteps" :label="$t('apiTesting.recorder.saveMode')">
          <el-radio-group v-model="saveForm.saveMode">
            <el-radio value="analysis">{{ $t('apiTesting.recorder.saveModeAnalysis') }}</el-radio>
            <el-radio value="recorded">{{ $t('apiTesting.recorder.saveModeRecorded') }}</el-radio>
          </el-radio-group>
        </el-form-item>
      </el-form>
      <el-table v-if="saveForm.saveMode === 'analysis'" :data="saveForm.analysisSteps" size="small" max-height="320">
        <el-table-column width="50">
          <template #default="{ row }">
            <el-checkbox v-model="row.enabled" />
          </template>
        </el-table-column>
        <el-table-column prop="method" label="Method" width="80" />
        <el-table-column prop="url" label="URL" show-overflow-tooltip min-width="160" />
        <el-table-column :label="$t('apiTesting.recorder.requestName')" min-width="140">
          <template #default="{ row }">
            <el-input v-model="row.name" size="small" />
          </template>
        </el-table-column>
        <el-table-column prop="description" :label="$t('apiTesting.recorder.stepDesc')" show-overflow-tooltip min-width="120" />
      </el-table>
      <el-table v-else :data="saveForm.items" size="small" max-height="320">
        <el-table-column width="50">
          <template #default="{ row }">
            <el-checkbox v-model="row.enabled" />
          </template>
        </el-table-column>
        <el-table-column prop="method" label="Method" width="80" />
        <el-table-column prop="url" label="URL" show-overflow-tooltip min-width="180" />
        <el-table-column :label="$t('apiTesting.recorder.requestName')" min-width="160">
          <template #default="{ row }">
            <el-input v-model="row.name" size="small" />
          </template>
        </el-table-column>
      </el-table>
      <template #footer>
        <el-button @click="showSaveDialog = false">{{ $t('apiTesting.common.cancel') }}</el-button>
        <el-button type="primary" :loading="saving" @click="submitSave">{{ $t('apiTesting.common.save') }}</el-button>
      </template>
    </el-dialog>

    <div v-if="analysis" class="analysis-panel">
      <h4>{{ $t('apiTesting.recorder.generateScenarioResult') }}</h4>
      <div v-if="analysis.quality_issues?.length" class="analysis-quality">
        <p class="quality-title">{{ $t('apiTesting.recorder.qualityIssues') }}</p>
        <p v-for="(q, i) in analysis.quality_issues" :key="'q'+i" class="warn-text">⚠ {{ q }}</p>
      </div>
      <div v-if="analysis.dependencies?.length" class="analysis-deps">
        <p class="deps-title">{{ $t('apiTesting.recorder.dependencies') }}</p>
        <p v-for="(d, i) in analysis.dependencies" :key="'d'+i" class="dep-text">🔗 {{ d }}</p>
      </div>
      <div v-if="analysis.warnings?.length">
        <p v-for="(w, i) in analysis.warnings" :key="'w'+i" class="warn-text">⚠ {{ w }}</p>
      </div>
      <div v-if="analysis.suggestions?.length">
        <p v-for="(s, i) in analysis.suggestions" :key="'s'+i" class="tip-text">💡 {{ s }}</p>
      </div>
      <p class="step-count-line">{{ $t('apiTesting.recorder.stepCount', { count: analysis.steps?.length || 0 }) }}</p>
      <el-collapse v-if="analysis.steps?.length" class="analysis-steps-collapse">
        <el-collapse-item
          v-for="(step, idx) in analysis.steps"
          :key="step.event_id || idx"
          :title="`${idx + 1}. ${step.name || step.method + ' ' + step.url}`"
        >
          <div class="step-insight-block">
            <p><strong>URL:</strong> {{ step.url }}</p>
            <p v-if="step.ai_insight?.description"><strong>{{ $t('apiTesting.recorder.stepDesc') }}:</strong> {{ step.ai_insight.description }}</p>
            <div v-if="step.ai_insight?.extractors?.length">
              <p class="insight-label">{{ $t('apiTesting.recorder.extractors') }}</p>
              <p v-for="(ex, ei) in step.ai_insight.extractors" :key="'ex'+ei" class="insight-line">
                {{ ex.name }} ← {{ ex.expression }}
              </p>
            </div>
            <div v-if="step.ai_insight?.uses_variables?.length">
              <p class="insight-label">{{ $t('apiTesting.recorder.usesVariables') }}</p>
              <p class="insight-line">{{ formatVariableRefs(step.ai_insight.uses_variables) }}</p>
            </div>
            <div v-if="step.ai_insight?.bindings_applied?.length">
              <p class="insight-label">{{ $t('apiTesting.recorder.bindingsApplied') }}</p>
              <p v-for="(b, bi) in step.ai_insight.bindings_applied" :key="'ba'+bi" class="insight-line success-line">✓ {{ b }}</p>
            </div>
            <div v-if="step.ai_insight?.upstream_links?.length">
              <p class="insight-label">{{ $t('apiTesting.recorder.upstreamLinks') }}</p>
              <p v-for="(lk, li) in step.ai_insight.upstream_links" :key="'lk'+li" class="insight-line">
                {{ lk.target }} ← {{ lk.variable || lk.from_extractor }} (事件#{{ lk.from_event_id }})
              </p>
            </div>
            <p class="insight-meta">{{ $t('apiTesting.recorder.assertionCount', { count: step.ai_insight?.assertions_count || 0 }) }}</p>
          </div>
        </el-collapse-item>
      </el-collapse>
    </div>
  </el-dialog>
</template>

<script setup>
import { computed, ref, reactive, watch, onBeforeUnmount, nextTick } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { QuestionFilled, Search } from '@element-plus/icons-vue'
import { useI18n } from 'vue-i18n'
import api from '@/utils/api'
import {
  startRecordingSession,
  stopRecordingSession,
  pauseRecordingSession,
  resumeRecordingSession,
  analyzeRecordingSession,
  aiFilterRecordingSession,
  annotateRecordingSession,
  saveRecordingSession,
  importHarToSession,
  getRecordingSession,
  downloadProxyCaCert,
  clearRecordingEvents,
} from '@/api/api-testing'

const props = defineProps({
  modelValue: Boolean,
  projectId: [Number, String],
  collectionId: [Number, String, null],
})
const emit = defineEmits(['update:modelValue', 'saved'])

const { t, tm } = useI18n()
const visible = computed({
  get: () => props.modelValue,
  set: (v) => emit('update:modelValue', v),
})

const sessionName = ref('')
const baseUrl = ref('http://127.0.0.1:8000')
const currentSession = ref(null)
const analysis = ref(null)
const starting = ref(false)
const stopping = ref(false)
const pausing = ref(false)
const resuming = ref(false)
const analyzing = ref(false)
const saving = ref(false)
const harInputRef = ref(null)
const eventsTableRef = ref(null)
const proxyInfo = ref(null)
const clearing = ref(false)
const searchInput = ref('')
const appliedSearchKeyword = ref('')
const hideOptions = ref(true)
const hideNoise = ref(true)
const hideInit = ref(false)
const dedupeUrl = ref(false)
const intentText = ref('')
const aiFiltering = ref(false)
const annotatingRule = ref(false)
const annotatingAi = ref(false)
const aiFilterActive = ref(false)
const aiMatchedIds = ref(new Set())
const aiFilterSummary = ref('')
const aiFilterComplete = ref(true)
const aiFilterHints = ref([])
const aiSuggestedQuery = ref('')
const stagedEventsMap = ref(new Map())
const showMoreFilters = ref(false)
const detailVisible = ref(false)
const detailEvent = ref(null)
const detailTab = ref('request')
const selectedEventIds = ref([])
const showSaveDialog = ref(false)
const collectionOptions = ref([])
const saveForm = reactive({
  collectionId: null,
  scenarioName: '',
  saveMode: 'recorded',
  items: [],
  analysisSteps: [],
})
let pollTimer = null

const NOISE_KEYWORDS = ['imgverificationcode', 'favicon', 'heartbeat', '/ping']

function headersToText(headers) {
  if (!Array.isArray(headers) || !headers.length) return ''
  return headers.map((h) => `${h?.key || ''}:${h?.value || ''}`).join('\n')
}

function bodyToText(body) {
  if (!body || body.type === 'none') return ''
  if (body.type === 'json') {
    try {
      return typeof body.data === 'string' ? body.data : JSON.stringify(body.data)
    } catch (e) {
      return String(body.data ?? '')
    }
  }
  return typeof body.data === 'string' ? body.data : JSON.stringify(body.data ?? '')
}

function paramsToText(params) {
  if (!params || !Object.keys(params).length) return ''
  try {
    return JSON.stringify(params)
  } catch (e) {
    return String(params)
  }
}

function getEventContentText(event) {
  return [
    headersToText(event.headers),
    paramsToText(event.params),
    bodyToText(event.body),
    event.response_body || '',
  ].filter(Boolean).join('\n')
}

function getEventAllText(event) {
  return [
    event.url || '',
    event.summary || '',
    event.method || '',
    String(event.status_code || ''),
    getEventContentText(event),
  ].filter(Boolean).join('\n')
}

function eventMatchesSearch(event, keyword) {
  if (!keyword) return true
  const hay = getEventAllText(event).toLowerCase()
  return hay.includes(keyword.toLowerCase())
}

const applySearch = () => {
  appliedSearchKeyword.value = searchInput.value.trim()
}

const resetSearch = () => {
  searchInput.value = ''
  appliedSearchKeyword.value = ''
}

function formatVariableRefs(vars) {
  return vars.map((v) => `{{${v}}}`).join(', ')
}

const events = computed(() => currentSession.value?.events || [])

const unstagedEvents = computed(() => {
  if (!stagedEventsMap.value.size) return events.value
  return events.value.filter((e) => !stagedEventsMap.value.has(e.id))
})

const filteredEvents = computed(() => {
  let list = [...unstagedEvents.value]
  const kw = appliedSearchKeyword.value
  if (kw) {
    list = list.filter((e) => eventMatchesSearch(e, kw))
  }
  if (hideOptions.value) {
    list = list.filter((e) => e.method !== 'OPTIONS')
  }
  if (hideNoise.value) {
    list = list.filter((e) => {
      const lower = (e.url || '').toLowerCase()
      return !NOISE_KEYWORDS.some((k) => lower.includes(k))
    })
  }
  if (hideInit.value) {
    list = list.filter((e) => {
      const summary = e.summary || ''
      return !summary.includes('初始化') && !summary.includes('进页')
    })
  }
  if (dedupeUrl.value) {
    const seen = new Map()
    list.forEach((e) => {
      const key = `${e.method}:${(e.url || '').split('?')[0]}`
      seen.set(key, e)
    })
    list = Array.from(seen.values()).sort((a, b) => a.order - b.order)
  }
  return list
})

const displayEvents = computed(() => {
  let list = filteredEvents.value
  if (aiFilterActive.value && aiMatchedIds.value.size) {
    list = list.filter((e) => aiMatchedIds.value.has(e.id))
  }
  return list
})

const stagedEvents = computed(() =>
  Array.from(stagedEventsMap.value.values()).sort((a, b) => (a.order || 0) - (b.order || 0))
)

const eventsForAnalyze = computed(() => {
  if (stagedEventsMap.value.size) return stagedEvents.value
  if (aiFilterActive.value && aiMatchedIds.value.size) {
    return events.value.filter((e) => aiMatchedIds.value.has(e.id))
  }
  return filteredEvents.value.length ? filteredEvents.value : events.value
})
const isRecording = computed(() => currentSession.value?.status === 'recording')
const isPaused = computed(() => currentSession.value?.status === 'paused')
const isActiveSession = computed(() => isRecording.value || isPaused.value)
const isHttpsBaseUrl = computed(() => (baseUrl.value || '').trim().toLowerCase().startsWith('https://'))
const setupSteps = computed(() => {
  const steps = tm('apiTesting.recorder.setupSteps')
  return Array.isArray(steps) ? steps : []
})
const caSteps = computed(() => {
  const steps = tm('apiTesting.recorder.caSteps')
  return Array.isArray(steps) ? steps : []
})
const hasFinishedSession = computed(() => {
  const status = currentSession.value?.status
  return !!status && ['stopped', 'analyzed', 'saved'].includes(status)
})
const hasWorkableEvents = computed(() => events.value.length > 0 || stagedEventsMap.value.size > 0)
const canAnalyze = computed(() => hasFinishedSession.value && hasWorkableEvents.value)
const canSave = computed(() => (hasFinishedSession.value || isPaused.value) && hasWorkableEvents.value)
const hasAnalysisSteps = computed(() => (analysis.value?.steps?.length || 0) > 0)
const saveCollectionOnly = computed(
  () => !!saveForm.collectionId && !(saveForm.scenarioName || '').trim()
)

const defaultEventName = (ev) => {
  try {
    const path = new URL(ev.url).pathname.replace(/\/$/, '')
    const seg = path.split('/').filter(Boolean).pop() || 'root'
    return `${ev.method} ${seg}`
  } catch (e) {
    return `${ev.method} request`
  }
}

const formatUrlPath = (url) => {
  if (!url) return '—'
  try {
    const u = new URL(url)
    return u.pathname + u.search
  } catch (e) {
    return url
  }
}

const syncStagedSnapshots = () => {
  if (!stagedEventsMap.value.size || !events.value.length) return
  const liveById = new Map(events.value.map((e) => [e.id, e]))
  const next = new Map(stagedEventsMap.value)
  let changed = false
  for (const [id] of next) {
    const live = liveById.get(id)
    if (live) {
      next.set(id, live)
      changed = true
    }
  }
  if (changed) stagedEventsMap.value = next
}

const restoreTableSelection = async (ids) => {
  if (!ids.length || !eventsTableRef.value) return
  await nextTick()
  displayEvents.value.forEach((row) => {
    eventsTableRef.value.toggleRowSelection(row, ids.includes(row.id))
  })
}

const onSelectionChange = (rows) => {
  selectedEventIds.value = rows.map((r) => r.id)
}

const methodTagType = (method) => {
  const map = { GET: 'success', POST: 'primary', PUT: 'warning', DELETE: 'danger', PATCH: 'info' }
  return map[method] || 'info'
}

const summaryClass = (row) => {
  const text = row.summary || ''
  if (text.includes('初始化') || text.includes('进页')) return 'summary-init'
  return 'summary-text'
}

const runAnnotate = async (mode) => {
  if (!currentSession.value?.id) return
  const loadingRef = mode === 'ai' ? annotatingAi : annotatingRule
  loadingRef.value = true
  try {
    const res = await annotateRecordingSession(currentSession.value.id, {
      mode,
      event_ids: filteredEvents.value.map((e) => e.id),
    })
    if (res.data.session) {
      currentSession.value = res.data.session
    }
    const updated = res.data.updated_count || 0
    if (mode === 'ai' && res.data.missing_count) {
      ElMessage.warning(t('apiTesting.recorder.aiSummaryPartial', { updated, missing: res.data.missing_count }))
    } else {
      ElMessage.success(t('apiTesting.recorder.annotateSuccess', { count: updated }))
    }
  } catch (e) {
    ElMessage.error(e.response?.data?.error || t('apiTesting.recorder.annotateFailed'))
  } finally {
    loadingRef.value = false
  }
}

const hasParams = (params) => params && Object.keys(params).length > 0

const formatJson = (data) => {
  try {
    return JSON.stringify(data, null, 2)
  } catch (e) {
    return String(data ?? '')
  }
}

const formatHeaders = (headers) => {
  if (!Array.isArray(headers) || !headers.length) return '—'
  const obj = {}
  headers.forEach((h) => {
    if (h?.key) obj[h.key] = h.value
  })
  return formatJson(obj)
}

const formatBody = (body) => {
  if (!body || body.type === 'none') return ''
  if (body.type === 'json') return formatJson(body.data)
  return typeof body.data === 'string' ? body.data : formatJson(body.data)
}

const formatResponseBody = (text) => {
  if (!text) return ''
  try {
    return JSON.stringify(JSON.parse(text), null, 2)
  } catch (e) {
    return text
  }
}

const copyText = async (text) => {
  if (!text) return
  try {
    await navigator.clipboard.writeText(text)
    ElMessage.success(t('apiTesting.recorder.copied'))
  } catch (e) {
    ElMessage.error(t('apiTesting.recorder.copyFailed'))
  }
}

const openEventDetail = (row) => {
  detailEvent.value = row
  detailTab.value = 'request'
  detailVisible.value = true
}

const clearEvents = async () => {
  const captureCount = unstagedEvents.value.length
  if (!currentSession.value?.id || (!captureCount && !selectedEventIds.value.length)) return
  const ids = selectedEventIds.value
  const preserveIds = Array.from(stagedEventsMap.value.keys())
  const msg = ids.length
    ? t('apiTesting.recorder.deleteSelectedConfirm', { count: ids.length })
    : t('apiTesting.recorder.clearEventsConfirm')
  try {
    await ElMessageBox.confirm(msg, t('apiTesting.recorder.clearEvents'), { type: 'warning' })
  } catch (e) {
    return
  }
  clearing.value = true
  try {
    const payload = ids.length
      ? { event_ids: ids, preserve_event_ids: preserveIds }
      : { preserve_event_ids: preserveIds }
    const res = await clearRecordingEvents(currentSession.value.id, payload)
    currentSession.value = res.data
    analysis.value = null
    selectedEventIds.value = []
    eventsTableRef.value?.clearSelection()
    syncStagedSnapshots()
    ElMessage.success(t('apiTesting.recorder.clearEventsSuccess'))
  } catch (e) {
    ElMessage.error(e.response?.data?.error || t('apiTesting.recorder.clearEventsFailed'))
  } finally {
    clearing.value = false
  }
}

/** 打开弹窗前清理遗留的进行中/已暂停会话，避免一进来就是录制中 */
const cleanupOrphanActiveSession = async () => {
  try {
    const res = await api.get('/api-testing/recording-sessions/active/')
    if (res.data.active && res.data.session?.id) {
      await stopRecordingSession(res.data.session.id)
    }
  } catch (e) {
    // ignore
  }
}

const resetDialogState = () => {
  currentSession.value = null
  analysis.value = null
  proxyInfo.value = null
  intentText.value = ''
  aiFilterActive.value = false
  aiMatchedIds.value = new Set()
  aiFilterSummary.value = ''
  aiFilterComplete.value = true
  aiFilterHints.value = []
  aiSuggestedQuery.value = ''
  stagedEventsMap.value = new Map()
  stopPolling()
}

const refreshSession = async () => {
  if (!currentSession.value?.id) return
  const prevSelected = [...selectedEventIds.value]
  try {
    const res = await getRecordingSession(currentSession.value.id)
    currentSession.value = res.data
    if (res.data.proxy) {
      proxyInfo.value = res.data.proxy
    }
    if (res.data.analysis_result) {
      analysis.value = res.data.analysis_result
    }
    syncStagedSnapshots()
    await restoreTableSelection(prevSelected)
  } catch (e) {
    // ignore transient poll errors
  }
}

const startPolling = () => {
  stopPolling()
  pollTimer = setInterval(refreshSession, 2000)
}

const stopPolling = () => {
  if (pollTimer) {
    clearInterval(pollTimer)
    pollTimer = null
  }
}

watch(
  () => currentSession.value?.status,
  (status) => {
    if (status === 'recording') {
      startPolling()
    } else {
      stopPolling()
    }
  },
  { immediate: true }
)

watch(visible, async (val) => {
  if (val) {
    if (!sessionName.value) {
      sessionName.value = t('apiTesting.recorder.defaultSessionName')
    }
    await cleanupOrphanActiveSession()
    resetDialogState()
  } else {
    if (currentSession.value?.id && isActiveSession.value) {
      try {
        await stopRecordingSession(currentSession.value.id)
      } catch (e) {
        // ignore
      }
    }
    resetDialogState()
  }
})

onBeforeUnmount(() => {
  stopPolling()
})

const copyProxyAddress = async () => {
  if (!proxyInfo.value?.address) return
  try {
    await navigator.clipboard.writeText(proxyInfo.value.address)
    ElMessage.success(t('apiTesting.recorder.copied'))
  } catch (e) {
    ElMessage.error(t('apiTesting.recorder.copyFailed'))
  }
}

const downloadCaCert = async () => {
  try {
    const res = await downloadProxyCaCert()
    const blob = new Blob([res.data], { type: 'application/x-x509-ca-cert' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = 'TestHub-Recording-CA.crt'
    link.click()
    URL.revokeObjectURL(url)
  } catch (e) {
    ElMessage.error(t('apiTesting.recorder.caDownloadFailed'))
  }
}

const resetUiForNewSession = () => {
  analysis.value = null
  intentText.value = ''
  aiFilterActive.value = false
  aiMatchedIds.value = new Set()
  aiFilterSummary.value = ''
  aiFilterComplete.value = true
  aiFilterHints.value = []
  aiSuggestedQuery.value = ''
  stagedEventsMap.value = new Map()
  selectedEventIds.value = []
  eventsTableRef.value?.clearSelection()
}

const startRecording = async () => {
  if (!props.projectId) {
    ElMessage.warning(t('apiTesting.swaggerImport.messages.selectProject'))
    return
  }
  if (hasFinishedSession.value) {
    resetUiForNewSession()
  }
  starting.value = true
  try {
    const res = await startRecordingSession({
      project: props.projectId,
      name: sessionName.value,
      base_url: baseUrl.value,
      enable_proxy: true,
    })
    currentSession.value = res.data
    proxyInfo.value = res.data.proxy || null
    analysis.value = null
    startPolling()
    if (proxyInfo.value?.active) {
      ElMessage.success(t('apiTesting.recorder.startedWithProxy', { address: proxyInfo.value.address }))
    } else {
      ElMessage.success(t('apiTesting.recorder.started'))
    }
  } catch (e) {
    const msg = e.response?.data?.error
      || e.response?.data?.detail
      || (typeof e.response?.data === 'string' ? e.response.data : null)
      || (e.code === 'ECONNABORTED' ? t('apiTesting.recorder.requestTimeout') : null)
      || e.message
      || t('apiTesting.recorder.startFailed')
    ElMessage.error(msg)
  } finally {
    starting.value = false
  }
}

const pauseRecording = async () => {
  if (!currentSession.value?.id) return
  pausing.value = true
  try {
    const res = await pauseRecordingSession(currentSession.value.id)
    currentSession.value = res.data
    proxyInfo.value = res.data.proxy || null
    stopPolling()
    ElMessage.success(t('apiTesting.recorder.pauseSuccess'))
  } catch (e) {
    ElMessage.error(e.response?.data?.error || t('apiTesting.recorder.pauseFailed'))
  } finally {
    pausing.value = false
  }
}

const resumeRecording = async () => {
  if (!currentSession.value?.id) return
  resuming.value = true
  try {
    const res = await resumeRecordingSession(currentSession.value.id)
    currentSession.value = res.data
    proxyInfo.value = res.data.proxy || null
    startPolling()
    const address = proxyInfo.value?.address
    if (address) {
      ElMessage.success(t('apiTesting.recorder.resumeSuccessWithProxy', { address }))
    } else {
      ElMessage.success(t('apiTesting.recorder.resumeSuccess'))
    }
  } catch (e) {
    ElMessage.error(e.response?.data?.error || t('apiTesting.recorder.resumeFailed'))
  } finally {
    resuming.value = false
  }
}

const finishRecording = async () => {
  if (!currentSession.value?.id) return
  stopping.value = true
  try {
    const res = await stopRecordingSession(currentSession.value.id)
    currentSession.value = res.data
    proxyInfo.value = null
    stopPolling()
    ElMessage.success(t('apiTesting.recorder.stopped'))
  } catch (e) {
    ElMessage.error(e.response?.data?.error || t('apiTesting.recorder.stopFailed'))
  } finally {
    stopping.value = false
  }
}

const loadCollections = async () => {
  if (!props.projectId) return
  const res = await api.get('/api-testing/collections/', { params: { project: props.projectId, page_size: 500 } })
  collectionOptions.value = res.data.results || res.data || []
}

const lastCollectionStorageKey = () => `api_recorder_last_collection_${props.projectId}`

const resolveDefaultCollectionId = () => {
  const lastRaw = localStorage.getItem(lastCollectionStorageKey())
  const lastId = lastRaw ? Number(lastRaw) : null
  if (lastId && collectionOptions.value.some((c) => c.id === lastId)) {
    return lastId
  }
  if (props.collectionId) {
    const fromProps = Number(props.collectionId)
    if (collectionOptions.value.some((c) => c.id === fromProps)) {
      return fromProps
    }
  }
  return null
}

const openSaveDialog = async () => {
  if (!currentSession.value?.id || !hasWorkableEvents.value) return
  await loadCollections()
  saveForm.collectionId = resolveDefaultCollectionId()
  saveForm.scenarioName = `${sessionName.value}-场景`
  const source = eventsForAnalyze.value.length ? eventsForAnalyze.value : events.value
  saveForm.items = source.map((ev) => ({
    event_id: ev.id,
    method: ev.method,
    url: ev.url,
    name: defaultEventName(ev),
    enabled: true,
  }))
  if (hasAnalysisSteps.value) {
    saveForm.saveMode = 'analysis'
    saveForm.analysisSteps = (analysis.value.steps || []).map((step) => ({
      ...step,
      name: step.name || step.url || '',
      enabled: true,
    }))
  } else {
    saveForm.saveMode = 'recorded'
    saveForm.analysisSteps = []
  }
  showSaveDialog.value = true
}

const submitSave = async () => {
  if (!currentSession.value?.id) return
  const scenarioName = (saveForm.scenarioName || '').trim()
  const payload = {
    scenario_name: scenarioName,
  }
  if (saveForm.collectionId) {
    payload.collection_id = saveForm.collectionId
  }
  if (saveForm.saveMode === 'analysis') {
    const enabledSteps = saveForm.analysisSteps.filter((s) => s.enabled)
    if (!enabledSteps.length) {
      ElMessage.warning(t('apiTesting.recorder.saveNoAnalysisSelection'))
      return
    }
    payload.steps = enabledSteps
  } else {
    const enabledItems = saveForm.items.filter((i) => i.enabled)
    if (!enabledItems.length) {
      ElMessage.warning(t('apiTesting.recorder.saveNoSelection'))
      return
    }
    payload.items = enabledItems.map(({ event_id, name, enabled }) => ({ event_id, name, enabled }))
  }
  saving.value = true
  try {
    const res = await saveRecordingSession(currentSession.value.id, payload)
    const savedCollectionId = res.data?.collection_id || saveForm.collectionId
    if (savedCollectionId) {
      localStorage.setItem(lastCollectionStorageKey(), String(savedCollectionId))
    }
    ElMessage.success(t('apiTesting.recorder.saveSuccess'))
    showSaveDialog.value = false
    emit('saved', res.data)
    visible.value = false
  } catch (e) {
    if (e.response?.status === 409) {
      const conflicts = e.response?.data?.conflicts || []
      const names = conflicts.map((c) => c.name).filter(Boolean).join('、')
      ElMessage.warning(
        names
          ? t('apiTesting.recorder.saveNameConflict', { names })
          : (e.response?.data?.error || t('apiTesting.recorder.saveFailed'))
      )
      return
    }
    ElMessage.error(e.response?.data?.error || t('apiTesting.recorder.saveFailed'))
  } finally {
    saving.value = false
  }
}

const clearAiFilter = () => {
  aiFilterActive.value = false
  aiMatchedIds.value = new Set()
  aiFilterSummary.value = ''
  aiFilterComplete.value = true
  aiFilterHints.value = []
  aiSuggestedQuery.value = ''
  eventsTableRef.value?.clearSelection()
}

const applySuggestedQuery = () => {
  if (aiSuggestedQuery.value) {
    intentText.value = aiSuggestedQuery.value
  }
}

const mergeIntoStaging = (ids) => {
  if (!ids.length) return 0
  const byId = new Map(events.value.map((e) => [e.id, e]))
  const next = new Map(stagedEventsMap.value)
  let added = 0
  ids.forEach((id) => {
    const ev = byId.get(id)
    if (ev && !next.has(id)) {
      next.set(id, { ...ev })
      added += 1
    }
  })
  stagedEventsMap.value = next
  return added
}

const addSelectedToStaging = () => {
  if (!selectedEventIds.value.length) {
    ElMessage.warning(t('apiTesting.recorder.stagingSelectFirst'))
    return
  }
  const added = mergeIntoStaging(selectedEventIds.value)
  ElMessage.success(t('apiTesting.recorder.stagingAdded', { added, total: stagedEventsMap.value.size }))
  selectedEventIds.value = []
  eventsTableRef.value?.clearSelection()
}

const addAllDisplayedToStaging = () => {
  const ids = displayEvents.value.map((e) => e.id)
  if (!ids.length) return
  const added = mergeIntoStaging(ids)
  ElMessage.success(t('apiTesting.recorder.stagingAdded', { added, total: stagedEventsMap.value.size }))
}

const removeFromStaging = (id) => {
  const next = new Map(stagedEventsMap.value)
  next.delete(id)
  stagedEventsMap.value = next
}

const clearStaging = () => {
  stagedEventsMap.value = new Map()
}

const runAiFilter = async () => {
  if (!currentSession.value?.id || !filteredEvents.value.length) return
  const intent = intentText.value.trim()
  if (!intent) {
    ElMessage.warning(t('apiTesting.recorder.intentRequired'))
    return
  }
  aiFiltering.value = true
  try {
    const res = await aiFilterRecordingSession(currentSession.value.id, {
      intent,
      event_ids: filteredEvents.value.map((e) => e.id),
    })
    const ids = res.data.matched_event_ids || []
    aiMatchedIds.value = new Set(ids)
    aiFilterActive.value = ids.length > 0
    aiFilterSummary.value = res.data.summary || ''
    aiFilterComplete.value = res.data.complete !== false
    aiFilterHints.value = res.data.hints || []
    aiSuggestedQuery.value = res.data.suggested_query || ''
    if (!ids.length) {
      ElMessage.warning(res.data.summary || t('apiTesting.recorder.aiFilterEmpty'))
      return
    }
    if (!aiFilterComplete.value) {
      ElMessage.warning(t('apiTesting.recorder.aiFilterPartial'))
    } else {
      ElMessage.success(t('apiTesting.recorder.aiFilterSuccess', { count: ids.length }))
    }
    await nextTick()
    eventsTableRef.value?.clearSelection()
    displayEvents.value.forEach((row) => {
      eventsTableRef.value?.toggleRowSelection(row, true)
    })
  } catch (e) {
    const msg = e.response?.data?.error || e.message || t('apiTesting.recorder.aiFilterFailed')
    ElMessage.error(msg.includes('timeout') ? t('apiTesting.recorder.aiFilterTimeout') : msg)
  } finally {
    aiFiltering.value = false
  }
}

const analyzeRecording = async () => {
  if (!currentSession.value?.id) return
  const targetEvents = eventsForAnalyze.value
  if (!targetEvents.length) {
    ElMessage.warning(t('apiTesting.recorder.analyzeNoEvents'))
    return
  }
  analyzing.value = true
  try {
    const res = await analyzeRecordingSession(currentSession.value.id, {
      event_ids: targetEvents.map((e) => e.id),
      intent_description: intentText.value.trim(),
    })
    currentSession.value = res.data
    analysis.value = res.data.analysis || res.data.analysis_result
    const stepCount = analysis.value?.steps?.length || 0
    const warnings = analysis.value?.warnings || []
    if (warnings.length) {
      ElMessage.warning(warnings[0])
    } else if (stepCount) {
      ElMessage.success(t('apiTesting.recorder.analyzeSuccess'))
    } else {
      ElMessage.warning(t('apiTesting.recorder.analyzeEmpty'))
    }
  } catch (e) {
    ElMessage.error(e.response?.data?.error || t('apiTesting.recorder.analyzeFailed'))
  } finally {
    analyzing.value = false
  }
}

const handleClosed = () => {
  stopPolling()
}

const onHarFileChange = async (e) => {
  const file = e.target.files?.[0]
  if (!file) return
  if (!props.projectId) {
    ElMessage.warning(t('apiTesting.swaggerImport.messages.selectProject'))
    return
  }
  const text = await file.text()
  try {
    if (!currentSession.value) {
      const res = await startRecordingSession({
        project: props.projectId,
        name: `${sessionName.value}-HAR`,
        base_url: baseUrl.value,
        enable_proxy: false,
      })
      currentSession.value = res.data
      await stopRecordingSession(res.data.id)
      currentSession.value = { ...res.data, status: 'stopped' }
    }
    const imported = await importHarToSession(currentSession.value.id, { har_content: text, replace: true })
    currentSession.value = imported.data
    ElMessage.success(t('apiTesting.recorder.harImported'))
  } catch (err) {
    ElMessage.error(err.response?.data?.error || t('apiTesting.recorder.harImportFailed'))
  } finally {
    e.target.value = ''
  }
}

const triggerHarUpload = () => harInputRef.value?.click()
</script>

<style scoped>
.dialog-title { vertical-align: middle; }
.help-icon {
  margin-left: 6px;
  vertical-align: middle;
  cursor: help;
  color: #909399;
  font-size: 16px;
}
.help-icon:hover { color: #409eff; }
.help-icon-inline {
  margin-left: 2px;
  font-size: 15px;
}
.setup-guide { line-height: 1.6; font-size: 13px; }
.guide-title { font-weight: 600; margin: 0 0 8px; color: #303133; }
.guide-steps { margin: 0; padding-left: 18px; color: #606266; }
.guide-steps li { margin-bottom: 6px; }
.guide-steps li:last-child { margin-bottom: 0; }
.recorder-toolbar { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.workflow-section { margin-bottom: 12px; }
.workflow-alert { margin-bottom: 10px; }
.primary-actions { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.session-form-compact { margin-bottom: 8px; }
.session-form-compact :deep(.el-form-item) { margin-bottom: 8px; margin-right: 12px; }
.events-panel {
  margin-bottom: 8px;
  padding: 10px 12px;
  background: #f8fafc;
  border: 1px solid #ebeef5;
  border-radius: 8px;
}
.events-panel-head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}
.events-panel-title { font-weight: 600; color: #303133; font-size: 13px; }
.filter-bar-primary,
.filter-bar-secondary {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}
.search-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: 1;
  min-width: 280px;
}
.search-bar-input { flex: 1; min-width: 200px; }
.filter-bar-secondary { margin-top: 8px; padding-top: 8px; border-top: 1px dashed #e4e7ed; }
.ai-filter-inline { display: flex; align-items: center; gap: 6px; flex: 1; min-width: 240px; }
.events-table { margin-bottom: 8px; }
.summary-cell { display: flex; align-items: center; gap: 6px; min-width: 0; }
.method-tag-inline { flex-shrink: 0; }
.summary-search { max-width: 160px; }
.filter-search { width: 180px; }
.summary-text { color: #303133; font-size: 13px; }
.summary-init { color: #909399; font-size: 13px; }
.detail-summary { font-size: 13px; color: #606266; margin: 0 0 12px; line-height: 1.5; }
.recording-hint { margin-left: 12px; color: #909399; font-size: 13px; }
.recording-hint.is-active { color: #f56c6c; }
.paused-hint { color: #e6a23c; }
.proxy-panel { margin-bottom: 12px; }
.proxy-content p { margin: 6px 0; line-height: 1.6; }
.proxy-recommend { color: #409eff; font-weight: 500; }
.proxy-content code { background: #f0f2f5; padding: 2px 6px; border-radius: 4px; }
.https-ca-warn { color: #e6a23c; font-weight: 500; }
.pause-hint { color: #909399; margin-top: 8px; font-size: 13px; }
.proxy-panel-paused { margin-bottom: 12px; }
.analysis-panel { margin-top: 16px; padding: 12px; background: #f8f9fa; border-radius: 8px; }
.deps-title { font-weight: 600; margin: 0 0 6px; color: #409eff; }
.quality-title { font-weight: 600; margin: 0 0 6px; color: #e6a23c; }
.dep-text { color: #606266; margin: 4px 0; font-size: 13px; }
.step-count-line { margin: 10px 0 6px; font-weight: 500; }
.analysis-steps-collapse { margin-top: 8px; border: none; }
.step-insight-block { font-size: 13px; color: #606266; line-height: 1.6; }
.insight-label { font-weight: 600; margin: 8px 0 4px; color: #303133; }
.insight-line { margin: 2px 0; word-break: break-all; }
.success-line { color: #67c23a; }
.insight-meta { margin-top: 8px; color: #909399; font-size: 12px; }
.warn-text { color: #e6a23c; margin: 4px 0; }
.tip-text { color: #409eff; margin: 4px 0; }
.events-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 12px;
  margin-bottom: 8px;
}
.filter-count { color: #909399; font-size: 12px; margin-left: auto; }
.toolbar-scope-tip { color: #909399; font-size: 12px; margin-left: 4px; }
.ai-filter-row {
  display: flex;
  gap: 8px;
  align-items: center;
  margin-bottom: 8px;
}
.intent-input { flex: 1; }
.ai-matched-url { color: #409eff; font-weight: 500; }
.ai-filter-hints {
  margin-bottom: 8px;
  padding: 8px 12px;
  background: #fdf6ec;
  border-radius: 6px;
  font-size: 13px;
  color: #606266;
}
.hint-line { margin: 4px 0; }
.suggested-query-row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-top: 6px; }
.suggested-label { color: #909399; }
.suggested-text { background: #f5f7fa; padding: 2px 6px; border-radius: 4px; }
.staging-panel {
  margin-top: 12px;
  padding: 10px 12px;
  background: #f0f9eb;
  border: 1px solid #e1f3d8;
  border-radius: 8px;
}
.staging-header {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 8px;
}
.staging-title { font-weight: 600; color: #67c23a; font-size: 13px; }
.staging-tip { color: #909399; font-size: 12px; flex: 1; }
.staged-url { color: #67c23a; font-weight: 500; }
.detail-meta { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-bottom: 8px; }
.detail-url { word-break: break-all; font-size: 13px; color: #606266; margin: 0 0 12px; }
.detail-duration { font-size: 12px; color: #909399; }
.detail-block { margin-bottom: 16px; }
.detail-block-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-weight: 600;
  font-size: 13px;
  margin-bottom: 6px;
}
.detail-pre {
  margin: 0;
  padding: 10px;
  background: #f5f7fa;
  border-radius: 6px;
  font-size: 12px;
  line-height: 1.5;
  max-height: 220px;
  overflow: auto;
  white-space: pre-wrap;
  word-break: break-all;
}
.form-item-hint {
  margin: 4px 0 0;
  font-size: 12px;
  color: #909399;
  line-height: 1.4;
}
</style>
