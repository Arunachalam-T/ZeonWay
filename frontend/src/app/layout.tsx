import type { Metadata } from "next";
import "./globals.css"

export const metadata: Metadata = {
  title: "ZeonWay",
  description: "EV trip planner",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className="h-full antialiased dark"
    >
      <head><link rel="preconnect" href="https://apis.mappls.com"/></head>
      <body className="min-h-full flex flex-col bg-slate-950 text-white selection:bg-indigo-500/30">
        {children}
      </body>
    </html>
  );
}
