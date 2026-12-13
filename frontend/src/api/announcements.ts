import http from './http'
import type { Announcement, PageResult } from '@/types'

export interface AnnouncementInput {
  title: string
  content: string
  priority?: number
  expires_at?: string | null
}

export const announcementsApi = {
  list(params?: { page?: number; page_size?: number }) {
    return http.get<PageResult<Announcement>>('/announcements', { params })
  },
  get(id: number) {
    return http.get<Announcement>(`/announcements/${id}`)
  },
  adminGet(id: number) {
    return http.get<Announcement>(`/admin/announcements/${id}`)
  },
  create(data: AnnouncementInput) {
    return http.post<Announcement>('/admin/announcements', data)
  },
  update(id: number, data: Partial<AnnouncementInput>) {
    return http.put<Announcement>(`/admin/announcements/${id}`, data)
  },
  publish(id: number) {
    return http.post<Announcement>(`/admin/announcements/${id}/publish`)
  },
  withdraw(id: number) {
    return http.post<Announcement>(`/admin/announcements/${id}/withdraw`)
  },
  remove(id: number) {
    return http.delete(`/admin/announcements/${id}`)
  },
}
