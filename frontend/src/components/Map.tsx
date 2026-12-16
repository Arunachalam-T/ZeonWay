"use client"

import Script from "next/script"
import { preload } from "react-dom"
import { useEffect, useRef, useState } from "react"
import { api } from "./client"
import { End, Point } from "./PlaceField"

type Position = {lat:number,lng:number}
type MapInstance = {
  addListener(name:string, action:(event:{lngLat:Position})=>void):void
  remove():void
  fitBounds(bounds:Point[],options:{padding:number,duration:number,maxZoom:number}):void
}
type MapSDK = {
  Map:new (id:string,options:object)=>MapInstance
  Marker:new (options:object)=>object
  Polyline:new (options:object)=>object
  remove(options:{map:MapInstance,layer:object}):void
}
declare global {interface Window {mappls?: MapSDK}}

export type Pin = {point:Point,label:string,color:string}
type Props = {pins:Pin[],path:Point[],active:End,online:boolean,busy:boolean,focus?:Point,
              choose:(end:End)=>void,pick:(p:Point)=>void}

const key = process.env.NEXT_PUBLIC_MAPPLS_WEB_ACCESS_TOKEN
const sdkUrl = key ? `https://apis.mappls.com/advancedmaps/api/${encodeURIComponent(key)}/map_sdk?layer=vector&v=3.0` : ""
export function preloadMap() {
  if(sdkUrl) preload(sdkUrl,{as:"script"})
}
const position = ([lat,lng]:Point)=>({lat,lng})

function bounds(path:Point[]) {
  let south=90,north=-90,west=180,east=-180
  for (const [lat,lng] of path) {
    south=Math.min(south,lat); north=Math.max(north,lat)
    west=Math.min(west,lng); east=Math.max(east,lng)
  }
  return {south,north,west,east}
}

export default function MapComponent(props:Props) {
  const {pins,path,active,online,busy,choose,focus} = props
  const [ready,setReady] = useState(false)
  const [map,setMap] = useState<MapInstance>()
  const [failed,setFailed] = useState(false)
  const [preview,setPreview] = useState(false)
  const [locked,setLocked] = useState(false)
  const latest = useRef(props)
  useEffect(()=>{latest.current=props},[props])

  useEffect(()=>{
    if (!online || !key || failed || map) return
    const quick=setTimeout(()=>setPreview(true),2200)
    const deadline=setTimeout(()=>setFailed(true),15000)
    return ()=>{clearTimeout(quick);clearTimeout(deadline)}
  },[online,failed,map])

  useEffect(()=>{
    if (!online || !key || failed) return
    let instance: MapInstance | undefined
    let disposed=false
    if (ready && window.mappls) {
      try {
        instance=new window.mappls.Map("mappls-map",{center:{lat:13.02,lng:78.94},zoom:7,zoomControl:true})
        instance.addListener("load",()=>{if(!disposed)setMap(instance)})
        instance.addListener("click",event=>{
          if(!latest.current.busy && event.lngLat) latest.current.pick([event.lngLat.lat,event.lngLat.lng])
        })
      } catch {setFailed(true)}
    }
    return ()=>{disposed=true;instance?.remove()}
  },[online,ready,failed])

  useEffect(()=>{
    const sdk=window.mappls
    if (!map || !sdk || failed) return
    const layers:object[]=[]
    try {
      if (path.length>1) {
        layers.push(new sdk.Polyline({map,paths:path.map(position),strokeColor:"#3657ef",strokeWeight:6,strokeOpacity:0.94,fitbounds:false}))
      }
      for (const {point,label,color} of pins) {
        // Label is generated locally (A, B or a stop number).
        layers.push(new sdk.Marker({map,position:position(point),fitbounds:false,
          html:'<div class="zeon-pin'+(/^[0-9]+$/.test(label)?" charging":"")+'" style="background:'+color+'">'+label+'</div>'}))
      }
    } catch {setFailed(true)}
    return ()=>{for(const layer of layers) sdk.remove({map,layer})}
  },[map,path,pins,failed])

  useEffect(()=>{
    if (!map || failed) return
    const points=focus?[focus]:path.length>1?path:latest.current.pins.filter(p=>p.label==="A"||p.label==="B").map(p=>p.point)
    if(!points.length)return
    const {south,north,east,west}=bounds(points)
    try {map.fitBounds([[west-.002,south-.002],[east+.002,north+.002]],{padding:55,duration:450,maxZoom:15})}
    catch {setFailed(true)}
  },[map,path,focus,failed])

  return <div className="relative min-h-0 flex-1 overflow-hidden rounded-2xl border border-white/10 bg-slate-900">
    {online && key && !failed && <>
      <Script id="mappls-sdk" src={sdkUrl}
        onReady={()=>setReady(true)} onError={()=>setFailed(true)}/>
      <div id="mappls-map" className="absolute inset-0 w-full h-full"/>
      {!map && !preview && <p className="absolute top-1/2 w-full text-center pointer-events-none">Loading Mappls…</p>}
    </>}
      {(!online || !key || failed || (preview && (!map || locked))) && <div className="absolute inset-0 bg-slate-900" onPointerDown={()=>setLocked(true)}>
        <ImageMap {...props}/>
        {map && !failed && <button onClick={()=>setLocked(false)} className="absolute right-3 bottom-3 p-2 bg-indigo-600 rounded-lg text-xs">Open vector map</button>}
      </div>}
    <div className="absolute z-20 top-3 left-1/2 -translate-x-1/2 flex rounded-xl p-1 shadow-lg bg-slate-950/95 whitespace-nowrap">
      {(["origin","destination"] as const).map(end=><button key={end} disabled={busy}
        className={"text-xs px-3 py-2 rounded-lg "+(active===end?"bg-indigo-600":"text-slate-300")}
        aria-pressed={active===end} onClick={()=>choose(end)}>{end==="origin"?"Set start":"Set destination"}</button>)}
    </div>
  </div>
}

// Mappls still images use 256 px Web Mercator tiles at scale factor zero.
function project([lat,lng]:Point):Point {
  const y = Math.asinh(Math.tan(Math.max(-85,Math.min(85,lat))*Math.PI/180))
  return [(180+lng)/360, (1-y/Math.PI)/2]
}
function unproject(x:number,y:number):Point {
  return [Math.atan(Math.sinh(Math.PI*(1-2*y)))*180/Math.PI,Math.max(-180,Math.min(180,x*360-180))]
}
function ImageMap({online,path,pins,pick,busy,focus}:Props) {
  function initialView(){
    if(focus)return {center:focus,zoom:14}
    const points=path.length>1?path:pins.filter(p=>p.label==="A"||p.label==="B").map(p=>p.point)
    if(points.length<2)return {center:points[0] || [13.02,78.94] as Point,zoom:8}
    const {south,north,east,west}=bounds(points)
    const [l,t]=project([north,west]),[r,b]=project([south,east])
    const zoom=Math.floor(Math.log2(Math.min(810/(r-l),600/(b-t))/256))
    return {center:unproject((l+r)/2,(t+b)/2),zoom:Math.max(4,Math.min(16,zoom))}
  }
  const [view,setView]=useState(initialView)
  const [loaded,setLoaded]=useState("")
  const [error,setError]=useState(false)
  const drag=useRef<Point|null>(null)
  const [cx,cy]=project(view.center)
  const scale=256*2**view.zoom
  useEffect(()=>{
    setView(initialView())
  },[path,focus])
  function pixel(p:Point):Point {
    const [x,y]=project(p)
    return [480+(x-cx)*scale,400+(y-cy)*scale]
  }
  function point(event:React.PointerEvent<SVGSVGElement>):Point {
    const pt=new DOMPoint(event.clientX,event.clientY).matrixTransform(event.currentTarget.getScreenCTM()!.inverse())
    return [pt.x,pt.y]
  }
  const url=api+"/api/v1/map?lat="+view.center[0].toFixed(6)+"&lng="+view.center[1].toFixed(6)+"&zoom="+view.zoom
  return <>
    <svg viewBox="0 0 960 800" className="w-full h-full touch-none cursor-crosshair" aria-label="Route overview"
      onPointerDown={e=>{drag.current=point(e);e.currentTarget.setPointerCapture(e.pointerId)}}
      onPointerUp={e=>{
        const start=drag.current
        drag.current=null
        if (!start || busy) return
        const [x,y]=point(e)
        if(Math.hypot(x-start[0],y-start[1])>8) {
          setView({...view,center:unproject(cx+(start[0]-x)/scale,cy+(start[1]-y)/scale)})
        } else if(x>=0 && x<=960 && y>=0 && y<=800) pick(unproject(cx+(x-480)/scale,cy+(y-400)/scale))
      }}>
      <rect width="960" height="800" fill="#1e293b"/>
      {online && <image href={url} width="960" height="800" onLoad={()=>{setLoaded(url);setError(false)}} onError={()=>setError(true)}/>}
      {path.length>1 && <polyline points={path.map(p=>pixel(p).join(",")).join(" ")} fill="none" stroke="#3657ef" strokeWidth="6"/>}
      {pins.map(({point:p,label,color})=><g key={label} transform={"translate("+pixel(p).join(" ")+")"}>
        {/^[0-9]+$/.test(label) && <circle className="charging-icon" r="25" fill="#59edc6"/>}
        <circle r="18" fill={color} stroke="white" strokeWidth="3"/>
        <text textAnchor="middle" y="6" fill="white" fontWeight="bold" fontSize="18">{label}</text>
      </g>)}
    </svg>
    <div className="absolute right-3 top-1/2 flex flex-col bg-slate-950 rounded-lg">
      {[1,-1].map(n=><button key={n} aria-label={n===1?"Zoom in":"Zoom out"} className="text-lg w-10 h-10" onClick={()=>setView({...view,zoom:Math.min(18,Math.max(4,view.zoom+n))})}>{n===1?"+":"−"}</button>)}
    </div>
    <p className="absolute bottom-3 left-3 rounded-lg px-2 py-1 text-xs bg-slate-950/90">{!online?"Offline sketch · no road data":error?"Map unavailable · check Mappls access":loaded!==url?"Loading Mappls preview…":"Mappls · drag to pan"}</p>
  </>
}
