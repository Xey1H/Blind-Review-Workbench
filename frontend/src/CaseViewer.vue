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
 <div v-if="tests.length" class="labs-card"><table class="labs"><caption>{{label('临床检验','Laboratory results')}}</caption><tbody><tr v-for="test in tests"><td>{{test.name}}</td><td><b :class="{abnormal:test.flag}">{{test.value}} {{test.unit}} {{test.flag}}</b></td><td>{{test.range}}</td></tr></tbody></table></div>
 <details class="case-upload flow-details panel-card" v-if="!current?.locked&&!current?.assignment&&!current?.revealed_at"><summary>{{label('添加脱敏影像','Add de-identified image')}}</summary><input type="file" accept="image/png,image/jpeg,image/webp,.png,.jpg,.jpeg,.webp" @change="upload"/></details>
 <div v-if="task.images?.length" class="viewer panel-card" :class="{full}" tabindex="0" @keydown.esc.stop="full=false">
  <div class="button-row"><button v-for="(name,index) in task.images" :key="name" class="secondary image-thumb" :aria-pressed="active===index" @click="active=Number(index);reset()"><img :src="'/api'+url(name)" width="40" :alt="String(Number(index)+1)"/></button><button class="secondary" :aria-pressed="full" :aria-label="full?label('退出全屏','Exit full screen'):label('全屏','Full screen')" @click="full=!full">⛶</button><button class="secondary" @click="reset">{{label('重置','Reset')}}</button></div>
  <div class="stage" @wheel.prevent="zoom=Math.max(.2,Math.min(12,zoom*Math.exp(-$event.deltaY*.001)))">
   <div class="plane" :style="{transform:`translate(${left}px,${top}px) scale(${zoom})`}" @pointerdown.prevent="start" @pointermove="drag">
    <img draggable="false" :src="'/api'+url(task.images[active])" :style="{filter:`brightness(${brightness}%) contrast(${contrast}%)`}"/>
    <i v-if="region" :style="{left:region[0]+'%',top:region[1]+'%',width:region[2]+'%',height:region[3]+'%'}"/>
   </div>
  </div>
  <div class="form-grid viewer-adjustments"><label>{{label('亮度','Brightness')}}<input v-model.number="brightness" type="range" min="10" max="250"/></label><label>{{label('对比度','Contrast')}}<input v-model.number="contrast" type="range" min="10" max="250"/></label></div>
  <div v-if="canEditReview" class="button-row"><button class="secondary" :aria-pressed="box" @click="box=!box">{{box?label('平移','Pan'):label('框选','Select area')}}</button><button v-if="region" class="primary" @click="attach">{{label('写入备注','Attach to notes')}}</button></div>
 </div>
</template>
<style scoped>
.viewer,.labs-card {
  width: 100%;
  background: var(--ws-canvas);
  color: var(--ws-text);
  border: 1px solid var(--ws-border);
  border-radius: 7px;
  margin-bottom: 14px;
}
.labs-card { overflow: hidden; }
.labs { table-layout: fixed; font-size: 12px; }
.labs caption { padding: 10px; color: var(--ws-label); background: var(--ws-chrome); font-weight: 650; text-align: left; }
.labs td { padding: 8px; min-width: 0; white-space: normal; overflow-wrap: anywhere; border: 0; border-top: 1px solid var(--ws-border); vertical-align: top; }
.labs td:nth-child(2) { text-align: right; font-variant-numeric: tabular-nums; }
.labs td:last-child { color: var(--ws-muted); }
.abnormal { background: #ffe4e6; color: #881337; padding: 2px 4px; border-radius: 3px; box-decoration-break: clone; }
.workspace-dark .abnormal { background: #492b38; color: #fecdd3; }
.viewer { padding: 12px; }
.viewer .button-row { margin: 0 0 10px; }
.viewer .button-row:last-child { margin: 10px 0 0; }
.viewer .image-thumb { padding: 4px; }
.image-thumb img { display: block; height: 34px; object-fit: cover; border-radius: 3px; }
.stage { overflow: hidden; display: grid; place-items: center; height: 260px; background: var(--ws-raised); border: 1px solid var(--ws-border); border-radius: 5px; }
.plane { position: relative; touch-action: none; cursor: grab; }
.plane img { display: block; max-height: 260px; max-width: 100%; }
.plane i { position: absolute; border: 2px solid var(--accent); }
.viewer-adjustments { margin-top: 12px; }
.viewer.full { position: fixed; inset: 0; z-index: 1100; overflow: auto; background: var(--ws-bg); margin: 0; }
.full .stage { height: 70vh; }
.full .plane img { max-height: 70vh; }
</style>
