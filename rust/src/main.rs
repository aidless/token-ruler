use std::env;
use std::fs;
use std::path::Path;
use std::process;

const METHODS: [&str; 3] = ["char4", "word", "tiktoken"];

fn usage() -> ! {
    eprintln!(
        "usage: token-ruler measure --before PATH --after PATH [--method char4|word|tiktoken]"
    );
    eprintln!("       token-ruler bench --cases DIR [--method char4|word|tiktoken]");
    process::exit(2);
}

fn read(path: &Path) -> String {
    match fs::read_to_string(path) {
        Ok(s) => normalize_newlines(&s),
        Err(e) => {
            eprintln!("token-ruler: cannot read {}: {}", path.display(), e);
            process::exit(1);
        }
    }
}

fn estimate(text: &str, method: &str) -> (usize, String) {
    match method {
        "word" => (text.split_whitespace().count(), "word".to_string()),
        "tiktoken" => match tiktoken_rs::cl100k_base() {
            Ok(bpe) => (bpe.encode_ordinary(text).len(), "tiktoken".to_string()),
            Err(_) => (char4(text), "char4".to_string()),
        },
        _ => (char4(text), "char4".to_string()),
    }
}

/// Python's text mode uses universal newlines: CRLF and lone CR become LF.
/// Match that so the byte-for-byte comparison against the Python CLI holds.
fn normalize_newlines(s: &str) -> String {
    s.replace("\r\n", "\n").replace('\r', "\n")
}

fn char4(text: &str) -> usize {
    text.chars().count().div_ceil(4)
}

fn py_float(v: f64) -> String {
    if v == 0.0 {
        return "0.0".to_string();
    }
    if v.fract() == 0.0 {
        format!("{:.1}", v)
    } else {
        format!("{}", v)
    }
}

/// Python's round(x, 2) is half-to-even at the decimal level. The previous
/// epsilon-based version was fragile on values like 2.675; going through
/// `format!("{:.2}", v)` gives the same decimal rounding as Python for the
/// values this CLI produces.
fn round2(v: f64) -> f64 {
    format!("{:.2}", v).parse::<f64>().unwrap_or(v)
}

#[derive(serde::Serialize)]
struct Out<'a> {
    before_tokens: usize,
    after_tokens: usize,
    saved: i64,
    saved_pct: Option<f64>,
    method: &'a str,
}

struct Row {
    case: String,
    before: usize,
    after: usize,
    saved: i64,
    saved_pct: Option<f64>,
    method: String,
}

fn measure(before: &str, after: &str, method: &str) -> Row {
    let (before_tokens, effective) = estimate(before, method);
    let (after_tokens, _) = estimate(after, &effective);
    let saved = before_tokens as i64 - after_tokens as i64;
    let saved_pct = if before_tokens == 0 {
        None
    } else {
        Some(round2(saved as f64 / before_tokens as f64 * 100.0))
    };
    Row {
        case: String::new(),
        before: before_tokens,
        after: after_tokens,
        saved,
        saved_pct,
        method: effective,
    }
}

fn measure_json(row: &Row) -> String {
    let compact = serde_json::to_string(&Out {
        before_tokens: row.before,
        after_tokens: row.after,
        saved: row.saved,
        saved_pct: row.saved_pct,
        method: &row.method,
    });
    let compact = match compact {
        Ok(v) => v,
        Err(e) => {
            eprintln!("token-ruler: cannot serialize result: {}", e);
            process::exit(1);
        }
    };
    // Python's json.dumps uses ", " and ": " by default; serde_json emits
    // compact JSON. The only string value is a fixed method name, so the
    // replacement cannot touch a user-controlled payload.
    compact.replace(':', ": ").replace(',', ", ")
}

fn parse_arg<'a>(args: &'a [String], name: &str) -> Option<&'a str> {
    let mut i = 0;
    while i < args.len() {
        if args[i] == name {
            return args.get(i + 1).map(|s| s.as_str());
        }
        if let Some(v) = args[i].strip_prefix(&format!("{}=", name)) {
            return Some(v);
        }
        i += 1;
    }
    None
}

fn validate_method(m: &str) -> String {
    if METHODS.contains(&m) {
        m.to_string()
    } else {
        usage()
    }
}

fn run_measure(args: &[String]) -> i32 {
    let before = parse_arg(args, "--before").unwrap_or_else(|| usage());
    let after = parse_arg(args, "--after").unwrap_or_else(|| usage());
    let method = validate_method(parse_arg(args, "--method").unwrap_or("char4"));
    let b = read(Path::new(before));
    let a = read(Path::new(after));
    let row = measure(&b, &a, &method);
    println!("{}", measure_json(&row));
    0
}

fn pairs(dir: &Path) -> Vec<String> {
    let mut names = Vec::new();
    let entries = match fs::read_dir(dir) {
        Ok(e) => e,
        Err(_) => {
            eprintln!("token-ruler: not a directory: {}", dir.display());
            process::exit(1);
        }
    };
    for entry in entries.flatten() {
        let name = entry.file_name().to_string_lossy().to_string();
        if name.starts_with("before_") && name.ends_with(".txt") {
            names.push(name[7..name.len() - 4].to_string());
        }
    }
    names.sort();
    names
}

fn run_bench(args: &[String]) -> i32 {
    let cases = parse_arg(args, "--cases").unwrap_or_else(|| usage());
    let method = validate_method(parse_arg(args, "--method").unwrap_or("char4"));
    let dir = Path::new(cases);
    let names = pairs(dir);
    if names.is_empty() {
        eprintln!("token-ruler: no before_*.txt in {}", dir.display());
        return 1;
    }
    let mut rows = Vec::new();
    for name in names {
        let before_path = dir.join(format!("before_{}.txt", name));
        let after_path = dir.join(format!("after_{}.txt", name));
        if !after_path.is_file() {
            eprintln!(
                "token-ruler: missing pair for case {:?}: {}",
                name,
                after_path.display()
            );
            return 1;
        }
        let b = read(&before_path);
        let a = read(&after_path);
        let mut row = measure(&b, &a, &method);
        row.case = name;
        rows.push(row);
    }
    let mut out = String::new();
    out.push_str("| case | before_tokens | after_tokens | saved | saved_pct | method |\n");
    out.push_str("|---|---:|---:|---:|---:|---|\n");
    for r in &rows {
        let pct = match r.saved_pct {
            Some(v) => py_float(v),
            None => "n/a".to_string(),
        };
        out.push_str(&format!(
            "| {} | {} | {} | {} | {} | {} |\n",
            r.case, r.before, r.after, r.saved, pct, r.method
        ));
    }
    let n = rows.len() as f64;
    let mean_before = round2(rows.iter().map(|r| r.before as f64).sum::<f64>() / n);
    let mean_after = round2(rows.iter().map(|r| r.after as f64).sum::<f64>() / n);
    let mean_saved = round2(rows.iter().map(|r| r.saved as f64).sum::<f64>() / n);
    let pcts: Vec<f64> = rows.iter().filter_map(|r| r.saved_pct).collect();
    let mean_pct = if pcts.is_empty() {
        "n/a".to_string()
    } else {
        py_float(round2(pcts.iter().sum::<f64>() / pcts.len() as f64))
    };
    out.push_str(&format!(
        "| **均值 (n={})** | {} | {} | {} | {} | {} |",
        rows.len(),
        py_float(mean_before),
        py_float(mean_after),
        py_float(mean_saved),
        mean_pct,
        rows[0].method
    ));
    println!("{}", out);
    0
}

fn main() {
    let args: Vec<String> = env::args().skip(1).collect();
    if args.is_empty() || args[0] == "--help" || args[0] == "-h" {
        usage();
    }
    let code = match args[0].as_str() {
        "measure" => run_measure(&args[1..]),
        "bench" => run_bench(&args[1..]),
        _ => usage(),
    };
    process::exit(code);
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn char4_is_ceiling_of_quarter() {
        for s in ["", "a", "abcd", "abcde", "中文", "🙂🙂🙂🙂🙂"] {
            assert_eq!(char4(s), s.chars().count().div_ceil(4), "{s:?}");
        }
    }

    #[test]
    fn normalize_newlines_is_universal_and_idempotent() {
        assert_eq!(normalize_newlines("a\r\nb\rc\n"), "a\nb\nc\n");
        let once = normalize_newlines("a\r\nb\rc\n");
        assert_eq!(normalize_newlines(&once), once);
    }

    #[test]
    fn round2_matches_python_half_even_cases() {
        for (v, want) in [(0.125, 0.12), (2.675, 2.67), (44.225, 44.23), (0.0, 0.0)] {
            assert_eq!(round2(v), want, "{v}");
        }
    }

    #[test]
    fn measure_conserves_the_difference() {
        for (b, a) in [
            ("", ""),
            ("abcd", "ab"),
            ("中文中文", "中文"),
            ("a\r\nb", "a\nb"),
        ] {
            let row = measure(b, a, "char4");
            assert_eq!(row.saved, row.before as i64 - row.after as i64);
            assert_eq!(row.saved_pct.is_none(), row.before == 0);
        }
    }

    #[test]
    fn every_method_returns_a_known_label() {
        for m in METHODS {
            let (_, effective) = estimate("abc", m);
            assert!(METHODS.contains(&effective.as_str()), "{m} -> {effective}");
        }
    }

    #[test]
    fn json_has_python_style_separators_and_round_trips() {
        let row = measure("abcd", "ab", "char4");
        let s = measure_json(&row);
        assert!(s.contains("\": "), "{s}");
        assert!(s.contains(", "), "{s}");
        let v: serde_json::Value = serde_json::from_str(&s).unwrap();
        assert_eq!(v["before_tokens"], 1);
        assert_eq!(v["method"], "char4");
    }
}
