import { Injectable } from '@nestjs/common';
import { SupabaseService } from '../supabase/supabase.service';
import { MapplsService } from '../mappls/mappls.service';
import axios from 'axios';

@Injectable()
export class StationsService {
  constructor(
    private supabase: SupabaseService,
    private mappls: MapplsService,
  ) {}

  /**
   * Get stations near a coordinate from our Supabase database.
   * Uses a bounding-box query (cheaper than PostGIS for MVP).
   * radiusKm: search radius in km (default 10)
   */
  async findNearby(lat: number, lng: number, radiusKm = 10) {
    // Approximate degree offsets: 1° lat ≈ 111km, 1° lng ≈ 111km * cos(lat)
    const latDelta = radiusKm / 111;
    const lngDelta = radiusKm / (111 * Math.cos((lat * Math.PI) / 180));

    const { data, error } = await this.supabase.db
      .from('charging_stations')
      .select(
        `
        id, name, operator_name, latitude, longitude, address, city, state, status,
        station_connectors(connector_type, charging_type, power_kw, connector_count, available_count),
        station_prices(price_per_kwh, currency, pricing_type, price_confidence)
      `,
      )
      .gte('latitude', lat - latDelta)
      .lte('latitude', lat + latDelta)
      .gte('longitude', lng - lngDelta)
      .lte('longitude', lng + lngDelta);

    if (error) throw error;

    // Sort by straight-line distance (Haversine) in JS since we don't have PostGIS yet
    return (data ?? []).sort((a: any, b: any) => {
      const da = this.haversineKm(lat, lng, Number(a.latitude), Number(a.longitude));
      const db = this.haversineKm(lat, lng, Number(b.latitude), Number(b.longitude));
      return da - db;
    });
  }

  /**
   * Search Mappls Nearby Places API for EV charging stations.
   * Used to discover new stations not yet in our database.
   */
  async searchMapplsNearby(lat: number, lng: number, radiusMeters = 5000) {
    const headers = await this.mappls.authHeader();
    const resp = await axios.get(
      'https://atlas.mappls.com/api/places/nearby/json',
      {
        headers,
        params: {
          keywords: 'EV Charging Station',
          refLocation: `${lat},${lng}`,
          radius: radiusMeters,
        },
      },
    );
    return resp.data;
  }

  /** Haversine formula — straight-line distance in km between two lat/lng points */
  private haversineKm(lat1: number, lng1: number, lat2: number, lng2: number): number {
    const R = 6371;
    const dLat = ((lat2 - lat1) * Math.PI) / 180;
    const dLng = ((lng2 - lng1) * Math.PI) / 180;
    const a =
      Math.sin(dLat / 2) ** 2 +
      Math.cos((lat1 * Math.PI) / 180) *
        Math.cos((lat2 * Math.PI) / 180) *
        Math.sin(dLng / 2) ** 2;
    return R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  }
}
