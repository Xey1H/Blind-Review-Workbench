export function labs(raw:string){
 if(!raw)return []
 let rows:any[]=[]
 try{rows=JSON.parse(raw)}catch{
  const lines=raw.split('\n').filter(line=>line.includes('|')).map(line=>line.trim().replace(/^\||\|$/g,'').split('|').map(cell=>cell.trim()))
  const header=lines.shift()||[],index=header.findIndex(cell=>/range|reference|参考/i.test(cell))
  if(index<0)return []
  rows=lines.slice(1).map(cells=>({name:cells[0],value:cells[1],range:cells[index],unit:index>2?cells[2]:''}))
 }
 if(!Array.isArray(rows))return []
 return rows.filter(row=>row?.name&&row.value!=null).map(row=>{
  const range=row.range??row.reference_range??row.reference??''
  const match=String(range).match(/^\s*(-?\d+(?:\.\d+)?)\s*[-–~至]\s*(-?\d+(?:\.\d+)?)\s*$/)
  const value=Number(row.value)
  const flag=match&&String(row.value).trim()?(value<+match[1]?'↓':value>+match[2]?'↑':''):''
  return {...row,range,flag}
 })
}
export function missingReferences(answer:string,sources:string){
 const matches=answer.match(/\[\d+\]|PMID\s*:\s*\d+|(?:DOI\s*:\s*)?10\.\d{3,9}\/[-.\w/]+|\b\d+(?:\.\d+)?\s*(?:mg|mmHg|mL|%)/gi)||[]
 const normalize=(text:string)=>text.toLowerCase().replace(/\s+|doi:|pmid:/g,'')
 return [...new Set(matches.filter(token=>!normalize(sources).includes(normalize(token))))]
}
