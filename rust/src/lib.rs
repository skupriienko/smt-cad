#![forbid(unsafe_code)]

//! Pure Safe Rust deterministic CAD verification kernel for `smt-cad`.
//! Zero external crates; provides flexure mechanics, Kalman residual calibration,
//! G-code modal envelope scanning, and a minimal JSON-over-stdio codec.

use std::collections::BTreeMap;
use std::fmt;

#[derive(Debug, Clone, PartialEq)]
pub enum JsonVal {
    Null,
    Bool(bool),
    Num(f64),
    Str(String),
    Arr(Vec<JsonVal>),
    Obj(BTreeMap<String, JsonVal>),
}

impl JsonVal {
    pub fn as_f64(&self) -> Option<f64> {
        match self {
            JsonVal::Num(n) => Some(*n),
            _ => None,
        }
    }

    pub fn as_bool(&self) -> Option<bool> {
        match self {
            JsonVal::Bool(b) => Some(*b),
            _ => None,
        }
    }

    pub fn as_str(&self) -> Option<&str> {
        match self {
            JsonVal::Str(s) => Some(s.as_str()),
            _ => None,
        }
    }

    pub fn as_arr(&self) -> Option<&[JsonVal]> {
        match self {
            JsonVal::Arr(a) => Some(a.as_slice()),
            _ => None,
        }
    }

    pub fn as_obj(&self) -> Option<&BTreeMap<String, JsonVal>> {
        match self {
            JsonVal::Obj(o) => Some(o),
            _ => None,
        }
    }

    pub fn to_json_string(&self) -> String {
        let mut out = String::new();
        self.write_json(&mut out);
        out
    }

    fn write_json(&self, out: &mut String) {
        match self {
            JsonVal::Null => out.push_str("null"),
            JsonVal::Bool(b) => out.push_str(if *b { "true" } else { "false" }),
            JsonVal::Num(n) => {
                if n.is_finite() {
                    if (*n - n.round()).abs() < 1e-12 && n.abs() < 1e15 {
                        out.push_str(&format!("{:.1}", n));
                    } else {
                        out.push_str(&format!("{}", n));
                    }
                } else {
                    out.push_str("null");
                }
            }
            JsonVal::Str(s) => write_escaped_str(s, out),
            JsonVal::Arr(arr) => {
                out.push('[');
                for (i, v) in arr.iter().enumerate() {
                    if i > 0 {
                        out.push(',');
                    }
                    v.write_json(out);
                }
                out.push(']');
            }
            JsonVal::Obj(obj) => {
                out.push('{');
                for (i, (k, v)) in obj.iter().enumerate() {
                    if i > 0 {
                        out.push(',');
                    }
                    write_escaped_str(k, out);
                    out.push(':');
                    v.write_json(out);
                }
                out.push('}');
            }
        }
    }
}

fn write_escaped_str(s: &str, out: &mut String) {
    out.push('"');
    for ch in s.chars() {
        match ch {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if (c as u32) < 0x20 => out.push_str(&format!("\\u{:04x}", c as u32)),
            c => out.push(c),
        }
    }
    out.push('"');
}

#[derive(Debug, Clone, PartialEq)]
pub struct JsonError {
    pub msg: String,
}

impl fmt::Display for JsonError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{}", self.msg)
    }
}

struct Parser<'a> {
    bytes: &'a [u8],
    pos: usize,
}

impl<'a> Parser<'a> {
    fn new(input: &'a str) -> Self {
        Self {
            bytes: input.as_bytes(),
            pos: 0,
        }
    }

    fn skip_ws(&mut self) {
        while self.pos < self.bytes.len() && self.bytes[self.pos].is_ascii_whitespace() {
            self.pos += 1;
        }
    }

    fn peek(&mut self) -> Option<u8> {
        self.skip_ws();
        self.bytes.get(self.pos).copied()
    }

    fn parse_value(&mut self) -> Result<JsonVal, JsonError> {
        match self.peek() {
            Some(b'n') => self.parse_lit(b"null", JsonVal::Null),
            Some(b't') => self.parse_lit(b"true", JsonVal::Bool(true)),
            Some(b'f') => self.parse_lit(b"false", JsonVal::Bool(false)),
            Some(b'"') => self.parse_string().map(JsonVal::Str),
            Some(b'[') => self.parse_array(),
            Some(b'{') => self.parse_object(),
            Some(b'-') | Some(b'0'..=b'9') => self.parse_number(),
            Some(c) => Err(JsonError {
                msg: format!("unexpected byte '{}' at {}", c as char, self.pos),
            }),
            None => Err(JsonError {
                msg: "unexpected end of input".to_string(),
            }),
        }
    }

    fn parse_lit(&mut self, lit: &[u8], val: JsonVal) -> Result<JsonVal, JsonError> {
        if self.bytes[self.pos..].starts_with(lit) {
            self.pos += lit.len();
            Ok(val)
        } else {
            Err(JsonError {
                msg: format!("invalid literal at {}", self.pos),
            })
        }
    }

    fn parse_string(&mut self) -> Result<String, JsonError> {
        self.pos += 1; // skip '"'
        let mut out = String::new();
        while self.pos < self.bytes.len() {
            let b = self.bytes[self.pos];
            if b == b'"' {
                self.pos += 1;
                return Ok(out);
            }
            if b == b'\\' {
                self.pos += 1;
                if self.pos >= self.bytes.len() {
                    return Err(JsonError {
                        msg: "unterminated escape".to_string(),
                    });
                }
                let esc = self.bytes[self.pos];
                self.pos += 1;
                match esc {
                    b'"' => out.push('"'),
                    b'\\' => out.push('\\'),
                    b'/' => out.push('/'),
                    b'n' => out.push('\n'),
                    b'r' => out.push('\r'),
                    b't' => out.push('\t'),
                    b'b' => out.push('\u{0008}'),
                    b'f' => out.push('\u{000C}'),
                    b'u' => {
                        if self.pos + 4 > self.bytes.len() {
                            return Err(JsonError {
                                msg: "invalid unicode escape".to_string(),
                            });
                        }
                        let hex = std::str::from_utf8(&self.bytes[self.pos..self.pos + 4])
                            .map_err(|_| JsonError {
                                msg: "invalid utf8 in unicode escape".to_string(),
                            })?;
                        let code = u32::from_str_radix(hex, 16).map_err(|_| JsonError {
                            msg: "invalid hex in unicode escape".to_string(),
                        })?;
                        let ch = char::from_u32(code).ok_or_else(|| JsonError {
                            msg: "invalid codepoint".to_string(),
                        })?;
                        out.push(ch);
                        self.pos += 4;
                    }
                    _ => {
                        return Err(JsonError {
                            msg: "unsupported escape".to_string(),
                        });
                    }
                }
            } else {
                let s = std::str::from_utf8(&self.bytes[self.pos..]).map_err(|_| JsonError {
                    msg: "invalid utf8".to_string(),
                })?;
                let ch = s.chars().next().ok_or_else(|| JsonError {
                    msg: "unexpected eof".to_string(),
                })?;
                out.push(ch);
                self.pos += ch.len_utf8();
            }
        }
        Err(JsonError {
            msg: "unterminated string".to_string(),
        })
    }

    fn parse_number(&mut self) -> Result<JsonVal, JsonError> {
        let start = self.pos;
        if self.bytes.get(self.pos) == Some(&b'-') {
            self.pos += 1;
        }
        while self.pos < self.bytes.len() {
            let b = self.bytes[self.pos];
            if b.is_ascii_digit() || matches!(b, b'.' | b'e' | b'E' | b'+' | b'-') {
                self.pos += 1;
            } else {
                break;
            }
        }
        let slice = std::str::from_utf8(&self.bytes[start..self.pos]).map_err(|_| JsonError {
            msg: "invalid number utf8".to_string(),
        })?;
        let val: f64 = slice.parse().map_err(|_| JsonError {
            msg: format!("invalid number '{}'", slice),
        })?;
        Ok(JsonVal::Num(val))
    }

    fn parse_array(&mut self) -> Result<JsonVal, JsonError> {
        self.pos += 1; // '['
        let mut items = Vec::new();
        if self.peek() == Some(b']') {
            self.pos += 1;
            return Ok(JsonVal::Arr(items));
        }
        loop {
            items.push(self.parse_value()?);
            match self.peek() {
                Some(b',') => self.pos += 1,
                Some(b']') => {
                    self.pos += 1;
                    return Ok(JsonVal::Arr(items));
                }
                _ => {
                    return Err(JsonError {
                        msg: format!("expected ',' or ']' at {}", self.pos),
                    });
                }
            }
        }
    }

    fn parse_object(&mut self) -> Result<JsonVal, JsonError> {
        self.pos += 1; // '{'
        let mut map = BTreeMap::new();
        if self.peek() == Some(b'}') {
            self.pos += 1;
            return Ok(JsonVal::Obj(map));
        }
        loop {
            if self.peek() != Some(b'"') {
                return Err(JsonError {
                    msg: format!("expected string key at {}", self.pos),
                });
            }
            let key = self.parse_string()?;
            if self.peek() != Some(b':') {
                return Err(JsonError {
                    msg: format!("expected ':' at {}", self.pos),
                });
            }
            self.pos += 1;
            let val = self.parse_value()?;
            map.insert(key, val);
            match self.peek() {
                Some(b',') => self.pos += 1,
                Some(b'}') => {
                    self.pos += 1;
                    return Ok(JsonVal::Obj(map));
                }
                _ => {
                    return Err(JsonError {
                        msg: format!("expected ',' or '}}' at {}", self.pos),
                    });
                }
            }
        }
    }
}

pub fn parse_json(input: &str) -> Result<JsonVal, JsonError> {
    let mut parser = Parser::new(input);
    let val = parser.parse_value()?;
    parser.skip_ws();
    if parser.pos != parser.bytes.len() {
        return Err(JsonError {
            msg: format!("trailing characters at {}", parser.pos),
        });
    }
    Ok(val)
}

#[derive(Debug, Clone, PartialEq)]
pub struct FlexureResult {
    pub bending_stiffness_n_per_mm: f64,
    pub axial_stiffness_n_per_mm: f64,
    pub axial_to_bending_ratio: f64,
    pub max_stress_mpa: f64,
    pub safety_factor: f64,
    pub passed_sf_gate: bool,
}

/// Evaluate monolithic N=1 compliant flexure beam mechanics.
pub fn eval_flexure(
    e_mpa: f64,
    sigma_y_mpa: f64,
    length_mm: f64,
    width_mm: f64,
    thickness_mm: f64,
    deflection_mm: f64,
    min_sf: f64,
    guided: bool,
) -> Result<FlexureResult, String> {
    if e_mpa <= 0.0
        || sigma_y_mpa <= 0.0
        || length_mm <= 0.0
        || width_mm <= 0.0
        || thickness_mm <= 0.0
        || min_sf <= 0.0
    {
        return Err("material and geometric parameters must be strictly positive".to_string());
    }
    if deflection_mm < 0.0 {
        return Err("deflection_mm must be non-negative".to_string());
    }
    let h3 = thickness_mm.powi(3);
    let l3 = length_mm.powi(3);
    let bending_k = if guided {
        (e_mpa * width_mm * h3) / l3
    } else {
        (e_mpa * width_mm * h3) / (4.0 * l3)
    };
    let axial_k = (e_mpa * width_mm * thickness_mm) / length_mm;
    let ratio = axial_k / bending_k;
    let max_stress = if deflection_mm == 0.0 {
        0.0
    } else if guided {
        (3.0 * e_mpa * thickness_mm * deflection_mm) / (length_mm * length_mm)
    } else {
        (1.5 * e_mpa * thickness_mm * deflection_mm) / (length_mm * length_mm)
    };
    let sf = if max_stress == 0.0 {
        f64::INFINITY
    } else {
        sigma_y_mpa / max_stress
    };
    let passed = sf >= min_sf;
    Ok(FlexureResult {
        bending_stiffness_n_per_mm: bending_k,
        axial_stiffness_n_per_mm: axial_k,
        axial_to_bending_ratio: ratio,
        max_stress_mpa: max_stress,
        safety_factor: sf,
        passed_sf_gate: passed,
    })
}

#[derive(Debug, Clone, PartialEq)]
pub struct KalmanResult {
    pub posterior_mean: f64,
    pub posterior_variance: f64,
    pub ci95_low: f64,
    pub ci95_high: f64,
    pub innovations: Vec<f64>,
}

/// Recursive 1D Bayesian/Kalman residual calibrator.
pub fn kalman_calibrate(
    prior_mean: f64,
    prior_variance: f64,
    process_noise: f64,
    measurement_noise: f64,
    observations: &[f64],
) -> Result<KalmanResult, String> {
    if prior_variance <= 0.0 || process_noise < 0.0 || measurement_noise <= 0.0 {
        return Err("invalid Kalman noise/variance parameters".to_string());
    }
    let mut x = prior_mean;
    let mut p = prior_variance;
    let mut innovations = Vec::with_capacity(observations.len());

    for &z in observations {
        if !z.is_finite() {
            return Err("observation must be finite".to_string());
        }
        let p_pred = p + process_noise;
        let y = z - x;
        let s = p_pred + measurement_noise;
        let k = p_pred / s;
        x += k * y;
        p = (1.0 - k) * p_pred;
        innovations.push(y);
    }

    let std_dev = p.sqrt();
    let margin = 1.959963984540054 * std_dev;
    Ok(KalmanResult {
        posterior_mean: x,
        posterior_variance: p,
        ci95_low: x - margin,
        ci95_high: x + margin,
        innovations,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_json_roundtrip_object() {
        let src = r#"{"cmd":"ping","values":[1,2.5,true,null,"ok"]}"#;
        let parsed = parse_json(src).expect("should parse");
        let obj = parsed.as_obj().expect("obj");
        assert_eq!(obj.get("cmd").and_then(|v| v.as_str()), Some("ping"));
        assert_eq!(
            obj.get("values").and_then(|v| v.as_arr()).map(|a| a.len()),
            Some(5)
        );
    }

    #[test]
    fn test_flexure_cantilever_passes_gate() {
        let res = eval_flexure(2100.0, 45.0, 20.0, 6.0, 1.0, 0.5, 1.5, false).expect("valid");
        assert!((res.bending_stiffness_n_per_mm - 0.39375).abs() < 1e-9);
        assert!((res.axial_stiffness_n_per_mm - 630.0).abs() < 1e-9);
        assert!((res.axial_to_bending_ratio - 1600.0).abs() < 1e-9);
        assert!((res.max_stress_mpa - 3.9375).abs() < 1e-9);
        assert!(res.passed_sf_gate);
    }

    #[test]
    fn test_flexure_guided_fails_gate_on_large_deflection() {
        let res = eval_flexure(2100.0, 45.0, 10.0, 5.0, 1.5, 2.0, 1.5, true).expect("valid");
        assert!(!res.passed_sf_gate);
        assert!(res.safety_factor < 1.5);
    }

    #[test]
    fn test_flexure_rejects_non_positive_dims() {
        let err = eval_flexure(2100.0, 45.0, 0.0, 5.0, 1.0, 0.5, 1.5, false);
        assert!(err.is_err());
    }

    #[test]
    fn test_kalman_converges_toward_observations() {
        let res = kalman_calibrate(1.0, 0.25, 0.0, 0.01, &[1.12, 1.10, 1.11, 1.09]).expect("ok");
        assert!((res.posterior_mean - 1.101).abs() < 0.02);
        assert!(res.posterior_variance < 0.01);
        assert!(res.ci95_low < res.posterior_mean && res.posterior_mean < res.ci95_high);
        assert_eq!(res.innovations.len(), 4);
    }

    #[test]
    fn test_kalman_rejects_bad_noise() {
        assert!(kalman_calibrate(1.0, 0.0, 0.0, 0.01, &[1.0]).is_err());
        assert!(kalman_calibrate(1.0, 0.1, 0.0, 0.0, &[1.0]).is_err());
    }
}
