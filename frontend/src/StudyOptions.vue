<script setup lang="ts">
const {ui:localize}=useWorkspace()
import {useWorkspace} from './useWorkspace'
import {ref,computed} from 'vue'
type Row=Record<string,any>
const props=defineProps<{project:Row,defaults:string[],api:(path:string,init?:RequestInit)=>Promise<any>}>()
const emit=defineEmits(['update'])
const path='/projects/'+props.project.id
const terms=ref(Object.entries(props.project.glossary||{}).map(([a,b])=>a+'\t'+b).join('\n'))
const categories=ref((props.project.error_types||props.defaults).join('\n'))
const selected=ref(0),definition=ref(props.project.metrics[0]?.definition||''),reason=ref('')
const metric=computed(()=>props.project.metrics[selected.value])
const message=ref(''),busy=ref(false)
async function load(e:Event){
 const file=(e.target as HTMLInputElement).files?.[0]
 if(!file)return
 if(file.size>512000){message.value='术语表过大，请保留最多 500 行';return}
 terms.value=await file.text()
}
async function save(kind:string){
 busy.value=true;message.value=''
 try{
  if(kind==='wording'){
   const body={id:metric.value.id,definition:definition.value,reason:reason.value}
   await props.api(path+'/wording',{method:'POST',body:JSON.stringify(body)})
   reason.value=''
  }else{
   let patch:Row={}
   if(kind==='terms'){
    const pairs=terms.value.split(/\r?\n/).filter(line=>line.trim()).map(line=>line.split(/[\t,，]/,2).map(s=>s.trim()))
    if(pairs.some(p=>!p[0]||!p[1]))throw Error('每行需填写原文和释义')
    patch.glossary=Object.fromEntries(pairs)
   }else{
    patch.error_types=Array.from(new Set(categories.value.split(/\r?\n/).map((line:string)=>line.trim()).filter(Boolean)))
   }
   await props.api(path,{method:'PATCH',body:JSON.stringify(patch)})
  }
  emit('update',await props.api(path),kind)
  message.value='已保存'
 }catch(e:any){message.value=e.message}
 finally{busy.value=false}
}
</script>
<template>
<section>
 <details><summary>{{localize('医学术语对照表')}}</summary>
  <p>{{localize('每行一个英文术语和中文释义，用制表符或逗号分隔。匹配的词条在工作台中显示，译文保持原样。')}}</p>
  <input type="file" accept=".tsv,.txt,.csv" @change="load"/>
  <textarea :aria-label="localize('术语表')" rows="4" :placeholder="localize('hypertension,高血压')" v-model="terms"/>
  <button class="secondary" :disabled="busy" @click="save('terms')">{{localize('保存术语表')}}</button>
 </details>
 <template v-if="!project.assignment&&!project.revealed_at&&!project.allocation">
  <details><summary>{{localize('错误类型')}}</summary>
   <p>{{localize('每行一种，历史标注保留原分类。')}}</p>
   <textarea rows="5" :aria-label="localize('错误类型')" v-model="categories"/>
   <button class="secondary" :disabled="busy" @click="save('types')">{{localize('保存分类')}}</button>
  </details>
  <details v-if="project.locked&&metric"><summary>{{localize('修订指标定义 · v')}}{{project.version}}</summary>
   <p>{{localize('仅用于文字勘误，不能改变评分口径。已分发后不可修订。')}}</p>
   <select v-model="selected" @change="definition=metric.definition;reason=''" :aria-label="localize('待修订指标')"><option v-for="(item,i) in project.metrics" :value="i">{{localize(item.name)}}</option></select>
   <textarea :aria-label="localize('修订后定义')" v-model="definition" rows="3" maxlength="4000"/>
   <input :placeholder="localize('修订原因')" v-model="reason"/>
   <button class="secondary" :disabled="busy||!reason.trim()||!definition.trim()||definition===metric.definition" @click="save('wording')">{{localize('记录修订')}}</button>
   <p v-for="r in project.wording_history">v{{r.version}} · {{r.reason}}　{{r.before}} → {{r.after}}</p>
  </details>
 </template>
 <p role="status">{{localize(message)}}</p>
</section>
</template>
<style scoped>
details{margin-top:16px}summary{cursor:pointer;font-weight:600}p{margin:10px 0;line-height:1.6}textarea,input,select{margin:6px 0 12px}
</style>
