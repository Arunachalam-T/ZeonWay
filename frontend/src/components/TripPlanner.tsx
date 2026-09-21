"use client";

import { useState, useEffect } from "react";
import { motion } from "framer-motion";
import { Car, MapPin, Navigation, Zap } from "lucide-react";

export default function TripPlanner() {
  const [vehicles, setVehicles] = useState<any>({});
  const [selectedVehicle, setSelectedVehicle] = useState("");
  const [origin, setOrigin] = useState("");
  const [destination, setDestination] = useState("");

  useEffect(() => {
    // Fetch grouped vehicles from our NestJS backend
    fetch(`${process.env.NEXT_PUBLIC_API_URL || "http://localhost:3000"}/api/v1/vehicles/grouped`)
      .then((res) => res.json())
      .then((data) => {
        if (data) {
          setVehicles(data);
        }
      })
      .catch((err) => console.error("Failed to fetch vehicles", err));
  }, []);

  return (
    <motion.div 
      initial={{ x: -300, opacity: 0 }}
      animate={{ x: 0, opacity: 1 }}
      transition={{ type: "spring", stiffness: 100, damping: 20 }}
      className="w-96 flex-shrink-0 bg-slate-900/80 backdrop-blur-xl border border-white/10 rounded-2xl p-6 shadow-2xl flex flex-col gap-6 h-full"
    >
      <div>
        <h1 className="text-2xl font-bold bg-gradient-to-r from-indigo-400 to-purple-400 bg-clip-text text-transparent">
          ZeonWay Planner
        </h1>
        <p className="text-sm text-slate-400 mt-1">Intelligent EV Route Optimizer</p>
      </div>

      <div className="space-y-4 flex-1">
        {/* Vehicle Selection */}
        <div className="space-y-2">
          <label className="text-xs font-semibold text-slate-300 uppercase tracking-wider flex items-center gap-2">
            <Car size={14} /> My Vehicle
          </label>
          <select 
            value={selectedVehicle}
            onChange={(e) => setSelectedVehicle(e.target.value)}
            className="w-full bg-slate-950 border border-slate-800 rounded-lg p-3 text-sm text-white focus:outline-none focus:ring-2 focus:ring-indigo-500/50 appearance-none"
          >
            <option value="">Select your EV...</option>
            {Object.entries(vehicles).map(([manufacturer, models]) => (
              <optgroup key={manufacturer} label={manufacturer}>
                {Array.isArray(models) && models.map((model: any) => (
                  <option key={model.id} value={model.id}>
                    {model.model_name} ({model.variant}) - {model.real_world_range_km}km
                  </option>
                ))}
              </optgroup>
            ))}
          </select>
        </div>

        {/* Origin */}
        <div className="space-y-2">
          <label className="text-xs font-semibold text-slate-300 uppercase tracking-wider flex items-center gap-2">
            <MapPin size={14} /> Origin
          </label>
          <input 
            type="text" 
            placeholder="e.g. Chennai, TN"
            value={origin}
            onChange={(e) => setOrigin(e.target.value)}
            className="w-full bg-slate-950 border border-slate-800 rounded-lg p-3 text-sm text-white focus:outline-none focus:ring-2 focus:ring-indigo-500/50 placeholder:text-slate-600"
          />
        </div>

        {/* Destination */}
        <div className="space-y-2">
          <label className="text-xs font-semibold text-slate-300 uppercase tracking-wider flex items-center gap-2">
            <Navigation size={14} /> Destination
          </label>
          <input 
            type="text" 
            placeholder="e.g. Bangalore, KA"
            value={destination}
            onChange={(e) => setDestination(e.target.value)}
            className="w-full bg-slate-950 border border-slate-800 rounded-lg p-3 text-sm text-white focus:outline-none focus:ring-2 focus:ring-indigo-500/50 placeholder:text-slate-600"
          />
        </div>
      </div>

      <button className="w-full bg-indigo-600 hover:bg-indigo-500 text-white font-semibold py-3 px-4 rounded-xl transition-all flex items-center justify-center gap-2 group">
        <Zap size={18} className="group-hover:text-yellow-300 transition-colors" />
        Optimize Route
      </button>
    </motion.div>
  );
}
