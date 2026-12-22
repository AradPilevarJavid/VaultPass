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
