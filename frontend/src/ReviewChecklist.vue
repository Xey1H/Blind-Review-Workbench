<script setup lang="ts">
const {ui:localize}=useWorkspace()
import {useWorkspace} from './useWorkspace'
import { ref, computed, watch, onBeforeUnmount, nextTick } from 'vue'
import { ArrowRight, Download, RefreshCw, Search, FileSpreadsheet } from 'lucide-vue-next'
type Obj = Record<string, any>
const emit = defineEmits<{locate:[id:string],report:[options:Obj],import:[]}>()
const props = defineProps<{ projectId: string, reviewerOnly:boolean }>()
const data = ref<Obj | null>(null), error = ref(''), loading = ref(false), downloading = ref(false)
const basis = ref('latest'), includeDrafts = ref(false), tab = ref('list'), search = ref(''), reasons = ref(false)
const offset=ref(0)
watch([search,data],()=>offset.value=0)
let controller: AbortController | null = null
let active = true
const query = () => new URLSearchParams({ basis: basis.value, include_drafts: String(includeDrafts.value) })
const rows = computed(() => (data.value?.rows || []).filter((r: Obj) => `${r.sample_id} ${r.response_id} ${r.question}`.toLowerCase().includes(search.value.toLowerCase())))
const number = (v: number | null) => v == null ? '—' : v.toLocaleString('zh-CN', { maximumFractionDigits: 4 })
const ratingLabel=(rating:Obj)=>Array.isArray(rating.value)?rating.label.split('、').map((label:string)=>localize(label)).join(localize('、')):localize(rating.label)
const status = (s: string) => localize(({ completed: '已提交', draft: '草稿', unreviewed: '未评审' }[s] || s))
async function refresh() {
  controller?.abort()
  const request = new AbortController()
  controller = request
  loading.value = true
  try {
    const response = await fetch(`/api/projects/${props.projectId}/checklist?${query()}`, { signal: request.signal, cache: 'no-store' })
    if (!response.ok) throw new Error('读取清单失败，请点击刷新重试')
    const result = await response.json()
    if (active && !request.signal.aborted) { data.value = result; error.value = '' }
  } catch (e: any) { if (active && !request.signal.aborted) error.value = e.message || '读取清单失败' }
  finally { if (controller === request) loading.value = false }
}
async function download() {
  downloading.value = true
  try {
    const response = await fetch(`/api/projects/${props.projectId}/checklist.xlsx?${query()}`, { cache: 'no-store' })
    if (!response.ok) throw new Error('Excel 导出失败，请重试')
    const url = URL.createObjectURL(await response.blob())
    const link = document.createElement('a')
    link.href = url; link.download = 'review_checklist.xlsx'; link.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  } catch (e: any) { if (active) error.value = e.message }
  finally { downloading.value = false }
}
function tabKey(event: KeyboardEvent) {
  if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return
  event.preventDefault()
  tab.value = event.key === 'Home' ? 'list' : event.key === 'End' ? 'stats' : tab.value === 'list' ? 'stats' : 'list'
  void nextTick(() => document.getElementById(`checklist-${tab.value}-tab`)?.focus())
}
watch([() => props.projectId, basis, includeDrafts], () => { data.value = null; void refresh() }, { immediate: true })
onBeforeUnmount(() => { active = false; controller?.abort() })
</script>

<template>
  <section class="review-checklist">
    <div class="checklist-heading">
      <div><h1>{{localize('评审清单')}}</h1></div>
      <button v-if="reviewerOnly" class="primary" :disabled="downloading || !data" @click="download"><Download :size="17"/>{{localize(downloading ? '正在导出…' : '下载清单 Excel')}}</button>
      <button v-else class="primary" :disabled="!data" @click="emit('report',{tab:'checklist',basis,drafts:includeDrafts})">{{localize('报告与成果导出')}}<ArrowRight :size="17"/></button>
    </div>
    <div class="checklist-controls">
      <label>{{localize('评价来源')}}<select v-model="basis"><option value="latest">{{localize('最新人工评价（复核优先）')}}</option><option value="original">{{localize('原始人工评价')}}</option></select></label>
      <label class="checklist-checkbox"><input v-model="includeDrafts" type="checkbox"/>{{localize('统计包含草稿')}}</label>
      <button class="secondary" :disabled="loading" @click="refresh"><RefreshCw :size="16" :class="{ spin: loading }"/>{{localize('刷新')}}</button>
    </div>
    <p v-if="error" class="notice warning" role="alert">{{localize(error)}}{{data ? localize('；下方保留上次成功读取的数据。') : ''}}</p>
    <p v-if="!data && !error" role="status" class="checklist-message">{{localize('正在读取评审清单…')}}</p>
    <template v-if="data">
      <div v-if="data.total" class="checklist-summary"><span>{{localize('任务')}} <strong>{{ data.total }}</strong></span><span>{{localize('已提交')}} <strong>{{ data.completed }}</strong></span><span>{{localize('纳入统计')}} <strong>{{ data.included }}</strong></span><span class="checklist-updated">{{localize('更新于 ')}}{{ new Date(data.generated_at).toLocaleTimeString('zh-CN') }}</span></div>
      <div v-if="data.total" class="checklist-tabs" role="tablist" :aria-label="localize('清单视图')" @keydown="tabKey">
        <button id="checklist-list-tab" role="tab" :tabindex="tab === 'list' ? 0 : -1" :aria-selected="tab === 'list'" aria-controls="checklist-list-panel" @click="tab = 'list'">{{localize('评分清单')}}</button>
        <button id="checklist-stats-tab" role="tab" :tabindex="tab === 'stats' ? 0 : -1" :aria-selected="tab === 'stats'" aria-controls="checklist-stats-panel" @click="tab = 'stats'">{{localize('指标统计')}}</button>
      </div>
      <div v-if="!data.total || tab === 'list'" id="checklist-list-panel" role="tabpanel" aria-labelledby="checklist-list-tab">
        <div v-if="data.total" class="checklist-list-tools"><label class="checklist-search"><Search :size="16"/><input v-model="search" :placeholder="localize('搜索样本、回答编号或问题')" :aria-label="localize('搜索评审清单')"/></label><label class="checklist-checkbox"><input v-model="reasons" type="checkbox"/>{{localize('显示评价理由')}}</label></div>
        <div v-if="rows.length>100" class="button-row"><button :disabled="!offset" @click="offset-=100">←</button>{{offset+1}}–{{Math.min(offset+100,rows.length)}} / {{rows.length}}<button :disabled="offset+100>=rows.length" @click="offset+=100">→</button></div>
        <p v-if="data.total && search.trim()" class="checklist-caption">{{localize('匹配 ')}}{{ rows.length }} / {{ data.total }}{{localize(' 条，统计与导出仍包含全部任务。')}}</p>
        <div v-if="!data.total" class="checklist-empty"><FileSpreadsheet :size="30"/><h2>{{localize('尚无评审任务')}}</h2><button v-if="!reviewerOnly" class="secondary" @click="emit('import')">{{localize('前往导入材料')}}</button></div>
        <p v-else-if="!rows.length" class="checklist-message">{{localize('没有匹配的任务，请调整搜索内容。')}}</p>
        <div v-else class="checklist-table-scroll" tabindex="0" :aria-label="localize('评分清单，可横向滚动')">
          <table class="checklist-table"><caption class="checklist-sr">{{localize('当前项目的人工评分清单')}}</caption><thead><tr><th scope="col">{{localize('样本 / 回答')}}</th><th scope="col">{{localize('状态 / 来源')}}</th><th v-for="m in data.metrics" :key="m.id" scope="col">{{localize(m.name)}}</th></tr></thead><tbody>
            <tr :style="row.harm==='severe'?{background:'var(--tint)',outline:'1px solid var(--accent)'}:{}" v-for="row in rows.slice(offset,offset+100)" :key="row.id"><th scope="row"><button class="text-button" :title="localize('在工作台打开')" @click="emit('locate',row.id)">{{ row.sample_id }} / {{ row.response_id }}</button><strong v-if="row.harm==='severe'">⚠</strong><span v-if="row.flag">{{localize('待复核 ')}}{{ row.flag_reason }}</span><small v-if="row.seconds!=null">{{row.seconds}}{{localize(' 秒')}}</small></th><td>{{ status(row.status) }}<small v-if="row.basis==='复核评价'">{{localize(row.basis)}}</small><small v-if="row.status==='draft' && row.included">{{localize('已纳入统计')}}</small></td><td v-for="m in data.metrics" :key="m.id"><span>{{ratingLabel(row.ratings[m.id])}}</span><p v-if="reasons && row.ratings[m.id].reason" class="checklist-reason">{{ row.ratings[m.id].reason }}</p></td></tr>
          </tbody></table>
        </div>
      </div>
      <div v-else id="checklist-stats-panel" role="tabpanel" aria-labelledby="checklist-stats-tab">
        <div class="checklist-table-scroll" tabindex="0" :aria-label="localize('指标统计，可横向滚动')">
          <table class="checklist-table checklist-stats-table"><caption class="checklist-sr">{{localize('各评价指标的实时描述统计')}}</caption><thead><tr><th scope="col">{{localize('评价指标')}}</th><th scope="col">{{localize('有效评分')}}</th><th scope="col">{{localize('平均数')}}</th><th scope="col">{{localize('中位数')}}</th><th scope="col">{{localize('样本方差')}}</th><th scope="col">{{localize('样本标准差')}}</th><th scope="col">{{localize('最小 / 最大')}}</th><th scope="col">{{localize('未评分 / 不适用 / 无法判断')}}</th><th scope="col">{{localize('选项分布')}}</th></tr></thead><tbody>
            <tr v-for="s in data.statistics" :key="s.id"><th scope="row">{{localize(s.name)}}<small>{{localize(s.numeric ? '数值' : '分类')}}</small></th><td>{{ s.valid }}</td><td>{{ number(s.mean) }}</td><td>{{ number(s.median) }}</td><td>{{ number(s.variance) }}</td><td>{{ number(s.stddev) }}</td><td>{{ number(s.min) }} / {{ number(s.max) }}</td><td>{{ s.missing }} / {{ s.na }} / {{ s.unknown }}</td><td><span v-for="d in s.distribution" :key="d.label" class="checklist-distribution">{{localize(d.label)}}{{localize('：')}}{{ d.count }}{{localize('（')}}{{ number(d.proportion * 100) }}%{{localize('）')}}</span><span v-if="!s.distribution.length">—</span></td></tr>
          </tbody></table>
        </div>
      </div>
    </template>
  </section>
</template>
