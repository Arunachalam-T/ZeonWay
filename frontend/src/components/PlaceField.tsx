"use client"

import { useEffect, useState } from "react"
import { MapPin, X } from "lucide-react"

import { call } from "./client"
export type Point = [number, number]
export type Place = {name: string, address?: string, pin?: string, point?: Point}
export type End = "origin" | "destination"

export function coordinate(text: string): Point | undefined {
  if (!/^\s*-?\d+(?:\.\d+)?\s*,\s*-?\d+(?:\.\d+)?\s*$/.test(text)) return
  return text.split(",").map(Number) as Point
}

type Props = {
  end: End, value: Place, selected: boolean, online: boolean,
  select: () => void, change: (place: Place) => void
}

export default function PlaceField({end, value, selected, online, select, change}: Props) {
  const [choices, setChoices] = useState<Place[]>([])
  const [note, setNote] = useState("")
  const [editing, setEditing] = useState(false)
  const query = value.name.trim()
  const label = end === "origin" ? "Origin" : "Destination"
  useEffect(() => {
    if (!online || !editing || value.pin || value.point || query.length < 3 || coordinate(query)) return
    const controller = new AbortController()
    const timer = setTimeout(async () => {
      try {
        const res = await call("/api/v1/places?q="+encodeURIComponent(query), {signal:controller.signal})
        if (!res.ok) throw Error()
        const data = await res.json()
        if (!controller.signal.aborted) {
          setChoices(data)
          setNote(data.length ? "" : "No matches. Try a wider area or choose on the map.")
        }
      } catch {
        if (!controller.signal.aborted) setNote("Search unavailable. Choose on the map.")
      }
    }, 450)
    return () => {clearTimeout(timer); controller.abort()}
  }, [query, online, editing, value.pin, value.point])

  function edit(name:string) {
    setChoices([])
    setNote("")
    setEditing(true)
    change({name})
  }

  return <div>
    <label className="block text-xs font-medium mb-1 text-slate-300" htmlFor={end}>{label}</label>
    <div className={"flex items-center rounded-xl bg-slate-950 border px-2 " + (selected ? "border-indigo-400" : "border-slate-700")}>
      <button type="button" title={"Pick "+label+" on map"} onClick={select} className="p-1 text-indigo-300"><MapPin size={17}/></button>
      <input id={end} autoComplete="off" maxLength={120}
        placeholder={online ? "Search a place or click the map" : "Latitude, longitude"}
        className="min-w-0 flex-1 bg-transparent text-sm py-3 px-2 outline-none"
        value={value.name} onFocus={e=>{select();e.target.select()}}
        onBlur={()=>setEditing(false)}
        onKeyDown={e=>{
          if(e.key==="Escape") setEditing(false)
          if(e.key==="Enter" && choices[0] && editing) {change(choices[0]);setEditing(false)}
        }}
        onChange={e=>edit(e.target.value)}/>
      {value.name && <button type="button" aria-label={"Clear "+label} onClick={()=>{edit("");document.getElementById(end)?.focus()}} className="p-1 text-slate-400"><X size={16}/></button>}
    </div>
    {editing && selected && !value.point && !value.pin && <>
      {choices.map(c=><button type="button" key={c.pin} className="w-full p-2 text-left rounded-lg hover:bg-indigo-900 text-sm border-b border-slate-700"
        onPointerDown={e=>e.preventDefault()} onClick={()=>{change(c);setEditing(false)}}>
        {c.name}<small className="block text-slate-400">{c.address}</small>
      </button>)}
      {note && <p className="text-xs mt-2 text-amber-200">{note}</p>}
    </>}
  </div>
}
