const configured = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:3000"
export const api = configured === "same-origin" ? "" : typeof window !== "undefined" && location.hostname === "localhost" &&
  configured === "http://127.0.0.1:3000" ? "http://localhost:3000" : configured

export async function call(path:string, init:RequestInit={}) {
  const res = await fetch(api+path, {...init, credentials:"include", cache:"no-store",
    headers:{"X-ZeonWay":"1", ...init.headers}})
  if (res.status===401 && !path.startsWith("/api/v1/auth/")) {
    window.dispatchEvent(new Event("zeon-expired"))
  }
  return res
}
