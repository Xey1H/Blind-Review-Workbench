<script setup lang="ts">
import {ref,watch} from 'vue'
import JobPanel from '../JobPanel.vue'
import QualityPanel from '../QualityPanel.vue'
import BenchmarkSuites from '../BenchmarkSuites.vue'
import ImportTools from '../ImportTools.vue'
import MaterialHistory from '../MaterialHistory.vue'
import {Upload, Plus, ArrowRight, FileText, CheckCircle2} from 'lucide-vue-next'
import {useWorkspace} from '../useWorkspace'
type Obj=Record<string,any>
const {lang,ui, t, nav, projects, current, taskList, selectedId, busy, importedCount, dragOver, importMode, balanceAB, importErrors, preview, mapping, answerFields, pairwise, randomize, importName, ask, config, api, go, locateTask, fieldLabels, generating, generated, setImportMode, extraKeys, answerCandidates, detected, uploadFile, dropFile, doImport, downloadErrors, uploadAttachment, refreshManager, action}=useWorkspace()
const zipInput=ref<HTMLInputElement|null>(null)
const zipResult=ref<{matched_tasks:number,attached_images:number,unmatched:string[]}|null>(null)
watch(selectedId,()=>{zipResult.value=null})
async function uploadImagesZip(event:Event){
 const input=event.target as HTMLInputElement
 const file=input.files?.[0]
 input.value=''
 if(!file||busy.value||generating.value)return
 const pid=selectedId.value
 const data=new FormData();data.append('file',file)
 zipResult.value=null
 await action(async()=>{
  const result=await api(`/projects/${pid}/images-zip`,{method:'POST',body:data})
  if(selectedId.value===pid){
   zipResult.value=result
   await refreshManager()
  }
 })
}
</script>
<template>
<template v-if="current">
<BenchmarkSuites :key="current.id"/>
      <div v-if="importedCount&&!current.locked" class="notice import-success" role="status">
       <CheckCircle2 :size="18"/>{{ui('本次新增 ')}}{{importedCount}} {{lang==='en'?'tasks':'条任务'}}
       <button class="primary" :disabled="busy" @click="go('config')">{{ui('下一步 · 确认评审量表')}}</button>
       <button class="secondary" :disabled="busy" @click="go('workbench')">{{ui('直接开始盲评')}}</button>
      </div>
      <template v-if="!current.locked">
       <JobPanel v-if="!preview" :key="current.id"/><div class="import-actions">
        <nav class="flow-switch" :aria-label="ui('材料来源')">
         <button :disabled="generating||busy" :aria-pressed="importMode==='table'" @click="setImportMode('table')">{{ui('上传已有问答表')}}</button>
         <button :disabled="generating||busy" :aria-pressed="importMode==='generate'" @click="setImportMode('generate')">{{ui('只有题库 · 生成回答')}}</button>
        </nav>
        <div v-if="importMode==='table'" class="button-row"><a class="text-button" href="/api/import-template/xlsx" download>{{ui('Excel 模板')}}</a><a class="text-button" href="/api/import-template/csv" download>{{ui('CSV 模板')}}</a></div>
       </div>
       <label class="upload-zone" :class="{dragging:dragOver,compact:preview||importedCount}" @dragover.prevent="dragOver=true" @dragleave.prevent="dragOver=false" @drop.prevent="!generating&&!busy&&dropFile($event)">
        <Upload :size="24"/><strong>{{ui(preview?'重新选择文件':importMode==='table'?'选择或拖入问答表':'选择或拖入题库')}}</strong>
        <span v-if="!preview">{{ui('Excel、CSV、JSON、JSONL 或 Markdown · 最大 20 MB')}}</span>
        <input type="file" accept=".xlsx,.csv,.json,.jsonl,.md" @change="uploadFile" @click="($event.target as HTMLInputElement).value=''" :disabled="busy||generating"/>
       </label>
       <div v-if="preview" class="form-panel import-panel">
        <div class="section-heading"><h2>{{importName}}</h2><span>{{preview.count}}{{ui(' 行')}}</span></div>
        <div class="import-main">
         <label>{{ui('医学问题列 *')}}<select v-model="mapping.question" :disabled="generating"><option value="">{{ui('选择问题列')}}</option><option v-for="f in preview.fields" :value="f">{{f}}</option></select></label>
         <label v-if="importMode==='table'">{{ui('评审方式')}}<select v-model="pairwise"><option :value="false">{{ui('单回答评分')}}</option><option :value="true">{{ui('A/B 比较')}}</option></select></label>
        </div>
        <template v-if="importMode==='table'">
         <h3>{{ui('待评价回答列 * ')}}<small v-if="pairwise">{{ui('选择 2–8 列，两两比较')}}</small></h3>
         <div class="checkbox-row answer-fields"><label v-for="f in answerCandidates" :key="f"><input type="checkbox" :value="f" v-model="answerFields"/>{{f}}</label></div>
         <p v-if="!answerCandidates.length" class="muted">{{ui('没有可用的回答列。可在辅助字段中取消对应映射，或切换到题库生成回答。')}}</p>
         <details class="flow-details"><summary>{{ui('可选辅助字段')}}<span v-if="detected">{{ui(' · 已识别 ')}}{{detected}}{{ui(' 项')}}</span><span v-if="!mapping.sample_id">{{ui(' · 自动生成样本编号')}}</span></summary>
          <div class="mapping-grid"><label v-for="key in extraKeys" :key="key">{{fieldLabels[key]}}<select v-model="mapping[key]"><option value="">{{ui(key==='sample_id'?'自动生成':'忽略')}}</option><option v-for="f in preview.fields" :value="f">{{f}}</option></select></label></div>
         </details>
         <div class="checkbox-row"><label v-if="pairwise"><input v-model="balanceAB" type="checkbox"/>{{ui('平衡 A/B 左右位置')}}</label><label><input v-model="randomize" type="checkbox"/>{{ui('随机排列任务和回答')}}</label></div>
        </template>
        <JobPanel :key="current.id"/><QualityPanel v-if="importMode==='table'"/>
        <ImportTools :key="preview.token" :generate-mode="importMode==='generate'" :pid="selectedId" :preview="preview" :field="mapping.question" :api="api" @running="generating=$event" @clean="preview=$event;importName='redacted.json'" @generated="generated"/>
        <details class="flow-details"><summary>{{ui('预览前 ')}}{{Math.min(5,preview.count)}}{{ui(' 行')}}</summary>
         <div class="table-scroll"><table><thead><tr><th v-for="f in preview.fields">{{f}}</th></tr></thead><tbody><tr v-for="r in preview.rows"><td v-for="f in preview.fields">{{r[f]}}</td></tr></tbody></table></div>
        </details>
        <template v-if="importMode==='table'">
         <div v-if="importErrors.length" class="notice warning"><div><strong>{{ui('导入未完成 · ')}}{{importErrors.length}}{{ui(' 处问题')}}</strong><ol style="max-height:180px;overflow:auto"><li v-for="problem in importErrors">{{ui(problem)}}</li></ol><button class="secondary" @click="downloadErrors">{{ui('下载问题清单')}}</button></div></div>
         <button class="primary" :disabled="busy||generating||!mapping.question||!answerFields.length||answerFields.includes(mapping.question)||(pairwise&&(answerFields.length<2||answerFields.length>8))" @click="doImport">{{t('importSubmit')}}<ArrowRight :size="16"/></button>
        </template>
       </div>
      </template>
      <details v-if="!current.locked&&!current.assignment&&!current.revealed_at&&taskList.length" class="flow-details">
       <summary>{{lang==='en'?'Batch import case images (ZIP)':'批量导入病例影像包（ZIP）'}}</summary>
       <p class="muted">{{lang==='en'?'PNG, JPEG and WebP · Up to 100 MB and 500 images. Match by image filename in the source table or sample ID (e.g. S001_1.png).':'PNG、JPEG、WebP · 最大 100 MB、500 张影像。按原表影像文件名或样本编号自动关联（如 S001_1.png）。'}}</p>
       <input ref="zipInput" type="file" accept=".zip" hidden :disabled="busy||generating" @change="uploadImagesZip"/>
       <button class="secondary" :disabled="busy||generating" @click="zipInput?.click()"><Upload :size="16"/>{{lang==='en'?'Upload ZIP':'上传 ZIP'}}</button>
       <div v-if="zipResult" role="status">
        <p>{{lang==='en'?`Imported ${zipResult.attached_images} images across ${zipResult.matched_tasks} tasks.`:`已关联 ${zipResult.attached_images} 张影像，匹配 ${zipResult.matched_tasks} 条任务。`}}</p>
        <template v-if="zipResult.unmatched.length">
         <strong>{{lang==='en'?'Unmatched files':'未匹配文件'}} ({{zipResult.unmatched.length}})</strong>
         <ul style="max-height:180px;overflow:auto;overflow-wrap:anywhere"><li v-for="(name,index) in zipResult.unmatched" :key="index">{{name}}</li></ul>
        </template>
       </div>
      </details>
      <MaterialHistory v-if="taskList.length" :key="selectedId" :project="current" :tasks="taskList" :ask="ask" @locate="locateTask" @refresh="refreshManager"/>
      <details v-if="current.attachments?.length||(!current.assignment&&!current.revealed_at)" class="flow-details"><summary>{{ui('参考附件')}}<span v-if="current.attachments?.length"> · {{current.attachments.length}}</span></summary><p v-if="!current.assignment&&!current.revealed_at" class="muted">{{ui('上传前请移除身份信息，附件不会自动脱敏。')}}</p><label v-if="!current.assignment&&!current.revealed_at" class="file-button secondary"><Plus :size="16"/>{{ui('添加附件')}}<input type="file" accept=".pdf,.docx,.md,.jpg,.jpeg,.png,.webp" @change="uploadAttachment"/></label><div v-for="a in current.attachments" class="attachment-row"><FileText :size="17"/><a :href="`/api/projects/${selectedId}/attachments/${a.file}`" target="_blank" rel="noopener">{{a.name}}</a></div></details>
</template>
</template>
