"use client"

import { Canvas, useFrame } from "@react-three/fiber"
import { RoundedBox } from "@react-three/drei"
import { useMemo, useRef } from "react"
import { Group, Shape, MathUtils } from "three"

type XYZ=[number,number,number]
const paint="#55c6c5", graphite="#122432", glass="#163847"

function Panel({at,size,tone,r=.035,tilt=0,light=false}:{at:XYZ,size:XYZ,tone:string,r?:number,tilt?:number,light?:boolean}){
  return <RoundedBox args={size} position={at} rotation-z={tilt} radius={r} smoothness={2}>
    {light?<meshBasicMaterial color={tone} toneMapped={false}/>:<meshStandardMaterial color={tone} roughness={.32} metalness={.28}/>}
  </RoundedBox>
}

function Wheel({x,side}:{x:number,side:number}){
  const hub=useRef<Group>(null)
  useFrame((_,dt)=>{if(hub.current)hub.current.rotation.z-=Math.min(dt,.06)*5.4})
  return <group position={[x,.427,side*.835]}>
    <mesh rotation-x={Math.PI/2}><cylinderGeometry args={[.425,.425,.32,40]}/><meshStandardMaterial color="#08121d"/></mesh>
    <group ref={hub} position-z={side*.17}>
      <mesh><torusGeometry args={[.31,.022,8,40]}/><meshStandardMaterial color="#9bb9bc"/></mesh>
      {Array.from({length:6},(_,i)=><group key={i} rotation-z={i*Math.PI/3}>
        <mesh position-y={.166} rotation-z={-.21}><boxGeometry args={[.085,.255,.035]}/><meshStandardMaterial color="#bbd9d8" metalness={.5}/></mesh>
      </group>)}
      <mesh rotation-x={Math.PI/2}><cylinderGeometry args={[.085,.085,.07,16]}/><meshStandardMaterial color={paint}/></mesh>
    </group>
  </group>
}

function SUV(){
  const cabin=useMemo(()=>new Shape().moveTo(-1.96,1).lineTo(-1.49,1.65).lineTo(.42,1.65).lineTo(1.24,1).closePath(),[])
  return <group>
    <Panel at={[0,.62,0]} size={[4.48,.46,1.91]} tone={graphite} r={.16}/>
    <Panel at={[0,.91,0]} size={[4.5,.62,1.88]} tone={paint} r={.18}/>
    <Panel at={[-.48,1.16,0]} size={[3.36,.245,1.86]} tone={paint} r={.1}/>
    <mesh position-z={-.77}>
      <extrudeGeometry args={[cabin,{depth:1.54,bevelThickness:.08,bevelSize:.045,bevelSegments:4}]}/>
      <meshStandardMaterial color={glass} metalness={.34} roughness={.15}/>
    </mesh>
    <Panel at={[-.53,1.708,0]} size={[2.13,.095,1.7]} tone={graphite}/>
    <Panel at={[2.23,.96,0]} size={[.06,.18,1.67]} tone={graphite}/>
    <Panel at={[2.267,1.01,0]} size={[.024,.027,1.56]} tone="#bbfffe" r={.009} light/>
    <Panel at={[2.24,.63,0]} size={[.06,.21,1.55]} tone="#08111b"/>
    {[-1,1].map(s=><group key={s}>
      <Wheel x={-1.43} side={s}/><Wheel x={1.43} side={s}/>
      <Panel at={[-.28,1.47,s*.853]} size={[.096,.46,.034]} tone={graphite} r={.01} tilt={-.12}/>
      <Panel at={[.72,1.47,s*.846]} size={[.066,.73,.052]} tone={graphite} tilt={.91}/>
      <Panel at={[.72,1.29,s*.971]} size={[.235,.13,.24]} tone={graphite}/>
      <Panel at={[0,.58,s*.951]} size={[1.95,.038,.018]} tone="#adcbd0" r={.008}/>
      {[-1.06,-.08].map(x=><Panel key={x} at={[x,1.065,s*.94]} size={[.19,.032,.024]} tone={graphite} r={.01}/>)}
      <Panel at={[2.216,.99,s*.677]} size={[.115,.1,.375]} tone="#f2ffff" light/>
      <Panel at={[-2.176,1,s*.78]} size={[.14,.085,.29]} tone="#ff5454" light/>
      <pointLight position={[2.48,.9,s*.68]} color="#84ffff" intensity={1.7} distance={2.6}/>
      <mesh position={[2.26,.985,s*.67]} rotation-z={Math.PI/2}>
        <sphereGeometry args={[.1,12,10]}/><meshBasicMaterial color="#adffff" transparent opacity={.24}/>
      </mesh>
    </group>)}
  </group>
}

function Highway(){
  const marks=useRef<Group>(null)
  useFrame(({camera,pointer,clock},dt)=>{
    const easing=1-Math.exp(-3*dt)
    camera.position.x=MathUtils.lerp(camera.position.x,5+pointer.x*2.1,easing)
    camera.position.y=MathUtils.lerp(camera.position.y,2.5+pointer.y*.65,easing)
    camera.lookAt(0,.85,0)
    if(marks.current)marks.current.position.x=-(clock.elapsedTime*2.3)%4
  })
  return <>
    <hemisphereLight args={["#ddfaff","#78879d",1.65]}/>
    <directionalLight position={[3,7,5]} intensity={2.2}/>
    <directionalLight position={[-4,2,-5]} intensity={3} color="#ffba89"/>
    <mesh rotation-x={-Math.PI/2}><planeGeometry args={[60,6]}/><meshStandardMaterial color="#1c3040"/></mesh>
    <mesh rotation-x={-Math.PI/2} position-y={.008} scale={[2.55,1.24,1]}><circleGeometry args={[1,48]}/><meshBasicMaterial color="#091621"/></mesh>
    <group ref={marks}>
      {Array.from({length:15},(_,i)=><mesh key={i} position={[i*4-26,.01,1.85]}>
        <boxGeometry args={[1.9,.01,.07]}/><meshBasicMaterial color="#b2ced0"/>
      </mesh>)}
    </group>
    <mesh position={[0,.01,-1.8]}><boxGeometry args={[60,.018,.06]}/><meshBasicMaterial color="#76efcf"/></mesh>
    <SUV/>
  </>
}

export default function DriveScene({paused}:{paused:boolean}){
  return <Canvas frameloop={paused?"demand":"always"} camera={{position:[5,2.5,7.7],fov:25}} dpr={[1,1.4]} gl={{alpha:true,antialias:true,powerPreference:"low-power"}}>
    <Highway/>
  </Canvas>
}
