import request from '@/utils/api'

export function getDbConnections(params) {
  return request({ url: '/test-data/db-connections/', method: 'get', params })
}

export function createDbConnection(data) {
  return request({ url: '/test-data/db-connections/', method: 'post', data })
}

export function updateDbConnection(id, data) {
  return request({ url: `/test-data/db-connections/${id}/`, method: 'put', data })
}

export function deleteDbConnection(id) {
  return request({ url: `/test-data/db-connections/${id}/`, method: 'delete' })
}

export function testDbConnection(id) {
  return request({ url: `/test-data/db-connections/${id}/test/`, method: 'post' })
}

export function getParameterSources(params) {
  return request({ url: '/test-data/parameter-sources/', method: 'get', params })
}

export function createParameterSource(data) {
  return request({ url: '/test-data/parameter-sources/', method: 'post', data })
}

export function updateParameterSource(id, data) {
  return request({ url: `/test-data/parameter-sources/${id}/`, method: 'put', data })
}

export function deleteParameterSource(id) {
  return request({ url: `/test-data/parameter-sources/${id}/`, method: 'delete' })
}

export function previewParameterSource(id) {
  return request({ url: `/test-data/parameter-sources/${id}/preview/`, method: 'get' })
}
