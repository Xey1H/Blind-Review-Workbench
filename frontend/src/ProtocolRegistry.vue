<script setup lang="ts">
import {ref} from 'vue'
import {useWorkspace} from './useWorkspace'
const {current,lang,api,action,busy,t,notify}=useWorkspace()
const draft=ref({...current.value?.protocol}),note=ref('')
const fields=[['purpose','研究目的','Study objective'],['models','模型纳入标准','Model eligibility'],['source','样本来源与排除标准','Sample sources and exclusions'],['blinding','盲法设计','Blinding'],['balance','A/B 位置平衡','A/B balance'],['seed','随机种子','Random seed'],['size','计划样本量','Planned sample size'],['overlap','重叠人数','Reviewers per case'],['primary','主要终点','Primary endpoint'],['secondary','次要终点','Secondary endpoints'],['statistics','预设统计方法','Statistical methods']]
function save(){action(async()=>{
 const project=current.value!
 const payload=project.protocol_versions?.length?{supplement:note.value}:{protocol:draft.value}
 current.value=await api('/projects/'+project.id,{method:'PATCH',body:JSON.stringify(payload)})
 note.value='';notify(t('saved'))
})}
</script>
<template>
 <details v-if="current&&!current.assignment" class="form-panel flow-details panel-card">
  <summary>{{lang==='en'?'Study protocol':'研究方案登记表'}} · v{{current.protocol_versions?.length||0}}</summary>
  <div class="form-grid"><label v-for="[key,zh,en] in fields" :key="key">{{lang==='en'?en:zh}}<textarea v-model="draft[key]" rows="2" maxlength="4000" :disabled="current.locked||!!current.protocol_versions?.length"/></label></div>
  <div v-if="current.protocol_versions?.length" class="panel-row">
   <p v-for="entry in current.protocol_versions" :key="entry.version">v{{entry.version}} · {{entry.at}} {{entry.note}}</p>
   <label>{{lang==='en'?'Amendment':'补充说明'}}<textarea v-model="note" maxlength="4000"/></label>
  </div>
  <div class="button-row"><button class="primary" :disabled="busy||(current.protocol_versions?.length?!note.trim():current.locked)" @click="save">{{t('save')}}</button></div>
 </details>
</template>
