import { NextRequest, NextResponse } from 'next/server';
import { ZodError } from 'zod';
import {
  NotFoundError,
  ValidationError,
  InsufficientReserveError,
  AdapterError,
  DuplicateClaimError,
} from '@actuaryos/core';

export function apiHandler(fn: (req: NextRequest, ctx?: any) => Promise<Response>) {
  return async (req: NextRequest, ctx?: any) => {
    try {
      return await fn(req, ctx);
    } catch (error) {
      if (error instanceof NotFoundError) {
        return NextResponse.json({ error: error.message }, { status: 404 });
      }
      if (error instanceof ValidationError) {
        return NextResponse.json(
          { error: error.message, details: error.details },
          { status: 400 },
        );
      }
      if (error instanceof InsufficientReserveError) {
        return NextResponse.json({ error: error.message }, { status: 422 });
      }
      if (error instanceof DuplicateClaimError) {
        return NextResponse.json({ error: error.message }, { status: 409 });
      }
      if (error instanceof AdapterError) {
        return NextResponse.json({ error: error.message }, { status: 502 });
      }
      if (error instanceof ZodError) {
        return NextResponse.json(
          { error: 'Validation failed', details: error.errors },
          { status: 400 },
        );
      }
      const errMsg = error instanceof Error ? error.message : String(error);
      console.error('API error:', errMsg);
      return NextResponse.json(
        { error: 'Internal server error', debug: errMsg },
        { status: 500 },
      );
    }
  };
}

export function parseSearchParams(req: NextRequest) {
  const url = new URL(req.url);
  const params: Record<string, string> = {};
  url.searchParams.forEach((value, key) => {
    params[key] = value;
  });
  return params;
}
