<template>
  <main class="page-shell">
    <div class="page-container max-w-5xl">
      <div v-if="loading" class="rounded-lg bg-white dark:bg-neutral-900 p-8 text-center">加载中…</div>
      <div v-else-if="error" class="rounded-lg bg-red-50 dark:bg-red-900/20 p-8 text-center text-red-600">{{ error }}</div>
      <template v-else-if="soup">
        <article class="surface-card p-5 sm:p-8">
          <div class="flex flex-wrap items-start justify-between gap-4">
            <div class="min-w-0 flex-1">
              <p class="mb-2 break-words text-sm text-blue-500">海龟汤 · <router-link :to="`/profile/${soup.author_uid}`" class="font-medium hover:underline">{{ soup.author.nickname || soup.author.username || '未知作者' }}</router-link></p>
              <div class="flex flex-wrap items-center gap-3">
                <h1 class="break-words text-2xl font-bold sm:text-3xl" :class="soup.is_hall_of_fame ? 'hall-title' : 'text-gray-900 dark:text-white'"><LinkifiedText :text="soup.title" /></h1>
                <span v-if="soup.is_hall_of_fame" class="hall-seal" aria-label="殿堂神汤">神汤</span>
              </div>
              <p v-if="soup.collection" class="mt-2 break-words text-sm text-slate-500">
                来源于
                <router-link class="font-medium text-blue-600 hover:underline" :to="`/collections/${soup.collection.id}`">「{{ soup.collection.name }}」合集</router-link>
              </p>
              <div class="mt-3 flex flex-wrap gap-2">
                <span :class="genreBadgeClass(soup.genre)">流派 · {{ soup.genre }}</span>
                <span :class="soupColorBadgeClass(soup.soup_color)">汤色 · {{ soup.soup_color }}</span>
              </div>
              <div v-if="soup.tags.length" class="mt-3 flex flex-wrap gap-2" aria-label="标签">
                <span
                  v-for="tag in soup.tags"
                  :key="tag.id"
                  class="max-w-full break-all rounded-full bg-blue-100 px-2 py-1 text-xs text-blue-600 dark:bg-blue-900/30 dark:text-blue-400"
                >#{{ tag.name }}</span>
              </div>
            </div>
            <div class="shrink-0 text-right text-sm text-gray-500">
              <div class="text-2xl font-semibold text-amber-500">{{ displayScore.toFixed(1) }} 分</div>
              <div>{{ soup.rating_count }} 人评分</div>
              <button class="mt-2 inline-flex items-center gap-1 text-sm font-medium text-blue-600 hover:text-blue-700" type="button" @click="openRatings"><UserGroupIcon class="h-4 w-4" aria-hidden="true" />查看评分人</button>
            </div>
          </div>

          <section class="mt-8">
            <h2 class="text-lg font-semibold text-gray-900 dark:text-white mb-3">谜面</h2>
            <p v-if="soup.puzzle" class="break-words whitespace-pre-wrap leading-7 text-gray-700 dark:text-gray-300"><LinkifiedText :text="soup.puzzle" /></p>
            <div v-if="soup.puzzle_images.length" class="mt-4 grid gap-4 sm:grid-cols-2">
              <a v-for="(image, index) in soup.puzzle_images" :key="image.id" :href="image.public_url" target="_blank" rel="noopener noreferrer" class="block bg-slate-50 dark:bg-neutral-900">
                <img :src="image.public_url" :alt="`${soup.title} 谜面图片 ${index + 1}`" class="max-h-[32rem] w-full object-contain">
              </a>
            </div>
          </section>

          <dl class="mt-6 grid gap-4 border-y border-slate-200 py-5 dark:border-neutral-800 sm:grid-cols-2">
            <div class="min-w-0">
              <dt class="text-sm font-medium text-slate-500">主要人物</dt>
              <dd class="mt-1 break-words whitespace-pre-wrap text-sm text-slate-800 dark:text-slate-200"><LinkifiedText :text="soup.main_player_count || '未填写'" /></dd>
            </div>
            <div class="min-w-0">
              <dt class="text-sm font-medium text-slate-500">次要人物</dt>
              <dd class="mt-1 break-words whitespace-pre-wrap text-sm text-slate-800 dark:text-slate-200"><LinkifiedText :text="soup.secondary_player_count || '未填写'" /></dd>
            </div>
          </dl>

          <section class="mt-8 rounded-lg border border-dashed border-amber-300 bg-amber-50/60 p-5 dark:border-amber-800 dark:bg-amber-950/30">
            <div class="flex items-center justify-between gap-4">
              <h2 class="text-lg font-semibold text-amber-950 dark:text-amber-100">汤底</h2>
              <button v-if="!revealed" :disabled="revealing" class="rounded-md bg-amber-700 px-4 py-2 text-sm text-white hover:bg-amber-800 disabled:cursor-not-allowed disabled:opacity-60" @click="reveal">
                {{ revealing ? '加载中…' : '揭示汤底' }}
              </button>
            </div>
            <p v-if="revealed && soup.solution" class="mt-3 break-words whitespace-pre-wrap leading-7 text-gray-700 dark:text-gray-300"><LinkifiedText :text="soup.solution" /></p>
            <div v-if="revealed && soup.solution_images.length" class="mt-4 grid gap-4 sm:grid-cols-2">
              <a v-for="(image, index) in soup.solution_images" :key="image.id" :href="image.public_url" target="_blank" rel="noopener noreferrer" class="block bg-white/70 dark:bg-neutral-900">
                <img :src="image.public_url" :alt="`${soup.title} 汤底图片 ${index + 1}`" class="max-h-[32rem] w-full object-contain">
              </a>
            </div>
            <p v-if="!revealed" class="mt-3 text-amber-800 dark:text-amber-200">汤底已隐藏，确认后才会显示。</p>
            <p v-if="revealError" class="mt-3 text-sm text-red-600 dark:text-red-400">{{ revealError }}</p>
          </section>

          <div class="mt-8 flex flex-wrap items-center gap-3 border-t border-gray-100 dark:border-neutral-800 pt-5">
            <div class="w-full min-w-0 sm:max-w-md">
              <div class="flex items-center justify-between gap-3 text-sm">
                <label class="font-medium text-gray-700 dark:text-gray-200" for="rating-slider">评分</label>
                <output class="shrink-0 font-semibold text-amber-600 dark:text-amber-400" for="rating-slider">{{ score.toFixed(1) }} 分</output>
              </div>
              <input
                id="rating-slider"
                v-model.number="score"
                aria-label="评分"
                class="mt-2 h-2 w-full cursor-pointer accent-amber-600 disabled:cursor-not-allowed disabled:opacity-60"
                type="range"
                min="1"
                max="10"
                step="0.5"
                :disabled="ratingSubmitting"
              >
              <div class="mt-1 flex justify-between text-xs text-slate-500" aria-hidden="true">
                <span>1 分</span>
                <span>10 分</span>
              </div>
              <div class="mt-3 flex min-h-9 flex-wrap items-center gap-3">
                <p v-if="hasRating" class="text-sm font-medium text-emerald-700 dark:text-emerald-400">当前评分 {{ soup.my_rating?.toFixed(1) }} 分，可随时调整</p>
                <button class="btn-primary" type="button" :disabled="ratingSubmitting || !ratingChanged" @click="openRatingDialog">{{ hasRating ? '修改评分' : '确认评分' }}</button>
              </div>
            </div>
            <button class="inline-flex min-h-9 items-center gap-1.5 rounded-md px-3 py-2 text-sm" :class="soup.is_liked ? 'bg-red-100 text-red-600' : 'bg-gray-100 text-gray-700 dark:bg-neutral-800 dark:text-gray-200'" @click="toggle('like')"><HeartIcon class="h-4 w-4" aria-hidden="true" />{{ soup.like_count }}</button>
            <button class="inline-flex min-h-9 items-center gap-1.5 rounded-md px-3 py-2 text-sm" :class="soup.is_favorited ? 'bg-amber-100 text-amber-700' : 'bg-gray-100 text-gray-700 dark:bg-neutral-800 dark:text-gray-200'" @click="toggle('favorite')"><BookmarkIcon class="h-4 w-4" aria-hidden="true" />{{ soup.favorite_count }}</button>
            <div class="ml-auto flex items-center gap-4">
              <router-link v-if="soup.can_edit" class="inline-flex min-h-9 items-center gap-1.5 text-sm font-medium text-blue-600 hover:text-blue-700" :to="`/soups/${soup.id}/edit`"><PencilSquareIcon class="h-4 w-4" aria-hidden="true" />修改</router-link>
              <button v-if="soup.can_manage" class="inline-flex min-h-9 items-center gap-1.5 text-sm font-medium text-red-600 hover:text-red-700 disabled:opacity-50" type="button" :disabled="deleting" @click="deleteSoup"><TrashIcon class="h-4 w-4" aria-hidden="true" />{{ deleting ? '删除中…' : '删除' }}</button>
              <button v-if="auth.isAuthenticated && soup.author_uid !== auth.user?.uid" class="inline-flex min-h-9 items-center gap-1.5 text-sm text-gray-500 hover:text-red-600" type="button" @click="reportOpen = true"><FlagIcon class="h-4 w-4" aria-hidden="true" />举报</button>
            </div>
          </div>
        </article>
        <section class="mt-8 rounded-2xl border border-slate-200 bg-white/70 p-4 sm:p-6 dark:border-neutral-800 dark:bg-neutral-900/50">
          <div class="flex flex-wrap items-center justify-between gap-3">
            <h2 class="text-xl font-semibold">讨论 <span class="ml-1 text-sm font-normal text-slate-500">{{ comments.length }}</span></h2>
            <div class="flex rounded-full bg-slate-100 p-0.5 text-xs font-medium dark:bg-neutral-800">
              <button type="button" class="rounded-full px-3 py-1 transition" :class="commentSort === 'latest' ? 'bg-white text-slate-900 shadow-sm dark:bg-neutral-700 dark:text-white' : 'text-slate-500'" @click="commentSort = 'latest'">最新</button>
              <button type="button" class="rounded-full px-3 py-1 transition" :class="commentSort === 'hot' ? 'bg-white text-slate-900 shadow-sm dark:bg-neutral-700 dark:text-white' : 'text-slate-500'" @click="commentSort = 'hot'">最热</button>
            </div>
          </div>

          <div v-if="auth.isAuthenticated" class="mt-4 flex items-start gap-3">
            <img v-if="auth.user?.avatar_url" :src="auth.user.avatar_url" alt="" class="h-9 w-9 shrink-0 rounded-full object-cover">
            <div v-else class="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-blue-500 to-indigo-500 text-sm font-semibold text-white">{{ avatarText(auth.user?.nickname || auth.user?.username) }}</div>
            <div class="min-w-0 flex-1 overflow-hidden rounded-2xl border border-slate-200 bg-slate-50 transition focus-within:border-blue-400 dark:border-neutral-700 dark:bg-neutral-800/60">
              <textarea v-model="commentText" rows="3" maxlength="2000" class="w-full resize-none bg-transparent px-4 pt-3 text-sm leading-6 outline-none placeholder:text-slate-400" placeholder="说点什么… 支持 @用户名 提到对方" aria-label="评论内容" @keydown.ctrl.enter.prevent="submitComment" @keydown.meta.enter.prevent="submitComment"></textarea>
              <div class="flex items-center justify-between gap-3 px-3 pb-2">
                <span class="text-[11px] text-slate-400">{{ commentText.length }}/2000 · Ctrl+Enter 发送</span>
                <button class="btn-primary px-4 py-1.5 text-sm" :disabled="commentSubmitting || !commentText.trim()" @click="submitComment">{{ commentSubmitting ? '发送中…' : '发布' }}</button>
              </div>
            </div>
          </div>
          <div v-else class="mt-4 rounded-2xl border border-dashed border-slate-300 p-4 text-sm text-slate-500 dark:border-neutral-700">
            登录后参与讨论，和作者一起推理。
            <router-link to="/login" class="ml-1 font-medium text-blue-600 hover:underline">去登录</router-link>
          </div>

          <p v-if="commentError" class="mt-3 text-sm text-red-600">{{ commentError }}</p>

          <div v-if="commentsLoading" class="py-10 text-center text-sm text-slate-500">评论加载中…</div>
          <div v-else-if="!comments.length" class="py-10 text-center text-sm text-slate-500">还没有评论，来做第一个推理者吧。</div>
          <div v-else class="mt-5 space-y-5">
            <article v-for="(item, index) in sortedComments" :id="`comment-${item.id}`" :key="item.id" class="flex gap-3">
              <router-link :to="`/profile/${item.author_uid}`" class="shrink-0">
                <img v-if="item.author?.avatar_url" :src="item.author.avatar_url" alt="" class="h-9 w-9 rounded-full object-cover">
                <span v-else class="flex h-9 w-9 items-center justify-center rounded-full bg-gradient-to-br from-slate-500 to-slate-700 text-sm font-semibold text-white">{{ avatarText(item.author?.nickname || item.author?.username) }}</span>
              </router-link>
              <div class="min-w-0 flex-1">
                <div class="flex flex-wrap items-center gap-x-2 gap-y-1">
                  <router-link :to="`/profile/${item.author_uid}`" class="text-sm font-semibold hover:text-blue-600 hover:underline">{{ item.author?.nickname || item.author?.username || `用户 ${item.author_uid}` }}</router-link>
                  <LevelBadge :level="item.author?.level" :band="item.author?.level_band" compact />
                  <span v-if="soup && item.author_uid === soup.author_uid" class="rounded bg-blue-50 px-1.5 py-0.5 text-[10px] font-semibold text-blue-600 dark:bg-blue-950/50 dark:text-blue-300">楼主</span>
                  <span class="text-[11px] text-slate-400">{{ index + 1 }} 楼 · {{ timeAgo(item.created_at) }}</span>
                </div>
                <p class="mt-1.5 break-words whitespace-pre-wrap text-sm leading-6 text-slate-700 dark:text-slate-200"><MentionText :text="item.content" :mentions="item.mentions" /></p>
                <div class="mt-1.5 flex flex-wrap items-center gap-3 text-xs text-slate-500">
                  <button type="button" class="inline-flex items-center gap-1 transition hover:text-rose-500" :class="item.liked ? 'text-rose-500' : ''" :disabled="likingCommentIds.includes(item.id)" @click="toggleLike(item)">
                    <HeartIcon class="h-4 w-4" aria-hidden="true" />{{ item.like_count || 0 }}
                  </button>
                  <button type="button" class="hover:text-blue-600" @click="startReply(item, item)">回复</button>
                  <button v-if="canDeleteComment(item)" type="button" class="inline-flex items-center gap-1 text-red-600 disabled:opacity-50" :disabled="deletingCommentId === item.id" @click="deleteComment(item)"><TrashIcon class="h-3.5 w-3.5" aria-hidden="true" />删除</button>
                  <button v-if="auth.isAuthenticated && item.author_uid !== auth.user?.uid" type="button" class="inline-flex items-center gap-1 hover:text-red-600" @click="commentReportId = item.id"><FlagIcon class="h-3.5 w-3.5" aria-hidden="true" />举报</button>
                </div>

                <div v-if="item.replies?.length" class="mt-3 space-y-3 border-l-2 border-slate-200 pl-3 dark:border-neutral-700">
                  <div v-for="reply in item.replies" :id="`comment-${reply.id}`" :key="reply.id" class="flex gap-2">
                    <img v-if="reply.author?.avatar_url" :src="reply.author.avatar_url" alt="" class="h-6 w-6 shrink-0 rounded-full object-cover">
                    <span v-else class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-slate-300 text-[10px] font-semibold text-slate-700 dark:bg-neutral-700 dark:text-slate-200">{{ avatarText(reply.author?.nickname || reply.author?.username) }}</span>
                    <div class="min-w-0 flex-1">
                      <div class="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs">
                        <router-link :to="`/profile/${reply.author_uid}`" class="font-semibold hover:text-blue-600">{{ reply.author?.nickname || reply.author?.username || `用户 ${reply.author_uid}` }}</router-link>
                        <span class="text-slate-400">回复</span>
                        <router-link :to="`/profile/${item.author_uid}`" class="text-slate-500 hover:text-blue-600">@{{ item.author?.nickname || item.author?.username }}</router-link>
                        <span class="text-slate-400">· {{ timeAgo(reply.created_at) }}</span>
                      </div>
                      <p class="mt-1 break-words whitespace-pre-wrap text-sm leading-6 text-slate-700 dark:text-slate-200"><MentionText :text="reply.content" :mentions="reply.mentions" /></p>
                      <div class="mt-1 flex items-center gap-3 text-xs text-slate-500">
                        <button type="button" class="inline-flex items-center gap-1 hover:text-rose-500" :class="reply.liked ? 'text-rose-500' : ''" :disabled="likingCommentIds.includes(reply.id)" @click="toggleLike(reply)"><HeartIcon class="h-3.5 w-3.5" aria-hidden="true" />{{ reply.like_count || 0 }}</button>
                        <button type="button" class="hover:text-blue-600" @click="startReply(item, reply)">回复</button>
                        <button v-if="canDeleteComment(reply)" type="button" class="text-red-600 disabled:opacity-50" :disabled="deletingCommentId === reply.id" @click="deleteComment(reply)">删除</button>
                        <button v-if="auth.isAuthenticated && reply.author_uid !== auth.user?.uid" type="button" class="hover:text-red-600" @click="commentReportId = reply.id">举报</button>
                      </div>
                    </div>
                  </div>
                </div>

                <div v-if="replyParentId === item.id" class="mt-3 rounded-2xl border border-slate-200 bg-slate-50 p-3 dark:border-neutral-700 dark:bg-neutral-800/60">
                  <textarea v-model="replyText" rows="2" maxlength="2000" class="w-full resize-none bg-transparent text-sm outline-none" placeholder="回复这条评论…" aria-label="回复内容" @keydown.ctrl.enter.prevent="submitReply" @keydown.meta.enter.prevent="submitReply"></textarea>
                  <div class="mt-2 flex justify-end gap-2">
                    <button class="btn-secondary px-3 py-1 text-xs" type="button" :disabled="replySubmitting" @click="cancelReply">取消</button>
                    <button class="btn-primary px-3 py-1 text-xs" type="button" :disabled="replySubmitting || !replyText.trim()" @click="submitReply">{{ replySubmitting ? '发送中…' : '发送' }}</button>
                  </div>
                </div>
              </div>
            </article>
          </div>
        </section>
        <SoupRatingsDialog
          :open="ratingsOpen"
          :soup-id="soup.id"
          :soup-title="soup.title"
          @close="ratingsOpen = false"
        />
        <TransitionRoot appear :show="ratingDialogOpen" as="template">
          <Dialog as="div" class="relative z-[70]" @close="closeRatingDialog">
            <TransitionChild
              as="template"
              enter="duration-150 ease-out"
              enter-from="opacity-0"
              enter-to="opacity-100"
              leave="duration-100 ease-in"
              leave-from="opacity-100"
              leave-to="opacity-0"
            >
              <div class="fixed inset-0 bg-black/45" />
            </TransitionChild>

            <div class="fixed inset-0 overflow-y-auto p-4">
              <div class="flex min-h-full items-center justify-center">
                <TransitionChild
                  as="template"
                  enter="duration-150 ease-out"
                  enter-from="opacity-0 translate-y-2"
                  enter-to="opacity-100 translate-y-0"
                  leave="duration-100 ease-in"
                  leave-from="opacity-100 translate-y-0"
                  leave-to="opacity-0 translate-y-2"
                >
                  <DialogPanel class="w-full max-w-md rounded-md bg-white p-5 shadow-xl dark:bg-neutral-900 sm:p-6">
                    <DialogTitle class="text-lg font-semibold text-slate-900 dark:text-white">{{ hasRating ? '修改评分' : '确认评分' }}</DialogTitle>
                    <p v-if="hasRating" class="mt-3 text-sm leading-6 text-slate-600 dark:text-slate-300">
                      你将评分从 <strong>{{ soup.my_rating?.toFixed(1) }} 分</strong> 修改为 <strong class="text-amber-600 dark:text-amber-400">{{ score.toFixed(1) }} 分</strong>。保存后仍可再次调整。
                    </p>
                    <p v-else class="mt-3 text-sm leading-6 text-slate-600 dark:text-slate-300">
                      你将提交 <strong class="text-amber-600 dark:text-amber-400">{{ score.toFixed(1) }} 分</strong>。保存后仍可按新的感受调整评分。
                    </p>
                    <p v-if="ratingError" class="mt-3 break-words text-sm text-red-600 dark:text-red-400">{{ ratingError }}</p>
                    <div class="mt-6 flex flex-wrap justify-end gap-3">
                      <button class="btn-secondary" type="button" :disabled="ratingSubmitting" @click="closeRatingDialog">取消</button>
                      <button class="btn-primary" type="button" :disabled="ratingSubmitting" @click="submitRating">
                        {{ ratingSubmitting ? '提交中…' : hasRating ? '确认修改' : '确认并提交' }}
                      </button>
                    </div>
                  </DialogPanel>
                </TransitionChild>
              </div>
            </div>
          </Dialog>
        </TransitionRoot>
        <ReportDialog :open="reportOpen" target-type="soup" :target-id="soup.id" @close="reportOpen = false" />
        <ReportDialog v-if="commentReportId" :open="true" target-type="comment" :target-id="commentReportId" @close="commentReportId = null" />
      </template>
    </div>
  </main>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { BookmarkIcon, FlagIcon, HeartIcon, PencilSquareIcon, TrashIcon, UserGroupIcon } from '@heroicons/vue/24/outline'
import { Dialog, DialogPanel, DialogTitle, TransitionChild, TransitionRoot } from '@headlessui/vue'
import { soupApi } from '@/api/soup'
import { formatChinaDateTime } from '@/utils/datetime'
import type { Comment, TurtleSoup } from '@/types'
import ReportDialog from '@/components/ReportDialog.vue'
import SoupRatingsDialog from '@/components/SoupRatingsDialog.vue'
import MentionText from '@/components/MentionText.vue'
import LevelBadge from '@/components/LevelBadge.vue'
import LinkifiedText from '@/components/LinkifiedText.vue'
import { extractApiError } from '@/utils/auth'
import { useAuthStore } from '@/stores/auth'
import { genreBadgeClass, soupColorBadgeClass } from '@/utils/soupMetadata'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const soup = ref<TurtleSoup | null>(null)
const loading = ref(true)
const error = ref('')
const revealed = ref(false)
const revealing = ref(false)
const revealError = ref('')
const score = ref(5)
const ratingDialogOpen = ref(false)
const ratingSubmitting = ref(false)
const ratingError = ref('')
const reportOpen = ref(false)
const comments = ref<Comment[]>([])
const commentsLoading = ref(false)
const commentSubmitting = ref(false)
const commentText = ref('')
const replyText = ref('')
const replyParentId = ref<number | null>(null)
const replySubmitting = ref(false)
const commentError = ref('')
const deleting = ref(false)
const deletingCommentId = ref<number | null>(null)
const commentReportId = ref<number | null>(null)
const ratingsOpen = ref(false)
const displayScore = computed(() => soup.value?.average_score ?? 0)
const hasRating = computed(() => soup.value?.my_rating != null)
const ratingChanged = computed(() => !hasRating.value || score.value !== soup.value?.my_rating)

async function load(revealSolution = false) {
  loading.value = true
  error.value = ''
  try {
    const response = await soupApi.getById(Number(route.params.id), revealSolution)
    soup.value = response.data
    revealed.value = soup.value.solution != null
    score.value = soup.value.my_rating ?? 5
    await loadComments()
  } catch (e: any) {
    error.value = e.response?.data?.detail || '无法加载海龟汤'
  } finally {
    loading.value = false
  }
}
async function reveal() {
  if (!soup.value || revealing.value) return
  revealing.value = true
  revealError.value = ''
  try {
    const response = await soupApi.getById(soup.value.id, true)
    soup.value = response.data
    revealed.value = soup.value.solution != null
    if (!revealed.value) revealError.value = '汤底暂时无法显示'
  } catch (cause: any) {
    revealError.value = cause.response?.data?.detail?.message || cause.response?.data?.detail || '汤底加载失败'
  } finally {
    revealing.value = false
  }
}
function openRatingDialog() {
  if (!ratingChanged.value || ratingSubmitting.value) return
  ratingError.value = ''
  ratingDialogOpen.value = true
}
function closeRatingDialog() {
  if (ratingSubmitting.value) return
  ratingDialogOpen.value = false
  ratingError.value = ''
}
async function submitRating() {
  if (!soup.value || !ratingChanged.value || ratingSubmitting.value || score.value < 1 || score.value > 10 || score.value * 2 % 1 !== 0) return
  ratingSubmitting.value = true
  ratingError.value = ''
  try {
    const response = await soupApi.rate(soup.value.id, score.value)
    soup.value = { ...soup.value, ...response.data }
    score.value = response.data.my_rating
    ratingDialogOpen.value = false
  } catch (cause: any) {
    const detail = cause.response?.data?.detail
    ratingError.value = detail?.message || (typeof detail === 'string' ? detail : '') || '评分提交失败'
  } finally {
    ratingSubmitting.value = false
  }
}
async function toggle(kind: 'like' | 'favorite') {
  if (!soup.value) return
  const active = kind === 'like' ? !!soup.value.is_liked : !!soup.value.is_favorited
  const response = await soupApi.setInteraction(soup.value.id, kind, !active)
  soup.value = { ...soup.value, ...response.data }
}
async function deleteSoup() {
  if (!soup.value?.can_manage || deleting.value) return
  if (!window.confirm(`确定删除海龟汤“${soup.value.title}”吗？删除后将不再公开显示。`)) return
  deleting.value = true
  error.value = ''
  try {
    await soupApi.delete(soup.value.id)
    await router.push('/soups')
  } catch (cause) {
    error.value = extractApiError(cause, '海龟汤删除失败')
  } finally {
    deleting.value = false
  }
}
async function loadComments() {
  if (!soup.value) return
  commentsLoading.value = true
  try {
    comments.value = (await soupApi.listComments(soup.value.id, { page: 1, page_size: 50 })).data.items || []
  } catch {
    comments.value = []
  } finally {
    commentsLoading.value = false
  }
}
function openRatings() {
  if (!soup.value) return
  ratingsOpen.value = true
}
function canDeleteComment(comment: Comment) {
  return Boolean(auth.user && (comment.author_uid === auth.user.uid || auth.isAdmin))
}
async function deleteComment(comment: Comment) {
  if (!soup.value || !canDeleteComment(comment) || !window.confirm('确定删除这条评论吗？')) return
  deletingCommentId.value = comment.id
  commentError.value = ''
  try {
    await soupApi.deleteComment(soup.value.id, comment.id)
    await loadComments()
  } catch (cause) {
    commentError.value = extractApiError(cause, '评论删除失败')
  } finally {
    deletingCommentId.value = null
  }
}
async function submitComment() {
  if (!soup.value || !commentText.value.trim()) return
  commentSubmitting.value = true
  commentError.value = ''
  try {
    await soupApi.createComment(soup.value.id, commentText.value)
    commentText.value = ''
    await loadComments()
  } catch (cause: any) {
    commentError.value = cause.response?.data?.detail?.message || cause.response?.data?.detail || '评论发送失败，请先登录'
  } finally {
    commentSubmitting.value = false
  }
}
function startReply(root: Comment, target: Comment) {
  replyParentId.value = root.id
  const username = target.author?.username
  replyText.value = username ? `@${username} ` : ''
  commentError.value = ''
}
function cancelReply() {
  replyParentId.value = null
  replyText.value = ''
}
async function submitReply() {
  if (!soup.value || !replyParentId.value || !replyText.value.trim()) return
  replySubmitting.value = true
  commentError.value = ''
  try {
    await soupApi.createComment(soup.value.id, replyText.value, replyParentId.value)
    cancelReply()
    await loadComments()
  } catch (cause: any) {
    commentError.value = cause.response?.data?.detail?.message || cause.response?.data?.detail || '回复发送失败，请先登录'
  } finally {
    replySubmitting.value = false
  }
}
const commentSort = ref<'latest' | 'hot'>('latest')
const likingCommentIds = ref<number[]>([])
const sortedComments = computed(() => {
  const list = [...comments.value]
  if (commentSort.value === 'hot') {
    list.sort((a, b) => (b.like_count || 0) - (a.like_count || 0) || +new Date(b.created_at) - +new Date(a.created_at))
  } else {
    list.sort((a, b) => +new Date(b.created_at) - +new Date(a.created_at))
  }
  return list
})
function avatarText(name?: string | null) {
  return (name || '?').trim().slice(0, 1).toUpperCase()
}
function timeAgo(value: string) {
  const diff = Date.now() - new Date(value).getTime()
  if (diff < 60_000) return '刚刚'
  if (diff < 3_600_000) return `${Math.floor(diff / 60_000)} 分钟前`
  if (diff < 86_400_000) return `${Math.floor(diff / 3_600_000)} 小时前`
  if (diff < 7 * 86_400_000) return `${Math.floor(diff / 86_400_000)} 天前`
  return formatChinaDateTime(value)
}
async function toggleLike(comment: Comment) {
  if (!soup.value) return
  if (!auth.isAuthenticated) { commentError.value = '登录后才能点赞'; return }
  if (likingCommentIds.value.includes(comment.id)) return
  likingCommentIds.value.push(comment.id)
  const optimistic = !comment.liked
  const previous = comment.like_count || 0
  comment.liked = optimistic
  comment.like_count = Math.max(0, previous + (optimistic ? 1 : -1))
  try {
    const res = await soupApi.likeComment(soup.value.id, comment.id)
    comment.liked = res.liked
    comment.like_count = res.like_count
  } catch (cause) {
    comment.liked = !optimistic
    comment.like_count = previous
    commentError.value = extractApiError(cause, '点赞失败，请稍后再试')
  } finally {
    likingCommentIds.value = likingCommentIds.value.filter((id) => id !== comment.id)
  }
}
onMounted(() => load())
</script>
