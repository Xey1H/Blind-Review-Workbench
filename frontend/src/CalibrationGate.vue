<script setup lang="ts">
import {ref} from 'vue'
import {useWorkspace} from './useWorkspace'
import {visibleMetrics} from './reviewFlow'
const {current,lang,api,action,busy,page}=useWorkspace()
const label=(zh:string,en:string)=>lang.value==='en'?en:zh
const record=current.value!,path='/projects/'+record.id
const fast=ref(record.fast_seconds||0),cases=ref<any[]>(record.calibration||[]),answers=ref<any[]>(cases.value.map(()=>({}))),feedback=ref<any[]>([])
const json=ref('')
function save(){action(async()=>{current.value=await api(path,{method:'PATCH',body:JSON.stringify({fast_seconds:fast.value,...json.value.trim()?{calibration:JSON.parse(json.value)}:{}})});json.value=''})}
function submit(confirm=false){action(async()=>{
 const result=await api(path+'/calibration',{method:'POST',body:JSON.stringify({answers:answers.value,confirm})})
 feedback.value=result.cases
 if(result.confirmed)current.value=await api(path)
})}
</script>
<template>
 <details v-if="page==='config'&&!record.assignment" class="form-panel flow-details panel-card"><summary>{{label('前置校准与质控','Calibration & quality')}}</summary>
  <div class="form-grid">
   <label>{{label('快评秒数 · 0 自适应','Fast review seconds · 0 adaptive')}}<input type="number" v-model.number="fast" min="0" max="3600"/></label>
   <label v-if="!record.locked" class="span2">{{label('校准题 JSON · 3–10 题，[] 关闭','Calibration JSON · 3–10 cases; [] disables')}}<textarea v-model="json" rows="5" :placeholder="JSON.stringify([{question:'Q',response:'A',explanation:'...',ratings:Object.fromEntries(record.metrics.map((metric:any)=>[metric.id,{value:'',reason:'...'}]))}],null,2)"/></label>
  </div>
  <div class="button-row"><button class="primary" :disabled="busy" @click="save">{{label('保存','Save')}}</button></div>
 </details>
 <section v-else-if="page==='workbench'" class="form-panel panel-card calibration-practice"><h2>{{label('独立校准练习','Independent calibration')}}</h2>
  <div v-for="(item,index) in cases" :key="index" class="panel-row"><h3>{{index+1}} · {{item.question}}</h3><p>{{item.response}}</p>
   <div class="form-grid">
    <label v-for="metric in visibleMetrics(record.metrics,answers[index])" :key="metric.id">{{lang==='en'?(metric.name_en||metric.name):metric.name}}<input :disabled="!!feedback.length" :placeholder="metric.scheme.options?.map((option:any)=>option.value).join(' / ')" @input="answers[index][metric.id]={value:($event.target as HTMLInputElement).value,reason:'Practice'}"/><strong v-if="feedback.length">{{label('参考','Reference')}}: {{feedback[index].ratings[metric.id]?.value}}</strong></label>
   </div>
   <p v-if="feedback.length" class="notice">{{feedback[index].explanation}}</p>
  </div>
  <div class="button-row"><button :disabled="busy" class="primary" @click="submit(!!feedback.length)">{{feedback.length?label('确认复盘，开始盲评','Confirm & unlock'):label('提交校准','Submit practice')}}</button></div>
 </section>
</template>
<style scoped>
.calibration-practice { max-height: 80vh; overflow: auto; margin: 16px; }
.calibration-practice .panel-row { white-space: pre-wrap; }
</style>
