"use client";

import { useEffect, useRef, useState } from "react";
import { Loader2 } from "lucide-react";

declare global {
  interface Window {
    mappls: any;
  }
}

export default function MapComponent() {
  const mapRef = useRef<HTMLDivElement>(null);
  const [isLoaded, setIsLoaded] = useState(false);
  const mapInstance = useRef<any>(null);

  useEffect(() => {
    // Polling to check if Mappls SDK script has loaded from layout.tsx
    const checkInterval = setInterval(() => {
      if (window.mappls && window.mappls.Map && mapRef.current) {
        clearInterval(checkInterval);
        initMap();
      }
    }, 200);

    return () => clearInterval(checkInterval);
  }, []);

  const initMap = () => {
    if (!mapRef.current) return;
    
    mapInstance.current = new window.mappls.Map(mapRef.current.id, {
      center: [20.5937, 78.9629], // Center of India
      zoom: 4,
      zoomControl: true,
      location: true,
    });
    
    setIsLoaded(true);
  };

  return (
    <div className="relative w-full h-full rounded-2xl overflow-hidden border border-white/10 shadow-2xl bg-slate-900">
      {!isLoaded && (
        <div className="absolute inset-0 flex items-center justify-center bg-slate-900/50 backdrop-blur-sm z-10">
          <Loader2 className="w-8 h-8 animate-spin text-indigo-500" />
        </div>
      )}
      <div id="mappls-map" ref={mapRef} className="w-full h-full" />
    </div>
  );
}
