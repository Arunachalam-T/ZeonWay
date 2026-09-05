import { Injectable } from '@nestjs/common';
import { SupabaseService } from '../supabase/supabase.service';

@Injectable()
export class VehiclesService {
  constructor(private supabase: SupabaseService) {}

  /** Return all EV models, active first. Used to populate the vehicle picker. */
  async findAll(onlyActive = false) {
    let query = this.supabase.db
      .from('ev_models')
      .select('*')
      .order('is_active', { ascending: false })
      .order('manufacturer')
      .order('model_name');

    if (onlyActive) {
      query = query.eq('is_active', true);
    }

    const { data, error } = await query;
    if (error) throw error;
    return data;
  }

  /** Return a single EV model by ID. */
  async findOne(id: string) {
    const { data, error } = await this.supabase.db
      .from('ev_models')
      .select('*')
      .eq('id', id)
      .single();
    if (error) throw error;
    return data;
  }

  /** Group active models by manufacturer for the UI picker dropdown. */
  async findGroupedByManufacturer() {
    const models = await this.findAll(true);
    const grouped: Record<string, typeof models> = {};
    for (const model of models) {
      if (!grouped[model.manufacturer]) grouped[model.manufacturer] = [];
      grouped[model.manufacturer].push(model);
    }
    return grouped;
  }
}
