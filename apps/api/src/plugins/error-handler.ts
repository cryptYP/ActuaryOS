import type { FastifyError, FastifyReply, FastifyRequest } from 'fastify';
import { errorResponse } from '@actuaryos/types';

export function errorHandler(error: FastifyError, _request: FastifyRequest, reply: FastifyReply) {
  const statusCode = error.statusCode ?? 500;

  if (error.validation) {
    return reply.status(400).send(errorResponse(`Validation error: ${error.message}`));
  }

  if (statusCode >= 500) {
    console.error('Internal error:', error);
  }

  return reply.status(statusCode).send(errorResponse(error.message));
}
