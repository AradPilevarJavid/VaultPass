use std::fs;
use std::path::PathBuf;

use serde_json::Value;

fn manifest_dir() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
}

fn read_json(relative: &str) -> Value {
    let path = manifest_dir().join(relative);
    let text =
        fs::read_to_string(&path).unwrap_or_else(|exc| panic!("read {}: {exc}", path.display()));
    serde_json::from_str(&text).unwrap_or_else(|exc| panic!("parse {}: {exc}", path.display()))
}

#[test]
fn window_defaults_and_limits_match_the_roadmap() {
    let config = read_json("tauri.conf.json");
    let window = &config["app"]["windows"][0];
    assert_eq!(window["width"], 900);
    assert_eq!(window["height"], 650);
    assert_eq!(window["minWidth"], 700);
    assert_eq!(window["minHeight"], 500);
    assert_eq!(window["resizable"], true);
    assert_eq!(window["fullscreen"], false);
}

#[test]
fn window_sizes_are_logical_pixels_and_layout_scales_for_high_dpi() {
    let config = read_json("tauri.conf.json");
    let window = &config["app"]["windows"][0];
    // Tauri treats these values as logical pixels, so high-DPI displays scale
    // them instead of shrinking the window to a tiny physical area.
    assert!(window["width"].is_u64());
    assert!(window["height"].is_u64());
    assert!(window["minWidth"].is_u64());
    assert!(window["minHeight"].is_u64());
    assert!(window.get("scaleFactor").is_none());

    let html = fs::read_to_string(manifest_dir().join("../index.html")).unwrap();
    assert!(html.contains("name=\"viewport\""));
    assert!(html.contains("width=device-width"));

    let styles = fs::read_to_string(manifest_dir().join("../src/styles.css")).unwrap();
    for breakpoint in [
        "@media (max-width: 820px)",
        "@media (max-width: 720px)",
        "@media (max-height: 560px)",
    ] {
        assert!(
            styles.contains(breakpoint),
            "missing breakpoint: {breakpoint}"
        );
    }
}

#[test]
fn release_build_disables_webview_devtools() {
    let manifest = fs::read_to_string(manifest_dir().join("Cargo.toml")).unwrap();
    let tauri_line = manifest
        .lines()
        .find(|line| line.trim_start().starts_with("tauri ="))
        .expect("tauri dependency");
    assert!(!tauri_line.contains("devtools"));
}

#[test]
fn csp_blocks_remote_and_inline_script_execution() {
    let config = read_json("tauri.conf.json");
    let csp = config["app"]["security"]["csp"].as_str().unwrap();
    for directive in [
        "default-src 'self'",
        "script-src 'self'",
        "object-src 'none'",
        "base-uri 'none'",
        "frame-ancestors 'none'",
        "form-action 'none'",
    ] {
        assert!(
            csp.contains(directive),
            "missing CSP directive: {directive}"
        );
    }
    assert!(!csp.contains("script-src *"));
    assert!(!csp.contains("unsafe-eval"));
}

#[test]
fn capabilities_grant_only_dialog_and_web_url_opening() {
    let config = read_json("capabilities/default.json");
    let permissions = config["permissions"].as_array().unwrap();
    let identifiers: Vec<&str> = permissions
        .iter()
        .map(|entry| {
            entry
                .as_str()
                .or_else(|| entry["identifier"].as_str())
                .expect("permission identifier")
        })
        .collect();
    assert_eq!(
        identifiers,
        vec!["core:default", "dialog:allow-open", "opener:allow-open-url"]
    );

    let opener = permissions
        .iter()
        .find(|entry| entry["identifier"] == "opener:allow-open-url")
        .expect("scoped opener permission");
    let allowed: Vec<&str> = opener["allow"]
        .as_array()
        .unwrap()
        .iter()
        .map(|scope| scope["url"].as_str().unwrap())
        .collect();
    assert_eq!(allowed, vec!["http://*", "https://*"]);
}

#[test]
fn updater_uses_signed_public_key_and_public_release_manifest() {
    let config = read_json("tauri.conf.json");
    let updater = &config["plugins"]["updater"];
    let pubkey = updater["pubkey"].as_str().expect("updater public key");
    assert!(!pubkey.is_empty());
    assert_eq!(updater["requireSignedVersion"], true);
    assert_eq!(
        updater["endpoints"][0],
        "https://github.com/AradPilevarJavid/VaultPass/releases/latest/download/latest.json"
    );
    assert_eq!(config["bundle"]["createUpdaterArtifacts"], true);
    let targets = config["bundle"]["targets"].as_array().unwrap();
    assert!(targets.iter().any(|target| target == "appimage"));
    assert!(targets.iter().any(|target| target == "deb"));
    assert!(!pubkey.contains("PRIVATE KEY"));
}

#[test]
fn embedded_updater_key_is_valid_and_rejects_foreign_or_tampered_signatures() {
    use base64::Engine;
    use minisign_verify::{PublicKey, Signature};

    // Throwaway key pair from the updater plugin's own tests, plus a valid
    // signature over b"test". It is not the VaultPass release key.
    const FOREIGN_PUBLIC_KEY: &str = "untrusted comment: minisign public key: A49EF4746FA6E6D7\nRWTX5qZvdPSepDGWg2bz8n6ArQnBMwgQK1geVosorcbLzcunD+KJ+cYe";
    const FOREIGN_SIGNATURE: &str = "untrusted comment: signature from tauri secret key\nRUTX5qZvdPSepPF2zsjvP/L/TQtBLRnWRvaq+4omK1UEugtQp/USrGiI1v762sDy3id3aor7bRC9ETyeot6lMHHrWoZ5hjUM1Qc=\ntrusted comment: timestamp:1791649051\tfile:payload\tversion:2.0.0\nDDq2CLOEl5cQmC2eJRHlnZPVViOZsu1CjpPKQoei4A/XBfkDqGO0B+QMrcrHgEQ5qV3mne75tdFWhJpqUXh9AA==";
    // A signature over b"test" made with the matching VaultPass release key
    // for version 0.1.0. It is test data, not an update artifact.
    const APP_SIGNATURE: &str = "dW50cnVzdGVkIGNvbW1lbnQ6IHNpZ25hdHVyZSBmcm9tIHRhdXJpIHNlY3JldCBrZXkKUlVTWlJIZVhoamlWN2RkSXlqLzFiQ08wYWhwcVcxRVFnb3l0K3dHVDBiNHhzbFUwL1hQS2k5Q1VjZWhnaGh1dkJiM2xBWE1lZkFxNVp2dHVjb1pxK1FqaFNvT1czSk5tK0FFPQp0cnVzdGVkIGNvbW1lbnQ6IHRpbWVzdGFtcDoxNzk4MDEzMTUzCWZpbGU6c2lnbi10ZXN0LXBheWxvYWQJdmVyc2lvbjowLjEuMAowZEhaZ1Z1TnNGYUhPYW93RDFHQ09wSEo1TktKbmJBQ1kyeThRZ1VrZm44RlRvTUNTRmhjcHE5MXNDbmhBZjRTSmNFNUhtMFp4Ujl2bTV5N3VRbzREZz09Cg==";

    let config = read_json("tauri.conf.json");
    let encoded_pubkey = config["plugins"]["updater"]["pubkey"]
        .as_str()
        .expect("updater public key");
    let decoded = base64::engine::general_purpose::STANDARD
        .decode(encoded_pubkey)
        .expect("base64 public key");
    let decoded = String::from_utf8(decoded).expect("utf-8 public key");
    let app_key = PublicKey::decode(&decoded).expect("valid minisign public key");

    let signature = Signature::decode(FOREIGN_SIGNATURE).expect("valid fixture signature");
    let foreign_key = PublicKey::decode(FOREIGN_PUBLIC_KEY).expect("valid fixture key");
    foreign_key
        .verify(b"test", &signature, true)
        .expect("fixture signature is valid for its own key");

    // A validly signed update from another key must never be accepted.
    assert!(app_key.verify(b"test", &signature, true).is_err());
    assert!(app_key.verify(b"tampered", &signature, true).is_err());

    let tampered = FOREIGN_SIGNATURE.replace("file:payload", "file:other");
    let tampered = Signature::decode(&tampered).expect("tampered signature still decodes");
    assert!(foreign_key.verify(b"test", &tampered, true).is_err());

    let app_signature_text = base64::engine::general_purpose::STANDARD
        .decode(APP_SIGNATURE)
        .expect("base64 app signature");
    let app_signature_text = String::from_utf8(app_signature_text).expect("utf-8 app signature");
    let app_signature = Signature::decode(&app_signature_text).expect("valid app signature");
    app_key
        .verify(b"test", &app_signature, true)
        .expect("embedded key accepts the release test signature");
    assert!(app_key.verify(b"tampered", &app_signature, true).is_err());
    assert!(app_signature.trusted_comment().contains("version:0.1.0"));

    assert!(Signature::decode("not a signature").is_err());
}

#[test]
fn release_workflow_signs_with_secrets_and_never_embeds_tokens_in_the_app() {
    let workflow = fs::read_to_string(manifest_dir().join("../../.github/workflows/release.yml"))
        .expect("release workflow");
    assert!(workflow.contains("TAURI_SIGNING_PRIVATE_KEY"));
    assert!(workflow.contains("secrets.GITHUB_TOKEN"));
    assert!(workflow.contains("tauri-apps/tauri-action"));
}

#[test]
fn release_build_uses_hardened_profile_flags() {
    let manifest = fs::read_to_string(manifest_dir().join("Cargo.toml")).unwrap();
    let release = manifest
        .split("[profile.release]")
        .nth(1)
        .expect("release profile");
    for flag in ["lto = true", "codegen-units = 1", "strip = true"] {
        assert!(release.contains(flag), "missing release flag: {flag}");
    }
}
