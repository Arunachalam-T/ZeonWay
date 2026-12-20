"use client"

import { useEffect, useState, type FormEvent } from "react"
import { ArrowRight, Eye, EyeOff, LockKeyhole, Mail, LogOut, ChevronDown, Zap, LoaderCircle } from "lucide-react"
import { motion } from "framer-motion"
import Link from "next/link"
import { call } from "./client"
import TripPlanner from "./TripPlanner"
import { DriveHero } from "./Visuals"
import { preloadMap } from "./Map"

type User = {email:string,expiresIn:number,name?:string}

function Brand() {
  return <span className="brand"><span><Zap size={21} fill="currentColor"/></span>ZeonWay</span>
}

export default function Account({signup=false}:{signup?:boolean}) {
  const [user,setUser]=useState<User>()
  const [mode,setMode]=useState("")
  const [loading,setLoading]=useState(true)
  const [busy,setBusy]=useState(false)
  const [visible,setVisible]=useState(false)
  const [notice,setNotice]=useState("")
  const [error,setError]=useState("")
  const [google,setGoogle]=useState(false)
  const [recovery,setRecovery]=useState<"request"|"reset"|"confirm"|null>(null)
  const [code,setCode]=useState("")
  const [profile,setProfile]=useState(false)
  const [name,setName]=useState("")

  useEffect(()=>{
    if(location.hash.includes("access_token=") || location.hash.includes("error=")){
      const failed=location.hash.includes("error=")
      history.replaceState(null,"",location.pathname)
      if(failed) setError("This confirmation link could not be used. Check your email for the latest link.")
      else setNotice("Email confirmed. Sign in to continue.")
    }
    let active=true
    async function check(){
      try {
        const health=await call("/health")
        if(!health.ok) throw Error()
        const info=await health.json()
        if(!active)return
        setMode(info.mode)
        if(info.mode==="offline"){
          if(active) setUser({email:"Offline demo",expiresIn:0})
          return
        }
        const authCode=new URLSearchParams(location.search).get("code")
        if(authCode){
          const flow=await (await call("/api/v1/auth/flow")).json()
          if(!active) return
          history.replaceState(null,"",location.pathname)
          if(flow.kind==="recover"){
            setCode(authCode);setRecovery("reset");return
          }
          if(flow.kind!=="google"){
            setError("Open the latest link in the browser where you requested it.");return
          }
          const completed=await call("/api/v1/auth/google/finish",{method:"POST",
            headers:{"Content-Type":"application/json"},body:JSON.stringify({code:authCode})})
          if(!completed.ok){setError("Google sign-in failed. Please try again.");return}
        }
        const res=await call("/api/v1/auth/session")
        if(res.ok){
          const data=await res.json()
          if(active) setUser(data)
        } else if(res.status!==401) throw Error()
        else call("/api/v1/auth/providers").then(r=>r.json()).then(d=>{if(active)setGoogle(d.google===true)}).catch(()=>{})
      } catch {
        if(active) setError("Cannot reach ZeonWay. Check your connection and reload.")
      } finally {if(active) setLoading(false)}
    }
    check()
    return ()=>{active=false}
  },[])

  useEffect(()=>{
    if(!user || user.email==="Offline demo") return
    function expire() {window.location.replace("/login")}
    const timer=setTimeout(expire,user.expiresIn*1000)
    const sync=(event:StorageEvent)=>{if(event.key==="zeon-signout") expire()}
    window.addEventListener("storage",sync)
    window.addEventListener("zeon-expired",expire)
    return ()=>{
      clearTimeout(timer)
      window.removeEventListener("storage",sync)
      window.removeEventListener("zeon-expired",expire)
    }
  },[user])

  async function accountAction(action:string,body:object){
    setBusy(true);setError("");setNotice("")
    try{
      const response=await call("/api/v1/auth/"+action,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)})
      const data=await response.json()
      if(!response.ok){setError(data.detail || "Please retry.");return}
      if(action==="google"){location.assign(data.url);return}
      if(action==="profile"){
        setUser(current=>current?{...current,name:data.name}:current)
        setProfile(false);return
      }
      setNotice(data.message)
      if(action==="reset"){setRecovery(null);setCode("")}
    }catch{setError("Unable to reach the account service. Please retry.")}
    finally{setBusy(false)}
  }

  async function submit(event:FormEvent<HTMLFormElement>){
    event.preventDefault()
    const form=event.currentTarget
    const fields=new FormData(form)
    const password=String(fields.get("password"))
    setNotice("");setError("")
    if(recovery==="request") return accountAction("recover",{email:String(fields.get("email")).trim()})
    if(recovery==="confirm") return accountAction("resend",{email:String(fields.get("email")).trim()})
    if((signup || recovery==="reset") && password!==fields.get("repeat")) {setError("Passwords do not match.");return}
    if(recovery==="reset") return accountAction("reset",{code,password})
    if(!signup && mode!=="offline")preloadMap()
    setBusy(true)
    try {
      const res=await call("/api/v1/auth/"+(signup?"signup":"login"),{
        method:"POST",headers:{"Content-Type":"application/json"},
        body:JSON.stringify({email:String(fields.get("email")).trim(),password})})
      const data=await res.json()
      if(!res.ok){setError(data.detail || "Please try again.");return}
      form.reset()
      if(signup) setNotice(data.message)
      else {
        const verified=await call("/api/v1/auth/session")
        if(!verified.ok){setError("Session unavailable. Enable cookies and try again.");return}
        setUser(await verified.json())
        history.replaceState(null,"","/")
      }
    } catch {setError("Cannot connect to the account service. Please retry.")}
    finally {setBusy(false)}
  }

  async function signOut(){
    setBusy(true)
    try {
      const res=await call("/api/v1/auth/logout",{method:"POST"})
      if(!res.ok) throw Error()
      try {localStorage.setItem("zeon-signout",String(Date.now()))} catch {}
      window.location.replace("/login")
    } catch {setError("Sign out failed. Check your connection and retry.");setBusy(false)}
  }

  if(loading) return <div className="grid h-[100dvh] place-items-center"><LoaderCircle className="animate-spin text-teal-300" aria-label="Connecting"/></div>
  if(user) return <div className="workspace">
    <header><Brand/>{user.email==="Offline demo"?<span>Offline demo</span>:
      <details className="account-menu"><summary><span>{(user.name || user.email).charAt(0).toUpperCase()}</span><span className="truncate max-w-44 hidden sm:block">{user.name || user.email}</span><ChevronDown size={15}/></summary>
        <div><small>{user.email}</small>
          <button onClick={e=>{e.currentTarget.closest("details")?.removeAttribute("open");setName(user.name || "");setError("");setProfile(true)}}>Edit profile</button>
          <button disabled={busy} onClick={signOut}><LogOut size={16}/> Sign out</button></div>
      </details>}
    </header>
    {profile && <dialog ref={node=>{if(node && !node.open)node.showModal()}} onCancel={()=>setProfile(false)} aria-label="Edit profile" className="zeon-dialog">
      <form onSubmit={e=>{e.preventDefault();accountAction("profile",{name})}}>
        <h2>Edit profile</h2><p>{user.email}</p>
        <label>Display name<div className="field"><input required value={name} maxLength={60} onChange={e=>setName(e.target.value)}/></div></label>
        {error && <p role="alert" className="text-rose-300">{error}</p>}
        <button className="go" disabled={busy}>Save changes</button>
        <button type="button" onClick={()=>{setProfile(false);setError("")}}>Cancel</button>
      </form>
    </dialog>}
    {!profile && error && <p role="alert" className="text-rose-300">{error}</p>}
    <main className="flex w-full flex-1 min-h-0 p-2 md:p-4 gap-3 flex-col md:flex-row overflow-hidden"><TripPlanner mode={mode}/></main>
  </div>

  return <main className="entry">
    <section className="landscape">
      <Brand/>
      <div className="tagline"><span>EV TRIP PLANNER</span>
        <h2>Every charge.<br/>Every turn.</h2>
        <p>Plan your drive across India with charging stops matched to your EV.</p>
      </div>
      <div className="night-road" aria-hidden="true"/>
      <DriveHero/>
    </section>
    <section className="form-panel">
      <motion.div initial={{opacity:0,y:10}} animate={{opacity:1,y:0}} className="account-box">
        {recovery ? <>
          <button onClick={()=>{setRecovery(null);setError("");setNotice("");setCode("")}} className="text-teal-300 mb-6">← Back to sign in</button>
          <h1>{recovery==="reset"?"Choose a password":recovery==="confirm"?"Resend confirmation":"Reset your password"}</h1>
          <p>{recovery==="reset"?"Use at least 12 characters.":recovery==="confirm"?"Enter the email used to create your account.":"Open the email link in this browser to continue."}</p>
          <form onSubmit={submit}>
            {recovery!=="reset"?<label>Email address<div className="field"><input type="email" name="email" required autoComplete="email"/></div></label>:<>
              <label>New password<div className="field"><input name="password" type="password" required minLength={12} maxLength={128} autoComplete="new-password"/></div></label>
              <label>Confirm password<div className="field"><input name="repeat" type="password" required maxLength={128} autoComplete="new-password"/></div></label></>}
            {notice && <p role="status">{notice}</p>}{error && <p role="alert">{error}</p>}
            <button className="go" disabled={busy}>{recovery==="reset"?"Update password":recovery==="confirm"?"Send confirmation link":"Send reset link"}</button>
          </form>
        </>:<>
        <nav aria-label="Account"><Link href="/login" aria-current={!signup?"page":undefined}>Sign in</Link>
          <Link href="/signup" aria-current={signup?"page":undefined}>Create account</Link></nav>
        <h1>{signup?"Create your account":"Welcome back"}</h1>
        <p>{signup?"Use your email to get started with ZeonWay.":"Sign in to plan your next drive."}</p>
        <form onSubmit={submit}>
          <label htmlFor="email">Email address</label>
          <div className="field"><Mail size={18}/><input required id="email" name="email" autoComplete="email" type="email" placeholder="you@example.com" maxLength={254}/></div>
          <label htmlFor="password">Password</label>
          <div className="field"><LockKeyhole size={18}/><input required id="password" name="password" type={visible?"text":"password"} autoComplete={signup?"new-password":"current-password"} minLength={signup?12:1} maxLength={128} placeholder={signup?"At least 12 characters":"Your password"}/>
            <button type="button" aria-label={visible?"Hide password":"Show password"} onClick={()=>setVisible(!visible)}>{visible?<EyeOff size={18}/>:<Eye size={18}/>}</button>
          </div>
          {signup && <><label htmlFor="repeat">Confirm password</label><div className="field"><LockKeyhole size={18}/><input required id="repeat" name="repeat" type={visible?"text":"password"} autoComplete="new-password" placeholder="Repeat password" maxLength={128}/></div></>}
          {error && <p role="alert">{error}</p>}
          {notice && <p role="status">{notice}</p>}
          <button type="submit" className="go" disabled={busy}>{busy?<LoaderCircle className="animate-spin" size={20}/>:<>{signup?"Create account":"Sign in"} <ArrowRight size={18}/></>}</button>
        </form>
        {!signup && <button className="text-teal-300 mb-4" onClick={()=>{setRecovery("request");setNotice("");setError("")}}>Forgot password?</button>}
        <button className="block text-teal-300 mb-4" disabled={busy} onClick={()=>{setRecovery("confirm");setNotice("");setError("")}}>Resend confirmation email</button>
        <button className="w-full p-3 rounded-xl border border-slate-600 disabled:text-slate-400 hover:enabled:bg-slate-800" disabled={!google || busy} onClick={()=>accountAction("google",{})}>
          {google?"Continue with Google":"Google sign-in unavailable"}
        </button>
        <footer>{signup?"Already registered?":"New to ZeonWay?"} <Link href={signup?"/login":"/signup"}>{signup?"Sign in":"Create an account"}</Link></footer>
        </>}
      </motion.div>
    </section>
  </main>
}
