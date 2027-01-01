import api from './axios'
import type { PaginatedResponse, Work } from '../types'

export function fetchWorks(params?: Record<string, string | number | boolean>) {
  return api.get<PaginatedResponse<Work>>('/works/', { params })
}

export function fetchWorkDetail(id: string | number) {
  return api.get<Work>(`/works/${id}/`)
}

export interface CatalogueOption {
  id: number
  title: string
  catalogue_type_display: string
}

export function fetchAllCatalogues() {
  return api.get<CatalogueOption[]>('/catalogues/')
}

export interface RoleOption {
  code: string
  noun: string
}

export function fetchRoles() {
  return api.get<RoleOption[]>('/roles/')
}
