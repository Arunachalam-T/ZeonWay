import { Module } from '@nestjs/common';
import { MapplsService } from './mappls.service';

@Module({
  providers: [MapplsService],
  exports: [MapplsService],
})
export class MapplsModule {}
