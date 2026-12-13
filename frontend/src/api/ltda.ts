import http from './http'

export interface LtdaPageSummary {
  slug: string
  title: string
  section: 'soup' | 'competition'
  excerpt: string
  author: string
  tags: string[]
  rating_stars: number | null
  rating_votes: number
  published: boolean
  source_url: string
  updated_at: string
}

export interface LtdaPageDetail extends LtdaPageSummary {
  html_full: string
  html_reading: string
}

export interface LtdaListResult {
  items: LtdaPageSummary[]
  total: number
  page?: number
  page_size?: number
  disabled?: boolean
  settings?: Record<string, boolean | string>
}

const get = <T>(url: string, config?: object) => http.get<T>(url, config).then((r) => r.data)
const put = <T>(url: string, body?: unknown) => http.put<T>(url, body).then((r) => r.data)
const post = <T>(url: string, body?: unknown, config?: object) => http.post<T>(url, body, config).then((r) => r.data)

export const ltdaApi = {
  pages(params: { section?: string; q?: string; page?: number; page_size?: number }) {
    return get<LtdaListResult>('/ltda/pages', { params })
  },
  page(slug: string) {
    return get<LtdaPageDetail>(`/ltda/pages/${slug}`)
  },
  recommend() {
    return get<{ enabled: boolean; items: LtdaPageSummary[] }>('/ltda/recommend')
  },
  adminOverview() {
    return get<{ settings: Record<string, boolean>; status: Record<string, any>; counts: Record<string, number> }>('/ltda/admin/overview')
  },
  adminPages(params: { section?: string; q?: string; page?: number; page_size?: number }) {
    return get<LtdaListResult>('/ltda/admin/pages', { params })
  },
  setPublish(slug: string, published: boolean) {
    return put<{ ok: boolean }>(`/ltda/admin/pages/${slug}/publish`, { published })
  },
  setSettings(payload: Record<string, boolean>) {
    return put<{ ok: boolean; settings: Record<string, boolean> }>('/ltda/admin/settings', payload)
  },
  sync(full = false) {
    return post<{ ok: boolean; message: string }>('/ltda/admin/sync', null, { params: { full } })
  },
}
