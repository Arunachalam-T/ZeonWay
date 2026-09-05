import { Injectable } from '@nestjs/common';
import { ConfigService } from '@nestjs/config';
import { createClient, SupabaseClient } from '@supabase/supabase-js';

@Injectable()
export class SupabaseService {
  private readonly client: SupabaseClient;

  constructor(private config: ConfigService) {
    const url = config.getOrThrow<string>('SUPABASE_URL');
    const serviceKey = config.getOrThrow<string>('SUPABASE_SERVICE_ROLE_KEY');

    // Service role client — bypasses RLS, used server-side only. Never expose this key to the frontend.
    this.client = createClient(url, serviceKey, {
      auth: { persistSession: false },
    });
  }

  /** Returns the Supabase admin client for use in services. */
  get db(): SupabaseClient {
    return this.client;
  }
}
