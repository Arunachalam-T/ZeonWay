import { Controller, Get, Param, Query } from '@nestjs/common';
import { VehiclesService } from './vehicles.service';

@Controller('vehicles')
export class VehiclesController {
  constructor(private readonly vehiclesService: VehiclesService) {}

  /**
   * GET /api/v1/vehicles
   * GET /api/v1/vehicles?active=true
   * Returns all EV models, optionally filtered to active-only.
   */
  @Get()
  findAll(@Query('active') active?: string) {
    return this.vehiclesService.findAll(active === 'true');
  }

  /**
   * GET /api/v1/vehicles/grouped
   * Returns active EV models grouped by manufacturer — ideal for the picker dropdown.
   */
  @Get('grouped')
  findGrouped() {
    return this.vehiclesService.findGroupedByManufacturer();
  }

  /**
   * GET /api/v1/vehicles/:id
   * Returns a single EV model by its UUID.
   */
  @Get(':id')
  findOne(@Param('id') id: string) {
    return this.vehiclesService.findOne(id);
  }
}
