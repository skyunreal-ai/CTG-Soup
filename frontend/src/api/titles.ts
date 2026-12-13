import http from './http'
import type { TitleInfo } from '@/types'

export interface TitleOverview {
  equipped: TitleInfo | null
  stats: Record<string, number>
  titles: TitleInfo[]
  coins: number
  points: number
  unclaimed: number
}

export const titlesApi = {
  list: () => http.get<TitleOverview>('/titles'),
  equip: (titleId: string | null) => http.put<{ equipped: TitleInfo | null }>('/titles/equip', { title_id: titleId }),
  claim: (titleId: string) => http.post<{ exp: number; coins: number; points: number; balance: number }>('/titles/claim', { title_id: titleId }),
  claimAll: () => http.post<{ exp: number; coins: number; count: number; points: number; balance: number }>('/titles/claim-all'),
}
