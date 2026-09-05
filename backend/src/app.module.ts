import { Module } from '@nestjs/common';
import { ConfigModule } from '@nestjs/config';
import { SupabaseModule } from './supabase/supabase.module';
import { MapplsModule } from './mappls/mappls.module';
import { VehiclesModule } from './vehicles/vehicles.module';
import { StationsModule } from './stations/stations.module';
import { TripsModule } from './trips/trips.module';

@Module({
  imports: [
    // Load .env from the root ZeonWay folder (one level up from backend/)
    ConfigModule.forRoot({
      isGlobal: true,
      envFilePath: '../.env',
    }),
    SupabaseModule,
    MapplsModule,
    VehiclesModule,
    StationsModule,
    TripsModule,
  ],
})
export class AppModule {}
