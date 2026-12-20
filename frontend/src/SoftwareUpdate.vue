<script setup lang="ts">
const {ui:localize}=useWorkspace()
import {useWorkspace} from './useWorkspace'
import {useProjectAction,type Row,type Ask} from './useProjectAction'
const props=defineProps<{ask:Ask,build:Row}>()
const {loading,error,status,run,request,confirm}=useProjectAction(props.ask)
function upgrade(e:Event){
 const input=e.target as HTMLInputElement
 const f=input.files?.[0];input.value=''
 if(!f)return
 run(async()=>{
  if(!await confirm('验证并安装更新','请先下载重要项目的备份。更新将在退出并重新启动程序后生效，数据目录保持不变。','验证并安装'))return
  const form=new FormData();form.append('file',f)
  const result=await request('/update',form)
  status.value=localize('已安装 {version}，请关闭程序窗口并重新启动。',{version:result.version})
 })
}
</script>
<template>
 <div class="project-manager" :aria-busy="loading">
  <p v-if="error" role="alert" class="notice warning">{{localize(error)}}</p>
  <p v-else-if="status||loading" role="status" class="notice">{{localize(loading?'正在处理…':status)}}</p>
  <fieldset :disabled="loading">
    <section class="form-panel">
     <h2>{{localize('软件更新 · v')}}{{build.version}}</h2>
     <p>{{localize('从项目发布页或研究负责人获取同平台的签名更新包，选择本地文件即可离线升级。')}}</p>
     <div class="manager-actions"><a class="secondary" href="https://github.com/Xey1H/Blind-Review-Workbench/releases" target="_blank" rel="noopener noreferrer">{{localize('查看发布版本')}}</a>
     <label v-if="build.portable" class="file-select">{{localize('安装更新包')}}<input type="file" accept=".brupdate" @change="upgrade"/></label></div>
    </section>
  </fieldset>
 </div>
</template>
<style scoped src="./project-actions.css"></style>
