<script setup lang="ts">
const {ui:localize}=useWorkspace()
import {useWorkspace} from './useWorkspace'
import { ref, nextTick } from 'vue'
import { Plus, Pencil, Trash2, ExternalLink, Check, X, ArrowUp, ArrowDown } from 'lucide-vue-next'

export type Bookmark = { id: string; name: string; url: string; description?: string; group?: string }
const props = defineProps<{ modelValue: Bookmark[]; status?: string }>()
const emit = defineEmits<{ 'update:modelValue': [links: Bookmark[]] }>()
const draft = ref<Bookmark | null>(null)
const adding = ref(false)
const error = ref('')
const nameInput = ref<HTMLInputElement | null>(null)
const addButton = ref<HTMLButtonElement | null>(null)
let trigger: HTMLElement | null = null

async function edit(bookmark: Bookmark | null, event: Event) {
  trigger = event.currentTarget as HTMLElement
  adding.value = !bookmark
  draft.value = bookmark ? { ...bookmark } : { id: crypto.randomUUID(), name: '', url: '', description: '', group: '我的书签' }
  error.value = ''
  await nextTick()
  nameInput.value?.focus()
}
async function close() {
  draft.value = null
  error.value = ''
  await nextTick()
  if (trigger?.isConnected) trigger.focus()
}
function save() {
  if (!draft.value) return
  const link = { ...draft.value, name: draft.value.name.trim(), url: draft.value.url.trim() }
  if (!link.name) { error.value = '请输入书签名称'; return }
  try {
    const url = new URL(link.url)
    if (!['http:', 'https:'].includes(url.protocol)) throw new Error()
  } catch { error.value = '请输入以 https:// 或 http:// 开头的有效网址'; return }
  emit('update:modelValue', adding.value ? [...props.modelValue, link] : props.modelValue.map(b => b.id === link.id ? link : b))
  void close()
}
function reorder(index:number,delta:number){const rows=[...props.modelValue];const next=index+delta;if(next<0||next>=rows.length)return;[rows[index],rows[next]]=[rows[next],rows[index]];emit('update:modelValue',rows)}
async function remove(id: string) {
  if (draft.value?.id === id) draft.value = null
  emit('update:modelValue', props.modelValue.filter(b => b.id !== id))
  await nextTick()
  addButton.value?.focus()
}
</script>

<template>
  <div class="project-bookmark-editor">
    <div class="bookmark-editor-actions">
      <span role="status">{{localize(status||'')||localize('{count} 个书签 · 修改后自动保存',{count:modelValue.length})}}</span>
      <button ref="addButton" type="button" @click="edit(null, $event)"><Plus :size="16"/>{{localize('添加书签')}}</button>
    </div>
    <ul v-if="modelValue.length" class="bookmark-editor-list">
      <li v-for="(b,index) in modelValue" :key="b.id" class="bookmark-editor-row">
        <a :href="b.url" target="_blank" rel="noopener noreferrer" :aria-label="localize('打开书签 {name}（新标签页）',{name:localize(b.name)})">
          <strong>{{localize(b.name)}}</strong><span>{{ b.url }}</span>
        </a>
        <div class="bookmark-row-actions"><button type="button" :disabled="index===0" :aria-label="localize('上移书签')" @click="reorder(index,-1)"><ArrowUp :size="16"/></button><button type="button" :disabled="index===modelValue.length-1" :aria-label="localize('下移书签')" @click="reorder(index,1)"><ArrowDown :size="16"/></button>
          <a :href="b.url" target="_blank" rel="noopener noreferrer" :aria-label="localize('跳转 {name}',{name:localize(b.name)})" :title="localize('新标签页打开')"><ExternalLink :size="16"/></a>
          <button type="button" :aria-label="localize('编辑书签 {name}',{name:localize(b.name)})" :title="localize('编辑')" @click="edit(b, $event)"><Pencil :size="16"/></button>
          <button type="button" :aria-label="localize('删除书签 {name}',{name:localize(b.name)})" :title="localize('删除')" @click="remove(b.id)"><Trash2 :size="16"/></button>
        </div>
      </li>
    </ul>
    <p v-else class="bookmark-editor-empty">{{localize('还没有书签，添加后会显示在评审工作台左侧。')}}</p>
    <form v-if="draft" class="bookmark-edit-form bookmark-add-form" @submit.prevent="save" :aria-label="localize(adding ? '添加书签' : '编辑书签')">
      <label>{{localize('名称')}}<input ref="nameInput" v-model="draft.name" required maxlength="200" :placeholder="localize('例如：医学资料库')"/></label>
      <label>{{localize('网址')}}<input v-model="draft.url" type="url" required placeholder="https://"/></label>


      <p v-if="error" role="alert">{{localize(error)}}</p>
      <div><button type="submit"><Check :size="16"/>{{localize(adding ? '保存书签' : '保存修改')}}</button><button type="button" @click="close"><X :size="16"/>{{localize('取消')}}</button></div>
    </form>
  </div>
</template>
