import { Module } from '@nestjs/common';
import { StationsController } from './stations.controller';
import { StationsService } from './stations.service';
import { SupabaseModule } from '../supabase/supabase.module';
import { MapplsModule } from '../mappls/mappls.module';

@Module({
  imports: [SupabaseModule, MapplsModule],
  controllers: [StationsController],
  providers: [StationsService],
  exports: [StationsService],
})
export class StationsModule {}
