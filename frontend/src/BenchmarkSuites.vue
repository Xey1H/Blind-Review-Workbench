<script setup lang="ts">
import {ref,onMounted,computed} from 'vue'
import {useWorkspace} from './useWorkspace'
const {lang,current,projects,taskList,api,action,previewFile,setImportMode,anchorSource,anchorPercent,busy}=useWorkspace()
const suites=ref<Record<string,any>[]>([]),name=ref(''),selected=ref('')
const history=computed(()=>projects.value.filter(row=>row.revealed_at&&!row.assignment&&row.id!==current.value?.id))
const label=(zh:string,en:string)=>lang.value==='en'?en:zh
async function refresh(){suites.value=await api('/suites')}
onMounted(()=>action(refresh))
function save(){action(async()=>{
 const result=await api(`/projects/${current.value!.id}/suites`,{method:'POST',body:JSON.stringify({name:name.value})})
 await refresh();selected.value=result.id;name.value=''
})}
function load(){action(async()=>{
 const rows=await api('/suites/'+selected.value)
 setImportMode('generate')
 await previewFile(new File([JSON.stringify(rows)],'benchmark.json'))
})}
</script>
<template>
 <details v-if="current" class="form-panel flow-details panel-card">
  <summary>{{label('本地标准评测集','Benchmark suites')}}<span v-if="suites.length"> · {{suites.length}}</span></summary>
  <p v-if="!taskList.length&&!suites.length&&!history.length" class="muted">{{label('导入题目后可在此保存为本地标准评测集，供后续新模型回归盲评复用。','Import tasks first to save them as a reusable local benchmark suite for future model regressions.')}}</p>
  <div class="button-row" v-if="taskList.length"><input v-model="name" :placeholder="label('题集名称','Suite name')" maxlength="100"/><button class="secondary" :disabled="busy||!name.trim()" @click="save">{{label('仅保存题目与材料','Save cases only')}}</button></div>
  <div class="button-row" v-if="!current.locked&&suites.length"><select v-model="selected" :aria-label="label('本地标准评测集','Benchmark suites')"><option v-for="suite in suites" :key="suite.id" :value="suite.id">{{suite.name}} · {{suite.count}}</option></select><button class="secondary" :disabled="busy||!selected" @click="load">{{label('载入题库','Load cases')}}</button></div>
  <div v-if="!current.locked&&history.length" class="form-grid panel-row"><label :class="{span2:!anchorSource}">{{label('历史锚题 · 同源题目比例','Historical anchors · matched cases %')}}<select v-model="anchorSource"><option value="">—</option><option v-for="source in history" :key="source.id" :value="source.id">{{source.name}}</option></select></label><label v-if="anchorSource">%<input v-model.number="anchorPercent" type="number" min="1" max="100"/></label></div>
 </details>
</template>
