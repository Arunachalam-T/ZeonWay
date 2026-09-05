import { Body, Controller, Post } from '@nestjs/common';
import { TripsService } from './trips.service';
import { PlanTripDto } from './dto/plan-trip.dto';

@Controller('trips')
export class TripsController {
  constructor(private readonly tripsService: TripsService) {}

  /**
   * POST /api/v1/trips/plan
   * Body: PlanTripDto
   * Returns: { stops: ChargingStop[], warnings: string[] }
   */
  @Post('plan')
  plan(@Body() dto: PlanTripDto) {
    return this.tripsService.planTrip(dto);
  }
}
