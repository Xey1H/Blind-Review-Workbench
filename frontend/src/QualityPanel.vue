<script setup lang="ts">
import {ref,computed} from 'vue'
import {useWorkspace} from './useWorkspace'
const {lang,preview,answerFields,mapping,randomize,balanceAB,pairwise,cleaning,selectedId,action,busy}=useWorkspace()
const label=(zh:string,en:string)=>lang.value==='en'?en:zh
const categories:Record<string,string[]>={missing:['缺失问题或回答','Blank questions or answers'],duplicate:['重复题目或编号','Duplicate question or ID'],identical:['相同回答','Identical answers'],short:['异常短回答','Short answers'],truncated:['疑似截断','Possible truncation']}
const suggestions:Record<string,string[]>={
 missing:['核对原表中缺失的内容，或启用「跳过空行」，清理无法形成评审任务的记录。','Fill in missing content in the source table or enable Skip blank rows to remove rows without enough material for review.'],
 duplicate:['确认题目相同且回答无冲突时，可启用「合并同题」。重复编号或冲突回答需在原表中修正。','Enable Merge matching questions when questions match and answers do not conflict. Correct duplicate IDs or conflicting answers in the source table.'],
 identical:['核对模型回答是否被重复复制。若是误录，请修正原表后重新上传。','Check whether model answers were copied twice. Correct any mistaken entries and upload the table again.'],
 short:['核对回答是否完整，补全缺失内容后重新上传。','Check whether the answers are complete. Fill in missing content and upload again.'],
 truncated:['核对模型原始输出，补齐截断的回答后重新上传。','Check the original model output, restore truncated answers and upload again.']
}
const count=computed(()=>preview.value!.count*answerFields.value.length*(pairwise.value?(answerFields.value.length-1)/2:1))
const name=ref(''),templates=ref(JSON.parse(localStorage.getItem('import-mappings')||'{}'))
function save(){
 templates.value[name.value]=structuredClone(JSON.parse(JSON.stringify({mapping:mapping.value,answers:answerFields.value,pair:pairwise.value,balance:balanceAB.value,shuffle:randomize.value})))
 localStorage.setItem('import-mappings',JSON.stringify(templates.value))
}
function apply(){const data=JSON.parse(JSON.stringify(templates.value[name.value]));mapping.value=data.mapping;answerFields.value=data.answers;pairwise.value=data.pair;balanceAB.value=data.balance;randomize.value=data.shuffle}
function remove(){
 if(!Object.hasOwn(templates.value,name.value))return
 delete templates.value[name.value]
 localStorage.setItem('import-mappings',JSON.stringify(templates.value))
 name.value=''
}
function download(format:string){action(async()=>{
 const response=await fetch(`/api/projects/${selectedId.value}/clean/${format}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...cleaning.value,token:preview.value!.token,mapping:mapping.value,answers:answerFields.value,pairwise:pairwise.value})})
 if(!response.ok)throw Error((await response.json()).detail)
 const anchor=document.createElement('a');anchor.download='cases.'+format;anchor.href=URL.createObjectURL(await response.blob());anchor.click();setTimeout(()=>URL.revokeObjectURL(anchor.href),1000)
})}
</script>
<template>
 <p class="muted">{{preview?.questions}} {{label('题','questions')}} · {{answerFields.length}} {{label('模型列','models')}} → {{count}} {{pairwise?'A/B':label('任务','tasks')}} · ≈ {{count*2}} min</p>
 <details class="flow-details panel-card"><summary>{{label('数据质检与清洗','Data quality & cleaning')}}</summary>
  <div class="quality-results">
   <details v-for="(rows,key) in preview?.quality" :key="key" class="quality-item">
    <summary><strong>{{categories[String(key)]?.[lang==='en'?1:0]}} · {{rows.length}}</strong><span> ({{rows.slice(0,50).join(', ')}})</span></summary>
    <p>{{suggestions[String(key)]?.[lang==='en'?1:0]}}</p>
    <button v-if="key==='missing'" class="secondary" :disabled="cleaning.skip_blank" @click="cleaning.skip_blank=true">{{label('跳过空行','Skip blank rows')}}</button>
    <button v-if="key==='duplicate'" class="secondary" :disabled="cleaning.merge" @click="cleaning.merge=true">{{label('合并同题','Merge matching questions')}}</button>
   </details>
   <details v-if="preview?.privacy?.total" class="quality-item"><summary><strong>{{label('隐私或模型线索','Privacy or model identifiers')}} · {{preview.privacy.total}}</strong></summary><p>{{label('使用下方的一键脱敏下载保存处理后的表格，或在导入时启用脱敏替换。','Use the redacted download below to save a cleaned table, or enable identifier redaction when importing.')}}</p></details>
  </div>
  <div class="checkbox-row"><label><input type="checkbox" v-model="cleaning.skip_blank"/>{{label('跳过空行','Skip blank rows')}}</label><label><input type="checkbox" v-model="cleaning.merge"/>{{label('合并同题','Merge matching questions')}}</label><label><input type="checkbox" v-model="cleaning.redact"/>{{label('脱敏替换','Redact identifiers')}}</label></div>
  <div class="button-row"><button v-for="format in ['xlsx','csv']" :key="format" class="secondary" :disabled="busy||!mapping.question" @click="download(format)">{{label('一键脱敏下载','Download redacted')}} · {{format}}</button></div>
 </details>
 <details class="flow-details panel-card"><summary>{{label('映射模板','Mapping templates')}}</summary>
  <div class="button-row"><input v-model.trim="name" list="mappings" :aria-label="label('映射模板','Mapping templates')"/><datalist id="mappings"><option v-for="key in Object.keys(templates)" :key="key">{{key}}</option></datalist><button class="primary" :disabled="!name" @click="save">{{label('保存','Save')}}</button><button class="secondary" :disabled="!Object.hasOwn(templates,name)" @click="apply">{{label('套用','Apply')}}</button><button class="secondary" :disabled="!Object.hasOwn(templates,name)" @click="remove">{{label('删除','Delete')}}</button></div>
 </details>
</template>
<style scoped>
.quality-results { display: grid; grid-template-columns: repeat(auto-fit,minmax(min(100%,200px),1fr)); gap: 8px; }
.quality-item { padding: 10px 12px; background: var(--ws-raised); border: 1px solid var(--ws-border); border-radius: 5px; overflow-wrap: anywhere; font-size: 12px; align-self: start; }
.quality-item strong { color: var(--ws-text); font-size: 13px; }
.quality-item p { margin: 8px 0; font-size: 12px; }
.quality-results span { color: var(--ws-muted); }
</style>
