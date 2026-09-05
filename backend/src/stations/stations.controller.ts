import { Controller, Get, Query, ParseFloatPipe, ParseIntPipe, Optional } from '@nestjs/common';
import { StationsService } from './stations.service';

@Controller('stations')
export class StationsController {
  constructor(private readonly stationsService: StationsService) {}

  /**
   * GET /api/v1/stations/nearby?lat=13.08&lng=80.27&radius=10
   * Returns stations from our DB within `radius` km of the given coordinate.
   */
  @Get('nearby')
  findNearby(
    @Query('lat', ParseFloatPipe) lat: number,
    @Query('lng', ParseFloatPipe) lng: number,
    @Query('radius') radius?: string,
  ) {
    return this.stationsService.findNearby(lat, lng, radius ? parseFloat(radius) : 10);
  }

  /**
   * GET /api/v1/stations/search?lat=13.08&lng=80.27&radius=5000
   * Live search via Mappls Nearby API — for discovery, not stored results.
   */
  @Get('search')
  searchMappls(
    @Query('lat', ParseFloatPipe) lat: number,
    @Query('lng', ParseFloatPipe) lng: number,
    @Query('radius') radius?: string,
  ) {
    return this.stationsService.searchMapplsNearby(lat, lng, radius ? parseInt(radius) : 5000);
  }
}
