import MapComponent from "@/components/Map";
import TripPlanner from "@/components/TripPlanner";

export default function Home() {
  return (
    <main className="flex-1 w-full h-screen p-4 flex gap-4 overflow-hidden relative">
      {/* Background ambient light */}
      <div className="absolute top-1/4 left-1/4 w-96 h-96 bg-indigo-500/20 rounded-full blur-[100px] pointer-events-none" />
      
      <TripPlanner />
      
      <div className="flex-1 relative">
        <MapComponent />
      </div>
    </main>
  );
}
