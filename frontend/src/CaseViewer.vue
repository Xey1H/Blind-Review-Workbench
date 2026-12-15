<script setup lang="ts">
import {ref,computed} from 'vue'
import {useWorkspace} from './useWorkspace'
import {labs} from './clinical'
const {task,current,lang,api,action,review,canEditReview,taskList,position}=useWorkspace()
const label=(zh:string,en:string)=>lang.value==='en'?en:zh
const tests=computed(()=>labs(task.value.labs||task.value.context))
const active=ref(0),full=ref(false),box=ref(false),zoom=ref(1),brightness=ref(100),contrast=ref(100),left=ref(0),top=ref(0)
const url=(name:string)=>`/projects/${current.value!.id}/tasks/${task.value.id}/images${name?'/'+name:''}`
async function upload(event:Event){
 const file=(event.target as HTMLInputElement).files?.[0]
 if(!file)return
 const data=new FormData();data.append('file',file)
 const row=task.value,index=position.value
 await action(async()=>{
  const images=await api(url(''),{method:'POST',body:data})
  if(taskList.value[index]?.id===row.id)taskList.value[index]={...row,images}
 })
}
function reset(){left.value=top.value=0;zoom.value=1;brightness.value=contrast.value=100;region.value=null}
const region=ref<number[]|null>(null)
let origin:number[]=[]
function point(event:PointerEvent){
 const rect=(event.currentTarget as HTMLElement).getBoundingClientRect()
 return [(event.clientX-rect.left)/rect.width,(event.clientY-rect.top)/rect.height].map(value=>Math.round(Math.min(1,Math.max(0,value))*1000)/10)
}
function start(event:PointerEvent){
 const element=event.currentTarget as HTMLElement
 element.setPointerCapture(event.pointerId)
 origin=box.value?point(event):[event.clientX-left.value,event.clientY-top.value]
}
function drag(event:PointerEvent){
 if(!(event.currentTarget as HTMLElement).hasPointerCapture(event.pointerId))return
 if(!box.value){left.value=event.clientX-origin[0];top.value=event.clientY-origin[1];return}
 const [horizontal,vertical]=point(event)
 region.value=[Math.min(horizontal,origin[0]),Math.min(vertical,origin[1]),Math.abs(horizontal-origin[0]),Math.abs(vertical-origin[1])]
}
function attach(){
 review.value.notes=(review.value.notes||'')+'\n'+label('影像','Image')+' '+(active.value+1)+' (x,y,w,h %): '+region.value!.map(value=>value.toFixed(1)).join(', ')
 box.value=false
}
</script>
<template>
 <table v-if="tests.length" class="labs"><caption>{{label('临床检验','Laboratory results')}}</caption><tbody><tr v-for="test in tests"><td>{{test.name}}</td><td><b :class="{abnormal:test.flag}">{{test.value}} {{test.unit}} {{test.flag}}</b></td><td>{{test.range}}</td></tr></tbody></table>
 <details v-if="!current?.locked&&!current?.assignment&&!current?.revealed_at"><summary>{{label('添加脱敏影像','Add de-identified image')}}</summary><input type="file" accept="image/png" @change="upload"/></details>
 <div v-if="task.images?.length" class="viewer" :class="{full}" tabindex="0" @keydown.esc.stop="full=false">
  <div class="button-row"><button v-for="(name,index) in task.images" @click="active=Number(index);reset()"><img :src="'/api'+url(name)" width="40" :alt="String(index)"/></button><button @click="full=!full">⛶</button><button @click="reset">{{label('重置','Reset')}}</button></div>
  <div class="stage" @wheel.prevent="zoom=Math.max(.2,Math.min(12,zoom*Math.exp(-$event.deltaY*.001)))">
   <div class="plane" :style="{transform:`translate(${left}px,${top}px) scale(${zoom})`}" @pointerdown.prevent="start" @pointermove="drag">
    <img draggable="false" :src="'/api'+url(task.images[active])" :style="{filter:`brightness(${brightness}%) contrast(${contrast}%)`}"/>
    <i v-if="region" :style="{left:region[0]+'%',top:region[1]+'%',width:region[2]+'%',height:region[3]+'%'}"/>
   </div>
  </div>
  <label>{{label('亮度','Brightness')}}<input v-model.number="brightness" type="range" min="10" max="250"/></label><label>{{label('对比度','Contrast')}}<input v-model.number="contrast" type="range" min="10" max="250"/></label>
  <button v-if="canEditReview" :aria-pressed="box" @click="box=!box">{{box?label('平移','Pan'):label('框选','Select area')}}</button><button v-if="region&&canEditReview" @click="attach">{{label('写入备注','Attach to notes')}}</button>
 </div>
</template>
<style scoped>
.viewer,.labs{width:100%;background:var(--ws-panel,var(--tint));padding:8px}.full{position:fixed;inset:0;z-index:1100;overflow:auto}.stage{overflow:hidden;display:grid;place-items:center;height:260px}.full .stage{height:70vh}.plane{position:relative;touch-action:none;cursor:grab}.plane img{display:block;max-height:260px;max-width:100%}.full img{max-height:70vh}.plane i{position:absolute;border:2px solid var(--accent)}.abnormal{color:var(--ws-action-border,var(--accent))}
</style>
