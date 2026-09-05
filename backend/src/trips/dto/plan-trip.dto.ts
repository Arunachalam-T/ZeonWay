import { IsNumber, IsString, IsUUID, Max, Min } from 'class-validator';

export class PlanTripDto {
  @IsUUID()
  evModelId: string;

  @IsNumber()
  @Min(0)
  @Max(100)
  initialSocPct: number;

  @IsNumber()
  @Min(0)
  @Max(100)
  reserveSocPct: number = 15;

  @IsNumber()
  @Min(1)
  distanceKm: number;

  @IsNumber()
  originLat: number;

  @IsNumber()
  originLng: number;

  @IsNumber()
  destinationLat: number;

  @IsNumber()
  destinationLng: number;

  @IsString()
  optimizationMode: 'speed' | 'cost' | 'balanced' = 'balanced';
}
