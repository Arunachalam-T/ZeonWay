import { Injectable, Logger, OnModuleInit } from '@nestjs/common';
import { ConfigService } from '@nestjs/config';
import axios from 'axios';

@Injectable()
export class MapplsService implements OnModuleInit {
  private readonly logger = new Logger(MapplsService.name);
  private accessToken: string | null = null;
  private tokenExpiresAt: number = 0; // Unix ms

  constructor(private config: ConfigService) {}

  /** Fetch a fresh token at startup so the first request is not slow. */
  async onModuleInit() {
    await this.getToken();
  }

  /**
   * Returns a valid Mappls OAuth2 bearer token, refreshing if needed.
   * Token TTL is ~24h — we refresh 5 minutes before expiry.
   */
  async getToken(): Promise<string> {
    const nowMs = Date.now();
    const bufferMs = 5 * 60 * 1000; // 5 minutes

    if (this.accessToken && nowMs < this.tokenExpiresAt - bufferMs) {
      return this.accessToken;
    }

    this.logger.log('Refreshing Mappls OAuth2 token…');
    const clientId = this.config.getOrThrow<string>('MAPPLS_CLIENT_ID');
    const clientSecret = this.config.getOrThrow<string>('MAPPLS_CLIENT_SECRET');

    const params = new URLSearchParams({
      grant_type: 'client_credentials',
      client_id: clientId,
      client_secret: clientSecret,
    });

    const resp = await axios.post(
      'https://outpost.mappls.com/api/security/oauth/token',
      params.toString(),
      { headers: { 'Content-Type': 'application/x-www-form-urlencoded' } },
    );

    this.accessToken = resp.data.access_token as string;
    const ttlSeconds: number = resp.data.expires_in ?? 86400;
    this.tokenExpiresAt = Date.now() + ttlSeconds * 1000;

    this.logger.log(
      `Token refreshed. TTL=${ttlSeconds}s, expires at ${new Date(this.tokenExpiresAt).toISOString()}`,
    );
    return this.accessToken;
  }

  /** Convenience: returns Authorization header object ready to spread into axios config */
  async authHeader(): Promise<{ Authorization: string }> {
    return { Authorization: `Bearer ${await this.getToken()}` };
  }
}
