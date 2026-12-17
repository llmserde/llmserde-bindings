#![deny(clippy::all)]

use ::llmserde::{JsonSanitizer, ParseConfig, SanitizeError};
use napi::bindgen_prelude::*;
use napi::{JsValue, Property, PropertyAttributes};
use napi_derive::napi;

// ---------------------------------------------------------------------------
// Internal helpers
// ---------------------------------------------------------------------------

// Define own data properties instead of napi's serde map setter conversion.
// JSON keys such as __proto__ are data, including at nested object boundaries.
fn json_to_js<'env>(env: &'env Env, value: &serde_json::Value) -> Result<Unknown<'env>> {
    let attributes = PropertyAttributes::Writable
        | PropertyAttributes::Enumerable
        | PropertyAttributes::Configurable;
    match value {
        serde_json::Value::Object(fields) => {
            let mut object = Object::new(env)?;
            for (key, value) in fields {
                let value = json_to_js(env, value)?;
                object.define_properties(&[Property::new()
                    .with_name(env, key.as_str())?
                    .with_value(&value)
                    .with_property_attributes(attributes)])?;
            }
            Ok(object.to_unknown())
        }
        serde_json::Value::Array(values) => {
            let array = env.create_array(u32::try_from(values.len()).map_err(|_| {
                napi::Error::from_reason("array length exceeds JavaScript limit")
            })?)?;
            let mut object = array.to_unknown().coerce_to_object()?;
            for (index, value) in values.iter().enumerate() {
                let value = json_to_js(env, value)?;
                object.define_properties(&[Property::new()
                    .with_name(env, index.to_string())?
                    .with_value(&value)
                    .with_property_attributes(attributes)])?;
            }
            Ok(object.to_unknown())
        }
        serde_json::Value::Number(number) => {
            // Core value policy has already checked the interoperable numeric
            // range. JSON numbers must stay JS Numbers: napi's Serde u64 path
            // otherwise turns positive integers above u32::MAX into BigInt.
            let number = number
                .as_f64()
                .ok_or_else(|| napi::Error::from_reason("JSON number is not binary64"))?;
            Ok(env.create_double(number)?.to_unknown())
        }
        scalar => env.to_js_value(scalar),
    }
}

fn to_napi_err(err: SanitizeError) -> napi::Error {
    napi::Error::new(napi::Status::GenericFailure, err.to_string())
}

/// Sanitize `raw` into a canonical JSON string.
///
/// Delegates to the core pipeline rather than reimplementing extraction,
/// repair and normalization. The previous local copy bypassed the core's
/// raw-input and candidate size limits whenever repair was requested, and kept
/// the entire normalized payload in the error instead of the capped snapshot.
fn config_for(options: Option<ParseOptions>) -> Result<ParseConfig> {
    let mut config = ParseConfig::new();
    if let Some(o) = options {
        config.capture_error_input = o.capture_error_input.unwrap_or(true);
        config.repair_truncated = o.repair_truncation.unwrap_or(false);
        config.salvage_nested = o.salvage_nested.unwrap_or(false);
        config.candidate_selection = match o
            .candidate_selection
            .as_deref()
            .unwrap_or("reject_ambiguous")
        {
            "reject_ambiguous" => ::llmserde::CandidateSelection::RejectAmbiguous,
            "first" => ::llmserde::CandidateSelection::First,
            "last" => ::llmserde::CandidateSelection::Last,
            _ => {
                return Err(napi::Error::from_reason(
                    "candidateSelection must be reject_ambiguous, first, or last",
                ))
            }
        };
    }
    Ok(config)
}

fn do_sanitize(raw: &str, config: ParseConfig) -> Result<String> {
    let value: serde_json::Value = JsonSanitizer::with_config(config)
        .parse(raw)
        .map_err(to_napi_err)?;
    Ok(serde_json::to_string(&value).expect("serializing Value is infallible"))
}

// ---------------------------------------------------------------------------
// Public API
// ---------------------------------------------------------------------------

/// Options accepted by `parseLlmJson`.
#[napi(object)]
pub struct ParseOptions {
    /// Set false to omit parser error input and value-bearing validation messages.
    pub capture_error_input: Option<bool>,
    /// When `true`, attempt to close truncated JSON structures.
    /// Useful for streaming / max_tokens cutoff scenarios.
    pub repair_truncation: Option<bool>,
    /// Independently enable nested salvage for the report API.
    pub salvage_nested: Option<bool>,
    /// Select before decoding: reject_ambiguous (default), first, or last.
    #[napi(ts_type = "'reject_ambiguous' | 'first' | 'last'")]
    pub candidate_selection: Option<String>,
}

/// Extract and repair JSON from raw LLM output, returning a clean JSON string.
///
/// Handles markdown fences, trailing commas, `//` and `/* */` comments,
/// and conversational preamble ("Sure! Here is your JSON:").
///
/// @param raw - Raw LLM response string.
/// @param options - `{ repairTruncation?: boolean }`
/// @returns Cleaned, canonical JSON string.
/// @throws Error if no valid JSON can be extracted.
#[napi]
pub fn sanitize(raw: String, options: Option<ParseOptions>) -> Result<String> {
    do_sanitize(&raw, config_for(options)?)
}

/// Extract, sanitize, and parse JSON from raw LLM output into a native value.
///
/// Returns a JavaScript object, array, string, number, boolean or null —
/// whatever the model emitted — with no `JSON.parse` needed on the JS side.
/// Use [`sanitize`] when you want the canonical JSON *string* instead, for
/// piping onward or storing.
///
/// @param raw - Raw LLM response string.
/// @param options - `{ repairTruncation?: boolean }`
/// @returns The parsed value.
/// @throws Error if no valid JSON can be extracted or parsed.
#[napi(ts_return_type = "unknown")]
pub fn parse_llm_json(
    env: &Env,
    raw: String,
    options: Option<ParseOptions>,
) -> Result<Unknown<'_>> {
    let config = config_for(options)?;
    let value = JsonSanitizer::with_config(config)
        .parse::<serde_json::Value>(&raw)
        .map_err(to_napi_err)?;
    json_to_js(env, &value)
}

/// Sanitize raw LLM output and validate it against a JSON Schema.
///
/// @param raw - Raw LLM response string.
/// @param schema - JSON Schema as a JSON string (Draft 7 / 2020-12).
/// @param options - `{ repairTruncation?: boolean }`
/// @returns The sanitized JSON string (guaranteed to match the schema).
/// @throws Error if JSON extraction fails or the data violates the schema.
#[napi]
pub fn validate(raw: String, schema: String, options: Option<ParseOptions>) -> Result<String> {
    let config = config_for(options)?;
    let capture = config.capture_error_input;

    // 1. Sanitize input.
    let json_str = do_sanitize(&raw, config)?;
    let json_value: serde_json::Value = serde_json::from_str(&json_str)
        .map_err(|e| napi::Error::new(napi::Status::GenericFailure, e.to_string()))?;

    // 2. Parse schema.
    let schema_value: serde_json::Value = serde_json::from_str(&schema).map_err(|e| {
        napi::Error::from_reason(if capture {
            format!("invalid schema: {e}")
        } else {
            "invalid schema".to_owned()
        })
    })?;

    // 3. Compile and validate.
    let compiled = jsonschema::validator_for(&schema_value).map_err(|e| {
        napi::Error::new(
            napi::Status::GenericFailure,
            if capture {
                format!("could not compile schema: {e}")
            } else {
                "could not compile schema".to_owned()
            },
        )
    })?;

    if !capture {
        if !compiled.is_valid(&json_value) {
            return Err(napi::Error::from_reason("validation failed"));
        }
        return Ok(json_str);
    }
    let errors: Vec<String> = compiled
        .iter_errors(&json_value)
        .map(|e| format!("{e} (path: {})", e.instance_path()))
        .collect();

    if !errors.is_empty() {
        return Err(napi::Error::new(
            napi::Status::GenericFailure,
            format!(
                "validation failed ({} error(s)): {}",
                errors.len(),
                errors.join("; ")
            ),
        ));
    }

    Ok(json_str)
}

/// Report why `raw` looks like incomplete JSON, without repairing it.
///
/// Evidence for display or flow control — e.g. deciding whether to keep
/// waiting on a stream — never a repair and never acceptance. It does not
/// attempt extraction, fencing or preamble handling; it only asks whether
/// the scan of `raw` itself ended mid-string or mid-structure. `null` does
/// not mean `raw` is valid JSON, only that it is not incomplete in one of
/// these two specific ways.
///
/// @param raw - Raw LLM response string (or candidate substring).
/// @returns `"unclosed_string"`, `"unclosed_delimiters"`, or `null`.
#[napi]
pub fn find_incomplete_reason(raw: String) -> Option<String> {
    ::llmserde::find_incomplete_reason(&raw).map(|reason| match reason {
        ::llmserde::IncompleteJsonReason::UnclosedString => "unclosed_string".to_string(),
        ::llmserde::IncompleteJsonReason::UnclosedDelimiters => "unclosed_delimiters".to_string(),
        // `IncompleteJsonReason` is `#[non_exhaustive]`: a future core variant
        // must not panic here. Fall back to the core's own Display text
        // rather than inventing a policy for a reason this binding does not
        // yet know about.
        other => other.to_string(),
    })
}

/// Parse into an envelope with partial evidence. Prefer llmserde/report for runtime typing.
#[napi(ts_return_type = "unknown")]
pub fn parse_with_report(
    env: &Env,
    raw: String,
    options: Option<ParseOptions>,
) -> Result<Unknown<'_>> {
    let config = config_for(options)?;
    let envelope = match ::llmserde::parse_with_report::<serde_json::Value>(&raw, config) {
        Ok(outcome) => serde_json::to_value(outcome).expect("serializable report"),
        Err(rejection) => serde_json::to_value(rejection).expect("serializable rejection"),
    };
    json_to_js(env, &envelope)
}
