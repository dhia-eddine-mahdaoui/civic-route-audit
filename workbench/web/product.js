import {file,input} from './inputs.js'
export const theme='routes',title='Migration review',table='Page inventory',columns=['Old path','Checks','Redirect trace'],start='Compare two inventories',intro='Import before and after page exports from Drupal, then optionally provide a headerless CSV of source and destination paths. Sample values remain until replaced.'
export function fields(root,d,change){
 let semantic=input(root,'Semantic ranking · English','checkbox','',()=>{d.semantic=semantic.checked;change()});semantic.checked=!!d.semantic
 file(root,'Previous pages · CSV or JSON',d,'before',change)
 file(root,'New pages · CSV or JSON',d,'after',change)
 file(root,'Redirect pairs · CSV',d,'redirects',change)
}
export function stage(root,j,{el}){
 let links=j.result.edges
 el(root,'small','Internal link dependencies')
 for(let e of links.slice(0,8)){let row=el(root,'div','','path');el(row,'code',e[0]);el(row,'span','→');el(row,'code',e[1]);el(row,'span',e[3]||e[2],e[3]?'tag warning':'tag')}
 if(!links.length)el(root,'p','No internal references in the matched destination pages.')
}
export function inspect(root,row,j,{button,save,el,write}){
 el(root,'small',j.source.semantic?'Hybrid candidates':'Replacement candidates')
 if(row.uncertain)el(root,'p','Weak or ambiguous match. Check the full destination content before mapping.','bad')
 for(let c of row.candidates){
  let b=button(root,Math.round(c.score*100)+'% · '+c.path,()=>{
    let d=structuredClone(j.source)
    if(typeof d.redirects==='string')throw Error('Edit imported CSV using Edit inputs')
    d.redirects=(d.redirects||[]).filter(([k])=>k!==row.id)
    if(c.path!==row.id)d.redirects.push([row.id,c.path])
    return save(d)
  })
  b.className='candidate';b.style.setProperty('--bar',Math.round(c.score*100)+'%');b.disabled=!write()||row.trail.length===1&&row.finding!=='Missing destination'
 }
 el(root,'p','Select a path to test a revised mapping in a new run. Similarity scores are estimates.')
}
