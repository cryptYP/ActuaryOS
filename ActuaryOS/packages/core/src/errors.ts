// ---------------------------------------------------------------------------
// Domain error classes
// ---------------------------------------------------------------------------

export class NotFoundError extends Error {
  constructor(entity: string, id: string) {
    super(`${entity} not found: ${id}`);
    this.name = 'NotFoundError';
  }
}

export class ValidationError extends Error {
  public details?: Record<string, string>;
  constructor(message: string, details?: Record<string, string>) {
    super(message);
    this.name = 'ValidationError';
    this.details = details;
  }
}

export class InsufficientReserveError extends Error {
  constructor(required: number, available: number) {
    super(`Insufficient reserves: need ${required}, have ${available}`);
    this.name = 'InsufficientReserveError';
  }
}

export class AdapterError extends Error {
  constructor(adapter: string, message: string) {
    super(`${adapter} adapter error: ${message}`);
    this.name = 'AdapterError';
  }
}

export class DuplicateClaimError extends Error {
  constructor(policyId: string) {
    super(`Claim already exists for policy ${policyId}`);
    this.name = 'DuplicateClaimError';
  }
}
