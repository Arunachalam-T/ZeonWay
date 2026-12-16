"use client"

import dynamic from "next/dynamic"
import { Component, useEffect, useState, type ReactNode } from "react"

const Drive=dynamic(()=>import("./DriveScene"),{ssr:false})

class GraphicsBoundary extends Component<{children:ReactNode}>{
  state={failed:false}
  static getDerivedStateFromError(){return {failed:true}}
  render(){return this.state.failed?null:this.props.children}
}

function supported(){
  try{
    const gl=document.createElement("canvas").getContext("webgl2")
    gl?.getExtension("WEBGL_lose_context")?.loseContext()
    return Boolean(gl)
  }catch{return false}
}

export function DriveHero(){
  const [show,setShow]=useState(false)
  const [paused,setPaused]=useState(false)
  useEffect(()=>{
    const mq=matchMedia("(min-width: 781px) and (prefers-reduced-motion: no-preference)")
    let capable:boolean|undefined
    function update(){
      if(mq.matches && capable===undefined)capable=supported()
      setShow(mq.matches && Boolean(capable) && !document.hidden)
    }
    update()
    mq.addEventListener("change",update)
    document.addEventListener("visibilitychange",update)
    return ()=>{mq.removeEventListener("change",update);document.removeEventListener("visibilitychange",update)}
  },[])
  if(!show)return null
  return <GraphicsBoundary><div className="drive-hero">
    <div className="drive-stage" aria-hidden="true"><Drive paused={paused}/></div>
    <button type="button" className="drive-toggle" onClick={()=>setPaused(!paused)}>{paused?"Resume drive":"Pause drive"}</button>
  </div></GraphicsBoundary>
}

export function Battery({charge,reserve}:{charge:number,reserve:number}){
  const color=charge<=reserve?"#fb7185":charge-reserve<20?"#fbbf24":"#5cf1c7"
  return <div className="pack-row">
    <div className="power-pack" role="meter" aria-label="Starting battery" aria-valuemin={0} aria-valuemax={100} aria-valuenow={charge}>
      <div className="pack-fill" style={{width:charge+"%",backgroundColor:color}}/>
      <div className="pack-cells"/>
      <span style={{left:reserve+"%"}}/>
    </div>
    <strong style={{color}}>{charge}%</strong>
    <small>{reserve}% reserve</small>
  </div>
}
