import type { ParseOptions } from './index'
export interface AcceptanceReport {
  contract_version: 'acceptance-report/0.1'
  disposition: 'accepted' | 'recovered' | 'rejected'
  policy: Record<string, unknown>
  outcome: null | {
    was_repaired: boolean; was_extracted: boolean; was_salvaged: boolean
    candidate_index: number; incomplete_reason: null | 'unclosed_string' | 'unclosed_delimiters'
  }
  checks: Record<string, 'passed' | 'failed' | 'not_run' | 'unknown' | 'serde_json' | 'json5'>
  selection: { coverage: 'unknown' | 'observed'; input_span: [number, number] | null; candidate_ordinal: number | null; attempt_ordinal: number | null; attempts: null }
  transformations: { coverage: 'unknown' | 'observed_pipeline'; operations: null | Array<{code: string; input_span: [number, number]}> }
  preservation: { status: 'unknown'; scope: null; losses: null }
  provider: { status: 'unavailable' }
}
export type Result<T> =
  | { status: 'accepted'; value: T; report: AcceptanceReport }
  | { status: 'rejected'; error: { code: string; stage: string; input_span: [number, number] | null; path: null; upstream_disposition?: 'accepted' | 'recovered' }; report: AcceptanceReport }
/** A type assertion is not a runtime validator. Decoder effects remain opaque. */
export function parseWithReport<T>(raw: string, decoder: (value: unknown) => T & (T extends PromiseLike<unknown> | AsyncIterable<unknown> ? never : unknown), options?: ParseOptions): Result<T>
export function parseWithReport(raw: string, decoder?: undefined, options?: ParseOptions): Result<unknown>
