import type { NextConfig } from "next";

const hosted = process.env.ZEON_STATIC_EXPORT === "1"
const config: NextConfig = {
  ...(hosted ? { output: "export" as const } : {}),
  poweredByHeader: false,
  headers: hosted ? undefined : async function () {
    return [{source:"/:path*", headers:[
      {key:"X-Frame-Options",value:"DENY"},
      {key:"Content-Security-Policy",value:"frame-ancestors 'none'; base-uri 'self'; object-src 'none'; form-action 'self'"},
      {key:"X-Content-Type-Options",value:"nosniff"},
      {key:"Referrer-Policy",value:"strict-origin-when-cross-origin"},
      {key:"Permissions-Policy",value:"camera=(), microphone=(), payment=()"}
    ]}]
  }
};
export default config;
