import http from './http'
import type { PageResult, SearchPost, SearchSoup, SearchUser } from '@/types'

function params(query: string, page: number, pageSize: number, trackEgg: boolean, field = 'all') {
  return { q: query, field, page, page_size: pageSize, track_egg: trackEgg }
}

export const searchApi = {
  users(query: string, page = 1, pageSize = 20, trackEgg = false, field: 'all' | 'uid' | 'nickname' | 'username' = 'all') {
    return http.get<PageResult<SearchUser>>('/search/users', {
      params: params(query, page, pageSize, trackEgg, field),
    })
  },

  posts(query: string, page = 1, pageSize = 20, trackEgg = false) {
    return http.get<PageResult<SearchPost>>('/search/posts', {
      params: params(query, page, pageSize, trackEgg),
    })
  },

  soups(query: string, page = 1, pageSize = 20, trackEgg = false) {
    return http.get<PageResult<SearchSoup>>('/search/turtle-soups', {
      params: params(query, page, pageSize, trackEgg),
    })
  },
}
