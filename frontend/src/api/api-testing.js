import request from '@/utils/api'

// 仪表盘相关API
export function getDashboardStats() {
  return request({
    url: '/api-testing/dashboard/stats/',
    method: 'get'
  })
}

// 获取定时任务列表
export function getScheduledTasks(params) {
  return request({
    url: '/api-testing/scheduled-tasks/',
    method: 'get',
    params
  })
}

// 创建定时任务
export function createScheduledTask(data) {
  return request({
    url: '/api-testing/scheduled-tasks/',
    method: 'post',
    data
  })
}

// 更新定时任务
export function updateScheduledTask(id, data) {
  return request({
    url: `/api-testing/scheduled-tasks/${id}/`,
    method: 'patch',
    data
  })
}

// 删除定时任务
export function deleteScheduledTask(id) {
  return request({
    url: `/api-testing/scheduled-tasks/${id}/`,
    method: 'delete'
  })
}

// 立即执行定时任务
export function runScheduledTask(id) {
  return request({
    url: `/api-testing/scheduled-tasks/${id}/run_now/`,
    method: 'post'
  })
}

// 获取执行日志
export function getExecutionLogs(taskId, params = {}) {
  return request({
    url: `/api-testing/scheduled-tasks/${taskId}/execution_logs/`,
    method: 'get',
    params
  })
}

// 获取测试套件列表
export function getTestSuites(params) {
  return request({
    url: '/api-testing/test-suites/',
    method: 'get',
    params
  })
}

// 获取API请求列表
export function getApiRequests(params) {
  return request({
    url: '/api-testing/requests/',
    method: 'get',
    params
  })
}

// 获取环境列表
export function getEnvironments(params) {
  return request({
    url: '/api-testing/environments/',
    method: 'get',
    params
  })
}

// 获取项目列表
export function getApiProjects(params) {
  return request({
    url: '/api-testing/projects/',
    method: 'get',
    params
  })
}

// 获取集合列表
export function getApiCollections(params) {
  return request({
    url: '/api-testing/collections/',
    method: 'get',
    params
  })
}

// 执行测试套件
export function executeTestSuite(id, data) {
  return request({
    url: `/api-testing/test-suites/${id}/execute/`,
    method: 'post',
    data
  })
}

// 执行API请求
export function executeApiRequest(id, data) {
  return request({
    url: `/api-testing/api-requests/${id}/execute/`,
    method: 'post',
    data
  })
}

// 获取执行结果
export function getExecutionResult(id) {
  return request({
    url: `/api-testing/executions/${id}/`,
    method: 'get'
  })
}

// 获取请求历史
export function getRequestHistory(params) {
  return request({
    url: '/api-testing/histories/',
    method: 'get',
    params
  })
}

// 删除请求历史
export function deleteRequestHistory(id) {
  return request({
    url: `/api-testing/histories/${id}/`,
    method: 'delete'
  })
}

// 批量删除请求历史
export function batchDeleteRequestHistory(ids) {
  return request({
    url: '/api-testing/histories/batch-delete/',
    method: 'post',
    data: { ids }
  })
}

// 批量删除测试执行记录
export function batchDeleteTestExecutions(ids) {
  return request({
    url: '/api-testing/test-executions/batch-delete/',
    method: 'post',
    data: { ids }
  })
}

// 清空请求历史（可选按 HTTP / WEBSOCKET 筛选）
export function clearAllRequestHistory(requestType = '') {
  return request({
    url: '/api-testing/histories/clear-all/',
    method: 'post',
    data: requestType ? { request_type: requestType } : {}
  })
}

// 获取用户列表
export function getUsers(params) {
  return request({
    url: '/api-testing/users/',
    method: 'get',
    params
  })
}
// 获取操作日志
export function getOperationLogs(params) {
  return request({
    url: '/api-testing/operation-logs/',
    method: 'get',
    params
  })
}

// AI 接口生成记录
export function getAIGenerationRecords(params) {
  return request({
    url: '/api-testing/ai-generation-records/',
    method: 'get',
    params
  })
}

export function getAIGenerationRecord(id) {
  return request({
    url: `/api-testing/ai-generation-records/${id}/`,
    method: 'get'
  })
}

export function deleteAIGenerationRecord(id) {
  return request({
    url: `/api-testing/ai-generation-records/${id}/`,
    method: 'delete'
  })
}

export function importSwagger(data) {
  return request({
    url: '/api-testing/ai-generation-records/import_swagger/',
    method: 'post',
    data
  })
}

export function exportCollectionSwagger(collectionId, data = {}) {
  return request({
    url: `/api-testing/collections/${collectionId}/export_swagger/`,
    method: 'post',
    data,
  })
}

export function generateApiDocumentation(payload = {}) {
  return request({
    url: '/api-testing/ai-generation-records/generate_documentation/',
    method: 'post',
    data: {
      request_id: payload.requestId || null,
      collection_id: payload.collectionId || null,
      include_children: !!payload.includeChildren,
    }
  })
}

export function syncAiServiceConfigs() {
  return request({
    url: '/api-testing/ai-service-configs/sync_from_platform/',
    method: 'post'
  })
}

export function generateScenario(data) {
  return request({
    url: '/api-testing/ai-generation-records/generate_scenario/',
    method: 'post',
    data
  })
}

export function generateBuiltinScenario(data) {
  return request({
    url: '/api-testing/ai-generation-records/generate_builtin_scenario/',
    method: 'post',
    data
  })
}

export function batchDeleteApiRequests(ids) {
  return request({
    url: '/api-testing/requests/batch-delete/',
    method: 'post',
    data: { ids },
  })
}

export function batchDeleteApiCollections(ids) {
  return request({
    url: '/api-testing/collections/batch-delete/',
    method: 'post',
    data: { ids },
  })
}

export function startRecordingSession(data) {
  return request({
    url: '/api-testing/recording-sessions/',
    method: 'post',
    data
  })
}

export function getRecordingSession(id) {
  return request({
    url: `/api-testing/recording-sessions/${id}/`,
    method: 'get'
  })
}

export function stopRecordingSession(id) {
  return request({
    url: `/api-testing/recording-sessions/${id}/stop/`,
    method: 'post'
  })
}

export function analyzeRecordingSession(id, data = {}) {
  return request({
    url: `/api-testing/recording-sessions/${id}/analyze/`,
    method: 'post',
    data,
    timeout: 120000,
  })
}

export function aiFilterRecordingSession(id, data) {
  return request({
    url: `/api-testing/recording-sessions/${id}/ai-filter/`,
    method: 'post',
    data,
    timeout: 90000,
  })
}

export function annotateRecordingSession(id, data = {}) {
  return request({
    url: `/api-testing/recording-sessions/${id}/annotate/`,
    method: 'post',
    data,
    timeout: 120000,
  })
}

export function saveRecordingSession(id, data) {
  return request({
    url: `/api-testing/recording-sessions/${id}/confirm_save/`,
    method: 'post',
    data
  })
}

export function importHarToSession(id, data) {
  return request({
    url: `/api-testing/recording-sessions/${id}/import_har/`,
    method: 'post',
    data
  })
}

export function clearRecordingEvents(id, data = {}) {
  return request({
    url: `/api-testing/recording-sessions/${id}/clear_events/`,
    method: 'post',
    data,
  })
}

export function pauseRecordingSession(id) {
  return request({
    url: `/api-testing/recording-sessions/${id}/pause/`,
    method: 'post',
  })
}

export function resumeRecordingSession(id) {
  return request({
    url: `/api-testing/recording-sessions/${id}/resume/`,
    method: 'post',
  })
}

export function downloadProxyCaCert() {
  return request({
    url: '/api-testing/recording-sessions/proxy_ca_cert/',
    method: 'get',
    responseType: 'blob'
  })
}

export function downloadRecordingProxyPac(sessionId) {
  return request({
    url: `/api-testing/recording-sessions/${sessionId}/proxy-pac/`,
    method: 'get',
    responseType: 'blob'
  })
}
