import { Injectable, NotFoundException } from '@nestjs/common';
import { SupabaseService } from '../supabase/supabase.service';
import { PlanTripDto } from './dto/plan-trip.dto';

export interface ChargingStop {
  stationId: string;
  stationName: string;
  latitude: number;
  longitude: number;
  arrivalSocPct: number;    // SOC (%) when arriving at this station
  targetSocPct: number;     // SOC (%) to charge up to
  energyToChargeKwh: number;
  estimatedChargingMinutes: number;
  estimatedCostInr: number | null;
  reason: string;
}

@Injectable()
export class TripsService {
  constructor(private supabase: SupabaseService) {}

  /**
   * Core trip planner entry point.
   * Phase 3 MVP: returns a stub plan. The full optimizer will be built in Phase 4.
   */
  async planTrip(dto: PlanTripDto): Promise<{ stops: ChargingStop[]; warnings: string[] }> {
    // Fetch the EV model to get battery and range specs
    const { data: vehicle, error } = await this.supabase.db
      .from('ev_models')
      .select('*')
      .eq('id', dto.evModelId)
      .single();

    if (error || !vehicle) {
      throw new NotFoundException(`EV model not found: ${dto.evModelId}`);
    }

    const usableKwh: number = Number(vehicle.usable_battery_capacity_kwh);
    const rangeKm: number = vehicle.real_world_range_km;
    const currentKwh = (dto.initialSocPct / 100) * usableKwh;
    const reserveKwh = (dto.reserveSocPct / 100) * usableKwh;
    const availableKwh = currentKwh - reserveKwh;

    // kWh per km (energy consumption rate)
    const consumptionKwhPerKm = usableKwh / rangeKm;
    const maxRangeOnCurrentCharge = availableKwh / consumptionKwhPerKm;

    const warnings: string[] = [];

    // If the vehicle can make the trip on current charge, no stops needed
    if (maxRangeOnCurrentCharge >= dto.distanceKm) {
      return {
        stops: [],
        warnings: [
          `Vehicle can complete this ${dto.distanceKm}km trip on current charge ` +
          `(${dto.initialSocPct}% SOC, max available range: ${maxRangeOnCurrentCharge.toFixed(0)}km)`,
        ],
      };
    }

    warnings.push(
      `Full optimizer not yet built. This is a placeholder response. ` +
      `EV: ${vehicle.manufacturer} ${vehicle.model_name} | ` +
      `Usable: ${usableKwh}kWh | Range: ${rangeKm}km | ` +
      `Available range: ${maxRangeOnCurrentCharge.toFixed(0)}km / ${dto.distanceKm}km needed`,
    );

    return { stops: [], warnings };
  }
}
