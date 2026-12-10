export class ServiceError extends Error {
  readonly code: string;
  readonly status: number;
  readonly items?: string[];
  constructor(status: number, code: string, message: string, items?: string[]) {
    super(message);
    this.name = 'ServiceError';
    this.code = code;
    this.status = status;
    this.items = items;
  }
}

export class ModelError extends Error {
  readonly reason: 'timeout' | 'error';
  readonly retryable: boolean;
  agentStats?: {toolCalls:number;ms:number;stopReason:string};
  constructor(reason: 'timeout' | 'error', message: string, retryable = true) {
    super(message);
    this.name = 'ModelError';
    this.reason = reason;
    this.retryable = retryable;
  }
}

export function modelReason(err: unknown): 'timeout' | 'error' {
  return err instanceof ModelError ? err.reason : err instanceof Error && err.name === 'TimeoutError' ? 'timeout' : 'error';
}
