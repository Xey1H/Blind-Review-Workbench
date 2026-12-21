<script setup lang="ts">
import {computed,ref} from 'vue'
import {useWorkspace} from './useWorkspace'
const {lang,ui}=useWorkspace()
const props=defineProps<{data:Record<string,any>,pid:string,group:string}>()
const english=ref(lang.value==='en'),kind=ref(''),size=ref(960),font=ref(14),error=ref('')
const choices=computed(()=>[['means','均值与区间','Means & CI','stats'],['heatmap','热力图','Heatmap','stats'],['box','等级分布与箱线图','Likert & boxplot','stats'],['matrix','胜率矩阵','Win matrix','ab'],['errors','错误与安全','Errors & harm','errors'],['forest','森林图','Forest plot','pairs']].filter(([key,,,field])=>props.data[field]?.length||key==='forest'&&props.data.agreement.length||key==='errors'&&props.data.safety.length))
const url=computed(()=>`/api/projects/${props.pid}/figure/${kind.value||choices.value[0]?.[0]}?`+new URLSearchParams({en:String(english.value),group:props.group,width:String(size.value),font:String(font.value)}))
const image=ref<HTMLImageElement>()
function dpi(bytes:Uint8Array){
 const chunk=new Uint8Array([0,0,0,9,112,72,89,115,0,0,46,35,0,0,46,35,1,0,0,0,0])
 let crc=-1
 for(const byte of chunk.slice(4,17)){crc^=byte;for(let bit=0;bit<8;bit++)crc=(crc>>>1)^((crc&1)?0xedb88320:0)}
 new DataView(chunk.buffer).setUint32(17,~crc)
 const chunks=[bytes.slice(0,33),chunk],view=new DataView(bytes.buffer)
 for(let start=33;start<bytes.length;){const end=start+12+view.getUint32(start);if(view.getUint32(start+4)!==0x70485973)chunks.push(bytes.slice(start,end));start=end}
 return new Blob(chunks,{type:'image/png'})
}
async function png(){
 try{
  const source=image.value!;await source.decode()
  const canvas=document.createElement('canvas');canvas.width=Math.ceil(source.naturalWidth*300/96);canvas.height=Math.ceil(source.naturalHeight*300/96)
  if(canvas.width*canvas.height>80000000)throw Error()
  canvas.getContext('2d')!.drawImage(source,0,0,canvas.width,canvas.height)
  const blob=await new Promise<Blob>((resolve,reject)=>canvas.toBlob(value=>value?resolve(value):reject()))
  const link=document.createElement('a');link.href=URL.createObjectURL(dpi(new Uint8Array(await blob.arrayBuffer())));link.download='BioReview.png';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000)
 }catch{error.value=lang.value==='en'?'Reduce the figure size':'请缩小图像尺寸'}
}
</script>
<template>
 <details v-if="choices.length" class="publication-figures flow-details panel-card"><summary>{{lang==='en'?'Publication figures':'论文图表'}}</summary>
  <div class="button-row figure-controls"><select v-model="kind"><option v-for="([id,zh,en],index) in choices" :value="index?id:''">{{english?en:zh}}</option></select><button class="secondary" :aria-pressed="english" @click="english=!english">{{ui('EN / 中文')}}</button><label>W<input v-model.number.lazy="size" type="number" min="720" max="2400"/></label><label>Aa<input v-model.number.lazy="font" type="number" min="10" max="22"/></label><a class="text-button" :href="url" download="BioReview.svg">SVG</a><button class="primary" @click="png">PNG · 300 DPI</button></div>
  <img ref="image" loading="lazy" :src="url"/><p v-if="error" class="notice warning">{{error}}</p>
 </details>
</template>

<style scoped>
.figure-controls label { flex-direction: row; align-items: center; gap: 6px; }
.figure-controls input { width: 90px; font-variant-numeric: tabular-nums; }
.figure-controls a { color: var(--accent-dark); }
.publication-figures>img {
  display: block;
  max-width: 100%;
  height: auto;
  margin-top: 12px;
  background: var(--ws-raised);
  border: 1px solid var(--ws-border);
  border-radius: 5px;
}
</style>
