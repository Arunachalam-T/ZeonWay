"use client"

import { useState, useEffect, useMemo } from "react"
import { motion } from "framer-motion"
import { ArrowDownUp, Car, Zap } from "lucide-react"
import MapComponent, { Pin } from "./Map"
import { Battery } from "./Visuals"
import { call } from "./client"
import PlaceField, { coordinate, End, Place, Point } from "./PlaceField"

type Vehicle = { id:string, model_name:string, variant:string, real_world_range_km:number,connector_type?:string }
type Station = {id:string,name:string,latitude:number,longitude:number,distanceKm:number,status?:string,
  membershipRequired?:boolean,station_connectors?:{connector_type:string,power_kw:number,available_count?:number}[]}
type Result = {
  status:string, warnings:string[], distanceKm:number, drivingMinutes:number,
  chargingMinutes:number, totalMinutes:number, destinationSocPct:number, routePath:Point[],
  stops:{stationId:string, stationName:string, distanceKm:number, arrivalSocPct:number,
         latitude:number,longitude:number,targetSocPct:number,estimatedChargingMinutes:number}[]
}
const empty:Point[]=[]
const endpoints:End[]=["origin","destination"]
const initial = {
  origin:{name:"Chennai",point:[13.08,80.27] as Point},
  destination:{name:"Bengaluru",point:[12.97,77.59] as Point}
}
function payload(end:End,place:Place) {
  if(place.pin) return {[end+"Pin"]:place.pin}
  const point=place.point || coordinate(place.name)
  if(!point) throw Error("Select a suggested place, drop a pin or enter coordinates for "+end+".")
  return {[end+"Lat"]:point[0],[end+"Lng"]:point[1]}
}
function duration(value:number) {
  const minutes=Math.round(value)
  if (minutes < 60) return minutes+" min"
  return Math.floor(minutes/60)+" hr"+(minutes%60 ? " "+minutes%60+" min" : "")
}

export default function TripPlanner({mode}:{mode:string}) {
  const [vehicles,setVehicles]=useState<Record<string,Vehicle[]>>({})
  const [vehicle,setVehicle]=useState("")
  const [places,setPlaces]=useState<Record<End,Place>>(initial)
  const [active,setActive]=useState<End>("origin")
  const [soc,setSoc]=useState("80")
  const [reserve,setReserve]=useState("15")
  const [result,setResult]=useState<Result>()
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState("")
  const [nearby,setNearby]=useState<Station[]>()
  const [focus,setFocus]=useState<Point>()
  const [area,setArea]=useState<End>("origin")
  const online=mode==="mappls" || mode==="live"
  const path=result?.routePath || empty
  const pins=useMemo(()=>{
    const items:Pin[]=[]
    endpoints.forEach((end,i)=>{
      const place=places[end]
      const point=path.length ? path[i?path.length-1:0] : place.point || coordinate(place.name)
      if(point && Math.abs(point[0])<=90 && Math.abs(point[1])<=180)
        items.push({point,label:i?"B":"A",color:i?"#e11d48":"#2563eb"})
    })
    result?.stops.forEach((s,i)=>items.push({point:[s.latitude,s.longitude],label:String(i+1),color:"#047857"}))
    nearby?.forEach((s,i)=>items.push({point:[Number(s.latitude),Number(s.longitude)],label:"C"+(i+1),color:"#a16207"}))
    return items
  },[path,places,result,nearby])

  useEffect(()=>{
    async function load() {
      const response=await call("/api/v1/vehicles/grouped")
      if(!response.ok) throw Error()
      const data=await response.json()
      setVehicles(data)
      if(!Object.keys(data).length) setError("No active EVs. Check the vehicle catalog.")
      if(mode!=="live") setVehicle(data.Synthetic?.[0]?.id || "")
    }
    load().catch(()=>setError("Cannot load vehicles. Check the API and reload."))
  },[mode])

  type Saved={id:string,origin:Place,destination:Place,vehicle:string,soc:number,reserve:number}
  const [trips,setTrips]=useState<Saved[]>()
  const [saved,setSaved]=useState(false)
  const [recheck,setRecheck]=useState(false)
  const selectedEV=Object.values(vehicles).flat().find(v=>v.id===vehicle)
  const validCharge=[soc,reserve].every(value=>value!=="" && Number(value)>=0 && Number(value)<=100)
  const range=Number(selectedEV?.real_world_range_km)*Math.max(0,Number(soc)-Number(reserve))/100
  function clear() {setRecheck(false);setError("");setResult(undefined);setSaved(false);setNearby(undefined);setFocus(undefined)}
  function batteryChanged(){
    const update=Boolean(result)||recheck
    clear()
    setRecheck(update)
  }
  useEffect(()=>{
    if(!recheck || busy || trips || !validCharge || Number(soc)<Number(reserve))return
    const timer=window.setTimeout(()=>{void plan()},800)
    return ()=>window.clearTimeout(timer)
  },[recheck,busy,trips,soc,reserve,validCharge,places,vehicle,mode])
  async function discover(end:End) {
    setError("");setNearby(undefined);setArea(end)
    const point=path.length?path[end==="origin"?0:path.length-1]:places[end].point || coordinate(places[end].name)
    if(!point){setError("Optimize the route first to locate this place, or drop a map pin.");return}
    const plug=Object.values(vehicles).flat().find(v=>v.id===vehicle)?.connector_type
    setBusy(true)
    try{
      const res=await call("/api/v1/stations/nearby?lat="+point[0]+"&lng="+point[1]+"&radius=25")
      if(!res.ok) throw Error()
      const rows:Station[]=await res.json()
      const matches=rows.filter(s=>!["inactive","offline","unavailable"].includes(s.status || "") &&
        (!plug || s.station_connectors?.some(c=>c.connector_type===plug && c.available_count!==0))).slice(0,8)
      setNearby(matches)
      const first=matches[0]
      setFocus(first?[Number(first.latitude),Number(first.longitude)]:point)
    }catch{setError("Could not load nearby stations. Please retry.")}
    finally{setBusy(false)}
  }
  async function bookmarks(action:"save"|"list"|"remove",id=""){
    const place=(p:Place)=>p.pin?{name:p.name,pin:p.pin}:{name:p.name,point:p.point || coordinate(p.name)}
    setBusy(true);setError("")
    try{
      const res=await call("/api/v1/saved-trips"+(id?"/"+id+"/remove":""),action==="list"?{}:{
        method:"POST",headers:{"Content-Type":"application/json"},
        body:action==="save"?JSON.stringify({origin:place(places.origin),destination:place(places.destination),
          vehicle,soc:Number(soc),reserve:Number(reserve)}):undefined})
      if(!res.ok) throw Error(res.status===409?"Remove an older trip first.":"Saved trips unavailable. Please retry.")
      const data=await res.json()
      if(action==="list") setTrips(data)
      if(action==="save") setSaved(true)
      if(action==="remove") {setTrips(old=>old?.filter(t=>t.id!==id));setSaved(false)}
    }catch(e){setError(e instanceof Error?e.message:"Check your connection.")}
    finally{setBusy(false)}
  }
  function change(end:End,value:Place) {
    clear()
    setPlaces(old=>({...old,[end]:value}))
    if(end==="origin" && (value.pin || value.point)) setActive("destination")
  }
  function pick([lat,lng]:Point) {
    change(active,{name:lat.toFixed(5)+", "+lng.toFixed(5),point:[lat,lng]})
  }

  async function plan() {
    setBusy(true)
    clear()
    try {
      if(!vehicle || !soc || !reserve) throw Error("Choose an EV and enter both battery percentages.")
      const response=await call("/api/v1/trips/plan",{
        method:"POST",headers:{"Content-Type":"application/json"},
        body:JSON.stringify({...payload("origin",places.origin),...payload("destination",places.destination),
          evModelId:vehicle,initialSocPct:Number(soc),reserveSocPct:Number(reserve),optimizationMode:"speed"})
      })
      const data=await response.json()
      if(response.status===502 || response.status===504)
        throw Error("Directions unavailable. Retry Optimize Route or choose nearby points on the map.")
      if(!response.ok) throw Error(data.detail || "Planning failed. Please retry.")
      if(data.mode!==mode) throw Error("API mode changed. Reload the page.")
      setResult(data)
    } catch(e) {
      setError(e instanceof Error ? e.message : "Check API connectivity.")
    } finally {setBusy(false)}
  }

  return <>
    {trips && <dialog className="zeon-dialog" aria-label="Saved trips" ref={node=>{if(node&&!node.open)node.showModal()}} onCancel={()=>setTrips(undefined)}>
      <button className="float-right" onClick={()=>setTrips(undefined)}>Close</button>
      <h2>Saved trips</h2>
      <p>{trips.length?"Open a trip, then optimize again for fresh directions.":"Plan a route and choose Save trip to keep it here."}</p>
      {error && <p role="alert">{error}</p>}
      {trips.map(t=>{
        const car=Object.values(vehicles).flat().find(v=>v.id===t.vehicle)
        return <article key={t.id} className="border-t border-slate-600 py-4">
          <strong>{t.origin.name} → {t.destination.name}</strong>
          <p>{car?car.model_name+" "+car.variant:"Vehicle unavailable"} · {t.soc}% start · {t.reserve}% reserve</p>
          <button disabled={busy||!car} onClick={()=>{
            clear();setPlaces({origin:t.origin,destination:t.destination});setVehicle(t.vehicle)
            setSoc(String(t.soc));setReserve(String(t.reserve));setTrips(undefined)
          }}>Open trip</button>
          <button className="float-right" disabled={busy} onClick={()=>{if(confirm("Remove this saved trip?"))bookmarks("remove",t.id)}}>Remove</button>
        </article>
      })}
    </dialog>}
    <motion.div initial={{x:-150,opacity:0}} animate={{x:0,opacity:1}}
      className="order-2 md:order-1 w-full md:w-96 h-[48dvh] md:h-full shrink-0 overflow-y-auto rounded-2xl bg-slate-900 border border-white/10 p-4 md:p-5 space-y-4">
      <div>
        {mode==="live" && <button disabled={busy} className="float-right text-teal-300 text-sm py-1" onClick={()=>bookmarks("list")}>Saved trips</button>}
        <h1 className="text-2xl font-bold text-teal-200">Plan your trip</h1>
        <p className="text-xs text-slate-300 mt-1">{mode==="offline"?"Offline demo · synthetic vehicles and stations":mode==="mappls"?"Mappls roads · synthetic EV and charging stops":mode?"Mappls roads · catalog stations":"Loading…"}</p>
      </div>
      <fieldset disabled={busy} className="space-y-3">
        {endpoints.map(end=><div key={end} className="relative">
          <PlaceField end={end} selected={active===end} value={places[end]} select={()=>setActive(end)}
            online={online} change={place=>change(end,place)}/>
          {end==="origin" && <button type="button" aria-label="Swap locations" onClick={()=>{
            clear();setPlaces({origin:places.destination,destination:places.origin})
          }} className="absolute -bottom-7 right-1 rounded-full p-1.5 bg-slate-700 z-10"><ArrowDownUp size={14}/></button>}
        </div>)}
        <label className="block">
          <span className="text-xs text-slate-300 flex gap-2 mb-1"><Car size={15}/> My vehicle</span>
          <select value={vehicle} onChange={e=>{clear();setVehicle(e.target.value)}}
            className="w-full bg-slate-950 border border-slate-700 rounded-lg p-3 text-sm">
            <option value="">Select your EV…</option>
            {Object.entries(vehicles).map(([manufacturer,models])=>
              <optgroup key={manufacturer} label={manufacturer}>
                {models.map(m=><option key={m.id} value={m.id}>{m.model_name} {m.variant} · {m.real_world_range_km} km</option>)}
              </optgroup>)}
          </select>
        </label>
        <div className="flex gap-3 text-xs text-slate-300" onChange={batteryChanged}>
          <label htmlFor="charge-number">Initial charge %
            <input className="mt-1 w-full rounded-lg bg-slate-950 p-3 text-sm text-white" id="charge-number" type="number" min="0" max="100" value={soc} onChange={e=>setSoc(e.target.value)}/>
            <input type="range" aria-label="Initial charge slider" className="battery" min="0" max="100" style={{background:'linear-gradient(to right,#59edc6 '+Number(soc)+'%,#314052 0)'}} value={soc || 0} onChange={e=>setSoc(e.target.value)}/>
          </label>
          <label htmlFor="reserve-number">Reserve %
            <input className="mt-1 w-full rounded-lg bg-slate-950 p-3 text-sm text-white" id="reserve-number" type="number" min="0" max="100" value={reserve} onChange={e=>setReserve(e.target.value)}/>
            <input type="range" aria-label="Reserve slider" className="battery" min="0" max="100" style={{background:'linear-gradient(to right,#59edc6 '+Number(reserve)+'%,#314052 0)'}} value={reserve || 0} onChange={e=>setReserve(e.target.value)}/>
          </label>
        </div>
      </fieldset>
      {validCharge && <Battery charge={Number(soc)} reserve={Number(reserve)}/>}
      {selectedEV && <p aria-live="polite" className="text-xs text-teal-200">
        {!validCharge?"Enter both percentages from 0 to 100.":Number(soc)<Number(reserve)?"Starting charge is below your reserve.":<>
          Estimated range before reserve: {range.toFixed(1)} km
          {recheck && " · Updating charging stops…"}
        </>}
      </p>}
      <button onClick={plan} disabled={busy || !mode} className="w-full bg-teal-300 text-slate-950 hover:bg-teal-200 disabled:opacity-60 font-semibold py-3 rounded-xl flex items-center justify-center gap-2">
        <Zap size={18}/> {busy?"Finding route…":"Optimize Route"}
      </button>
      {error && <p role="alert" className="text-rose-300">{error}</p>}
      {mode==="live" && <details className="text-sm rounded-xl bg-slate-800 p-3">
        <summary className="cursor-pointer text-teal-200">Nearby chargers</summary>
        <div className="flex justify-between my-3">
          {endpoints.map(end=><button key={end} disabled={busy} onClick={()=>discover(end)} className="bg-slate-950 rounded-lg p-2">
            Near {end==="origin"?"start":"destination"}</button>)}
        </div>
        {nearby && <>
          <p className="text-xs text-slate-300">{nearby.length} shown within 25 km of {area}. Straight-line distances. Verify access and availability.</p>
          {nearby.map((s,i)=><button className="block w-full text-left py-2 border-b border-slate-600" key={s.id}
            onClick={()=>setFocus([Number(s.latitude),Number(s.longitude)])}>
            <strong className="text-amber-200">C{i+1} · {s.name}</strong>
            <span className="block text-xs">{s.distanceKm} km · {s.station_connectors?.map(c=>c.connector_type+" "+c.power_kw+" kW").join(", ") || "Plug unknown"}{s.membershipRequired?" · Membership required":""}</span>
          </button>)}
          <p className="text-xs my-2 text-slate-400">Includes Open Charge Map Contributors (CC BY 4.0), operator and catalog listings.</p>
          <button onClick={()=>{setNearby(undefined);setFocus(undefined)}} className="text-teal-200">Clear chargers</button>
        </>}
      </details>}
      {result && <section aria-live="polite" className="space-y-3 text-sm">
        {result.status==="ok" ? <>
          {mode==="live" && <button disabled={busy||saved} className="border border-teal-300 rounded-lg p-2 text-teal-200" onClick={()=>bookmarks("save")}>{saved?"Trip saved":"Save trip"}</button>}
          <h2 className="text-lg font-semibold">Estimated {result.distanceKm.toFixed(1)} km · {duration(result.totalMinutes)}</h2>
          <p>Drive {duration(result.drivingMinutes)} · Charge {duration(result.chargingMinutes)}</p>
          {!result.stops.length && <p>No charging needed</p>}
          {result.stops.map((s,i)=><div className="rounded-lg bg-slate-800 p-3" key={s.stationId}>
            <button className="float-right text-xs text-teal-200" onClick={()=>setFocus([s.latitude,s.longitude])}>Show on map</button>
            <strong className="text-emerald-300"><Zap aria-hidden className="inline charging-icon" size={16}/> {i+1}. {s.stationName} · km {Math.round(s.distanceKm)}</strong>
            <p>Arrive {s.arrivalSocPct.toFixed(1)}% → leave {s.targetSocPct.toFixed(1)}% · {duration(s.estimatedChargingMinutes)}</p>
          </div>)}
          <p className="text-emerald-300">Destination charge {result.destinationSocPct.toFixed(1)}%</p>
        </> : <p>{result.status==="search_limit"?"Search limit reached. Split this trip.":"No feasible plan among these stations. Check the range and station coverage below."}</p>}
        {result.warnings.map(w=><p key={w} className="text-xs text-slate-400">{w}</p>)}
      </section>}
    </motion.div>
    <div className="order-1 md:order-2 relative flex flex-1 min-h-0 min-w-0">
      <MapComponent pins={pins} path={path} focus={focus} active={active} online={online} busy={busy} choose={setActive} pick={pick}/>
      {focus && <button className="absolute top-16 left-3 rounded-lg text-xs p-2 bg-slate-950" onClick={()=>setFocus(undefined)}>Overview</button>}
      {result?.status==="ok" && <div className="absolute bottom-10 left-1/2 -translate-x-1/2 rounded-xl shadow-lg bg-slate-950/95 px-4 py-2 whitespace-nowrap pointer-events-none text-center text-sm">
        <strong>{duration(result.totalMinutes)} · {result.distanceKm.toFixed(1)} km</strong>
        <p className="text-xs text-emerald-300">{result.stops.length} charging stop{result.stops.length===1?"":"s"} · {result.destinationSocPct.toFixed(0)}% at arrival</p>
      </div>}
    </div>
  </>
}
