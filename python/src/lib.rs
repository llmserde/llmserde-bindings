use ::llmserde::{JsonSanitizer, ParseConfig, SanitizeError};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyList};

// ---------------------------------------------------------------------------
// Custom exception
// ---------------------------------------------------------------------------

pyo3::create_exception!(llmserde, LlmSerdeError, PyValueError);

// ---------------------------------------------------------------------------
// Internal helpers
// ---------------------------------------------------------------------------

fn sanitize_error_to_py(err: SanitizeError) -> PyErr {
    LlmSerdeError::new_err(err.to_string())
}

/// Core sanitization pipeline: extract → repair? → normalize → serialize.
fn parse_value(
    raw: &str,
    repair_truncation: bool,
    capture_error_input: bool,
) -> Result<serde_json::Value, SanitizeError> {
    let config = ParseConfig::new()
        .with_error_input_capture(capture_error_input)
        .with_repair_truncated(repair_truncation)
        .with_salvage_nested(false);
    JsonSanitizer::with_config(config).parse(raw)
}

/// Recursively convert a `serde_json::Value` into a Python object.
fn json_to_py(py: Python<'_>, value: serde_json::Value) -> PyResult<Bound<'_, PyAny>> {
    match value {
        serde_json::Value::Null => Ok(py.None().into_bound(py)),
        serde_json::Value::Bool(b) => {
            // `bool::into_pyobject` returns `Borrowed` (singleton). Deref + clone for owned Bound.
            Ok((*b.into_pyobject(py)?).clone().into_any())
        }
        serde_json::Value::Number(n) => {
            if let Some(i) = n.as_i64() {
                Ok(i.into_pyobject(py)?.into_any())
            } else if let Some(u) = n.as_u64() {
                // Above i64::MAX. Without this branch the value fell through to
                // f64 and lost precision: 18446744073709551615 became
                // 1.8446744073709552e19. Python integers are arbitrary
                // precision, so there is no reason to approximate.
                Ok(u.into_pyobject(py)?.into_any())
            } else if let Some(f) = n.as_f64() {
                Ok(f.into_pyobject(py)?.into_any())
            } else {
                Ok(n.to_string().into_pyobject(py)?.into_any())
            }
        }
        serde_json::Value::String(s) => Ok(s.into_pyobject(py)?.into_any()),
        serde_json::Value::Array(arr) => {
            let list = PyList::empty(py);
            for item in arr {
                list.append(json_to_py(py, item)?)?;
            }
            Ok(list.into_any())
        }
        serde_json::Value::Object(map) => {
            let dict = PyDict::new(py);
            for (k, v) in map {
                dict.set_item(k, json_to_py(py, v)?)?;
            }
            Ok(dict.into_any())
        }
    }
}

// ---------------------------------------------------------------------------
// Public API
// ---------------------------------------------------------------------------

/// Extract and repair JSON from raw LLM output, returning a clean JSON string.
///
/// Handles markdown fences, trailing commas, ``//`` and ``/* */`` comments,
/// and conversational preamble ("Sure! Here is your JSON:").
///
/// Args:
///     raw: Raw LLM response string.
///     repair_truncation: When ``True``, attempt to close truncated JSON
///         structures (useful for streaming / max_tokens cutoffs).
///
/// Returns:
///     Cleaned, canonical JSON string.
///
/// Raises:
///     LlmSerdeError: If no valid JSON can be extracted.
#[pyfunction]
#[pyo3(signature = (raw, repair_truncation=false, *, capture_error_input=true))]
fn sanitize(raw: &str, repair_truncation: bool, capture_error_input: bool) -> PyResult<String> {
    let value =
        parse_value(raw, repair_truncation, capture_error_input).map_err(sanitize_error_to_py)?;
    Ok(serde_json::to_string(&value).expect("serializing Value is infallible"))
}

/// Extract, sanitize, and parse JSON from raw LLM output into a Python dict.
///
/// This is the highest-performance path: one Rust call extracts, normalizes,
/// and deserializes the JSON, returning a native Python ``dict`` without any
/// intermediate Python JSON parsing.
///
/// Args:
///     raw: Raw LLM response string.
///     repair_truncation: When ``True``, attempt to close truncated JSON
///         structures (useful for streaming / max_tokens cutoffs).
///
/// Returns:
///     Parsed Python ``dict`` (or ``list`` for top-level JSON arrays).
///
/// Raises:
///     LlmSerdeError: If no valid JSON can be extracted or parsed.
#[pyfunction]
#[pyo3(signature = (raw, repair_truncation=false, *, capture_error_input=true))]
fn parse<'py>(
    py: Python<'py>,
    raw: &str,
    repair_truncation: bool,
    capture_error_input: bool,
) -> PyResult<Bound<'py, PyAny>> {
    // Extraction, repair and JSON parsing touch no Python objects, so the GIL
    // is released for the duration. Only the final conversion needs it back.
    let value = py
        .detach(|| parse_value(raw, repair_truncation, capture_error_input))
        .map_err(sanitize_error_to_py)?;
    json_to_py(py, value)
}

/// Sanitize raw LLM output and validate it against a JSON Schema dict.
///
/// Args:
///     raw: Raw LLM response string.
///     schema: A Python ``dict`` representing a valid JSON Schema
///         (Draft 7 / 2020-12).
///     repair_truncation: When ``True``, attempt to close truncated JSON
///         before validating.
///
/// Returns:
///     Parsed Python ``dict`` (or ``list``) — guaranteed to match the schema.
///
/// Raises:
///     LlmSerdeError: If JSON extraction fails or the data violates the schema.
#[pyfunction]
#[pyo3(signature = (raw, schema, repair_truncation=false, *, capture_error_input=true))]
fn validate<'py>(
    py: Python<'py>,
    raw: &str,
    schema: &Bound<'py, PyDict>,
    repair_truncation: bool,
    capture_error_input: bool,
) -> PyResult<Bound<'py, PyAny>> {
    // 1. Sanitize input.
    let json_value =
        parse_value(raw, repair_truncation, capture_error_input).map_err(sanitize_error_to_py)?;

    // 2. Convert the Python schema dict to a serde_json::Value via JSON round-trip.
    let schema_json_str = py
        .import("json")?
        .call_method1("dumps", (schema,))?
        .extract::<String>()?;
    let schema_value: serde_json::Value = serde_json::from_str(&schema_json_str)
        .map_err(|e| LlmSerdeError::new_err(format!("invalid schema: {e}")))?;

    // 3. Compile schema and validate.
    let compiled = jsonschema::validator_for(&schema_value).map_err(|e| {
        LlmSerdeError::new_err(if capture_error_input {
            format!("could not compile schema: {e}")
        } else {
            "could not compile schema".to_owned()
        })
    })?;
    if !capture_error_input {
        if !compiled.is_valid(&json_value) {
            return Err(LlmSerdeError::new_err("validation failed"));
        }
        return json_to_py(py, json_value);
    }

    let errors: Vec<String> = compiled
        .iter_errors(&json_value)
        .map(|e| format!("{e} (path: {})", e.instance_path()))
        .collect();

    if !errors.is_empty() {
        return Err(LlmSerdeError::new_err(format!(
            "validation failed ({} error(s)): {}",
            errors.len(),
            errors.join("; ")
        )));
    }

    json_to_py(py, json_value)
}

/// Parse with partial evidence and independent recovery controls.
/// `decoder` is an optional runtime application decoder; its internal effects are unknown.
#[pyfunction]
#[pyo3(signature = (raw, *, repair_truncation=false, salvage_nested=false, candidate_selection="reject_ambiguous", decoder=None, capture_error_input=true))]
fn parse_with_report<'py>(
    py: Python<'py>,
    raw: &str,
    repair_truncation: bool,
    salvage_nested: bool,
    candidate_selection: &str,
    decoder: Option<&Bound<'py, PyAny>>,
    capture_error_input: bool,
) -> PyResult<Bound<'py, PyAny>> {
    let selection = match candidate_selection {
        "reject_ambiguous" => ::llmserde::CandidateSelection::RejectAmbiguous,
        "first" => ::llmserde::CandidateSelection::First,
        "last" => ::llmserde::CandidateSelection::Last,
        _ => {
            return Err(PyValueError::new_err(
                "candidate_selection must be reject_ambiguous, first, or last",
            ))
        }
    };
    let config = ParseConfig::new()
        .with_error_input_capture(capture_error_input)
        .with_candidate_selection(selection)
        .with_json5_fallback(false)
        .with_repair_truncated(repair_truncation)
        .with_salvage_nested(salvage_nested);
    let envelope =
        py.detach(
            || match ::llmserde::parse_with_report::<serde_json::Value>(raw, config) {
                Ok(outcome) => serde_json::to_value(outcome).expect("serializable report"),
                Err(rejection) => serde_json::to_value(rejection).expect("serializable rejection"),
            },
        );
    let result = json_to_py(py, envelope)?;
    if let Some(decoder) = decoder {
        if result.get_item("status")?.extract::<String>()? == "accepted" {
            let checks = result.get_item("report")?.get_item("checks")?;
            let decoded = decoder
                .call1((result.get_item("value")?,))
                .and_then(|value| {
                    let inspect = py.import("inspect")?;
                    if inspect
                        .call_method1("isawaitable", (&value,))?
                        .is_truthy()?
                        || inspect.call_method1("isasyncgen", (&value,))?.is_truthy()?
                    {
                        // An unstarted coroutine must be closed without executing it.
                        if inspect
                            .call_method1("iscoroutine", (&value,))?
                            .is_truthy()?
                        {
                            value.call_method0("close")?;
                        }
                        return Err(pyo3::exceptions::PyTypeError::new_err(
                            "decoder must return a synchronous value",
                        ));
                    }
                    Ok(value)
                });
            match decoded {
                Ok(value) => {
                    result.set_item("value", value)?;
                    checks.set_item("application_type", "passed")?;
                }
                Err(error) => {
                    if !error.is_instance_of::<pyo3::exceptions::PyException>(py) {
                        return Err(error);
                    }
                    let upstream_disposition =
                        result.get_item("report")?.get_item("disposition")?;
                    result.del_item("value")?;
                    result.set_item("status", "rejected")?;
                    result
                        .get_item("report")?
                        .set_item("disposition", "rejected")?;
                    checks.set_item("application_type", "failed")?;
                    let error = PyDict::new(py);
                    error.set_item("upstream_disposition", upstream_disposition)?;
                    error.set_item("stage", "application_type")?;
                    error.set_item("code", "application_type_rejected")?;
                    error.set_item(
                        "input_span",
                        result
                            .get_item("report")?
                            .get_item("selection")?
                            .get_item("input_span")?,
                    )?;
                    error.set_item("path", py.None())?;
                    result.set_item("error", error)?;
                }
            }
        }
    }
    Ok(result)
}

/// Report why `raw` looks like incomplete JSON, without repairing it.
///
/// This is evidence for display or flow control — e.g. deciding whether to
/// keep waiting on a stream — never a repair and never acceptance. It does
/// not attempt extraction, fencing or preamble handling; it only asks
/// whether the scan of `raw` itself ended mid-string or mid-structure.
/// ``None`` does not mean ``raw`` is valid JSON, only that it is not
/// incomplete in one of these two specific ways.
///
/// Args:
///     raw: Raw LLM response string (or candidate substring).
///
/// Returns:
///     ``"unclosed_string"``, ``"unclosed_delimiters"``, or ``None``.
#[pyfunction]
fn find_incomplete_reason(raw: &str) -> Option<String> {
    ::llmserde::find_incomplete_reason(raw).map(|reason| match reason {
        ::llmserde::IncompleteJsonReason::UnclosedString => "unclosed_string".to_string(),
        ::llmserde::IncompleteJsonReason::UnclosedDelimiters => "unclosed_delimiters".to_string(),
        // `IncompleteJsonReason` is `#[non_exhaustive]`: a future core variant
        // must not panic here. Fall back to the core's own Display text
        // rather than inventing a policy for a reason this binding does not
        // yet know about.
        other => other.to_string(),
    })
}

// ---------------------------------------------------------------------------
// Module registration
// ---------------------------------------------------------------------------

#[pymodule]
fn llmserde(py: Python<'_>, m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add("LlmSerdeError", py.get_type::<LlmSerdeError>())?;
    m.add_function(wrap_pyfunction!(sanitize, m)?)?;
    m.add_function(wrap_pyfunction!(parse, m)?)?;
    m.add_function(wrap_pyfunction!(parse_with_report, m)?)?;
    m.add_function(wrap_pyfunction!(validate, m)?)?;
    m.add_function(wrap_pyfunction!(find_incomplete_reason, m)?)?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    /// The core owns the size limits; the binding must not route around them.
    #[test]
    fn repair_path_enforces_core_size_limits() {
        let oversized = format!("{{\"a\":\"{}\"", "x".repeat(3 * 1024 * 1024));
        assert!(matches!(
            parse_value(&oversized, true, true),
            Err(SanitizeError::InputTooLarge { .. })
        ));
    }

    #[test]
    fn repair_path_recovers_truncated_json() {
        let value = parse_value(r#"{"name": "Alice", "scores": [1, 2"#, true, true)
            .expect("truncated input repairs");
        assert_eq!(value["name"], "Alice");
    }

    /// Integers above `i64::MAX` must stay exact. They previously fell through
    /// to `f64`, so `18446744073709551615` became `1.8446744073709552e19`.
    #[test]
    fn large_unsigned_integers_survive_conversion() {
        let raw = r#"{"big": 18446744073709551615}"#;
        let value: serde_json::Value = serde_json::from_str(raw).expect("valid JSON");
        let number = value["big"].as_u64().expect("fits in u64");
        assert_eq!(number, u64::MAX);
        // The conversion branch order is what matters: as_i64 fails here, so
        // without an as_u64 branch the value would be handed to as_f64.
        assert!(value["big"].as_i64().is_none());
    }
}
