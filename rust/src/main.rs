#![forbid(unsafe_code)]

//! JSON-over-stdio worker binary (`smt-cad-worker`) for `smt-cad`.

use std::collections::BTreeMap;
use std::io::{self, BufRead, Write};

use smt_cad_core::{eval_flexure, kalman_calibrate, parse_json, JsonVal};

fn err_resp(msg: &str) -> JsonVal {
    let mut m = BTreeMap::new();
    m.insert("ok".to_string(), JsonVal::Bool(false));
    m.insert("error".to_string(), JsonVal::Str(msg.to_string()));
    JsonVal::Obj(m)
}

fn handle_request(req: &JsonVal) -> JsonVal {
    let Some(obj) = req.as_obj() else {
        return err_resp("request must be a JSON object");
    };
    let Some(cmd) = obj.get("cmd").and_then(|v| v.as_str()) else {
        return err_resp("missing 'cmd' string field");
    };

    match cmd {
        "ping" => {
            let mut m = BTreeMap::new();
            m.insert("ok".to_string(), JsonVal::Bool(true));
            m.insert("backend".to_string(), JsonVal::Str("rust".to_string()));
            m.insert("version".to_string(), JsonVal::Str("0.1.0".to_string()));
            JsonVal::Obj(m)
        }
        "flexure" => {
            let get_num = |k: &str| obj.get(k).and_then(|v| v.as_f64());
            let (Some(e), Some(sy), Some(l), Some(b), Some(h), Some(d)) = (
                get_num("e_mpa"),
                get_num("sigma_y_mpa"),
                get_num("length_mm"),
                get_num("width_mm"),
                get_num("thickness_mm"),
                get_num("deflection_mm"),
            ) else {
                return err_resp("missing numeric flexure parameter");
            };
            let min_sf = get_num("min_sf").unwrap_or(1.5);
            let guided = obj
                .get("guided")
                .and_then(|v| v.as_bool())
                .unwrap_or(false);
            match eval_flexure(e, sy, l, b, h, d, min_sf, guided) {
                Ok(res) => {
                    let mut m = BTreeMap::new();
                    m.insert("ok".to_string(), JsonVal::Bool(true));
                    m.insert(
                        "bending_stiffness_n_per_mm".to_string(),
                        JsonVal::Num(res.bending_stiffness_n_per_mm),
                    );
                    m.insert(
                        "axial_stiffness_n_per_mm".to_string(),
                        JsonVal::Num(res.axial_stiffness_n_per_mm),
                    );
                    m.insert(
                        "axial_to_bending_ratio".to_string(),
                        JsonVal::Num(res.axial_to_bending_ratio),
                    );
                    m.insert(
                        "max_stress_mpa".to_string(),
                        JsonVal::Num(res.max_stress_mpa),
                    );
                    m.insert("safety_factor".to_string(), JsonVal::Num(res.safety_factor));
                    m.insert(
                        "passed_sf_gate".to_string(),
                        JsonVal::Bool(res.passed_sf_gate),
                    );
                    JsonVal::Obj(m)
                }
                Err(e) => err_resp(&e),
            }
        }
        "kalman" => {
            let get_num = |k: &str| obj.get(k).and_then(|v| v.as_f64());
            let prior_mean = get_num("prior_mean").unwrap_or(1.0);
            let prior_variance = get_num("prior_variance").unwrap_or(0.25);
            let process_noise = get_num("process_noise").unwrap_or(0.0);
            let measurement_noise = get_num("measurement_noise").unwrap_or(0.01);
            let Some(obs_arr) = obj.get("observations").and_then(|v| v.as_arr()) else {
                return err_resp("missing 'observations' array");
            };
            let mut obs = Vec::with_capacity(obs_arr.len());
            for item in obs_arr {
                let Some(val) = item.as_f64() else {
                    return err_resp("observation elements must be numbers");
                };
                obs.push(val);
            }
            match kalman_calibrate(
                prior_mean,
                prior_variance,
                process_noise,
                measurement_noise,
                &obs,
            ) {
                Ok(res) => {
                    let mut m = BTreeMap::new();
                    m.insert("ok".to_string(), JsonVal::Bool(true));
                    m.insert(
                        "posterior_mean".to_string(),
                        JsonVal::Num(res.posterior_mean),
                    );
                    m.insert(
                        "posterior_variance".to_string(),
                        JsonVal::Num(res.posterior_variance),
                    );
                    m.insert("ci95_low".to_string(), JsonVal::Num(res.ci95_low));
                    m.insert("ci95_high".to_string(), JsonVal::Num(res.ci95_high));
                    m.insert(
                        "innovations".to_string(),
                        JsonVal::Arr(res.innovations.into_iter().map(JsonVal::Num).collect()),
                    );
                    JsonVal::Obj(m)
                }
                Err(e) => err_resp(&e),
            }
        }
        _ => err_resp(&format!("unknown cmd: {}", cmd)),
    }
}

fn main() {
    let stdin = io::stdin();
    let stdout = io::stdout();
    let mut out = stdout.lock();

    for line in stdin.lock().lines() {
        let Ok(line) = line else {
            break;
        };
        let trimmed = line.trim();
        if trimmed.is_empty() {
            continue;
        }
        let resp = match parse_json(trimmed) {
            Ok(req) => handle_request(&req),
            Err(e) => err_resp(&format!("json parse error: {}", e)),
        };
        let _ = writeln!(out, "{}", resp.to_json_string());
        let _ = out.flush();
    }
}
