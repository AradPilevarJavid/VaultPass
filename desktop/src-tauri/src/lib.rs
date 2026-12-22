mod backend;

use serde::{Deserialize, Serialize};
use tauri::{AppHandle, Manager, State};
use tauri_plugin_clipboard_manager::ClipboardExt;
use tauri_plugin_opener::OpenerExt;
use tauri_plugin_updater::UpdaterExt;
use vault_core::{PasswordOptions, VaultPaths};

use crate::backend::{
    ApiError, AppBackend, CredentialDetail, CredentialSummary, GeneratedPassword, Scope,
    VaultStatus,
};
use vault_core::ImportResult;

#[tauri::command]
fn vault_status(state: State<'_, AppBackend>) -> Result<VaultStatus, ApiError> {
    state.status()
}

#[tauri::command]
fn create_vault(password: String, state: State<'_, AppBackend>) -> Result<VaultStatus, ApiError> {
    state.create_vault(&password)
}

#[tauri::command]
fn unlock_vault(password: String, state: State<'_, AppBackend>) -> Result<bool, ApiError> {
    state.unlock_vault(&password)
}

#[tauri::command]
fn lock_vault(state: State<'_, AppBackend>) -> Result<(), ApiError> {
    state.lock_vault()
}

#[tauri::command]
fn list_credentials(
    scope: String,
    state: State<'_, AppBackend>,
) -> Result<Vec<CredentialSummary>, ApiError> {
    state.list_credentials(Scope::parse(&scope)?)
}

#[tauri::command]
fn get_credential(
    scope: String,
    key: String,
    state: State<'_, AppBackend>,
) -> Result<CredentialDetail, ApiError> {
    state.get_credential(Scope::parse(&scope)?, &key)
}

#[tauri::command]
fn save_credential(
    scope: String,
    service: String,
    username: String,
    password: String,
    state: State<'_, AppBackend>,
) -> Result<(), ApiError> {
    state.save_credential(Scope::parse(&scope)?, &service, &username, &password)
}

#[tauri::command]
fn save_new_credential(
    scope: String,
    service: String,
    username: String,
    password: String,
    state: State<'_, AppBackend>,
) -> Result<CredentialSummary, ApiError> {
    state.save_new_credential(Scope::parse(&scope)?, &service, &username, &password)
}

#[tauri::command]
fn update_credential(
    scope: String,
    old_key: String,
    service: String,
    username: String,
    password: String,
    state: State<'_, AppBackend>,
) -> Result<Option<String>, ApiError> {
    state.update_credential(
        Scope::parse(&scope)?,
        &old_key,
        &service,
        &username,
        &password,
    )
}

#[tauri::command]
fn delete_credential(
    scope: String,
    key: String,
    state: State<'_, AppBackend>,
) -> Result<bool, ApiError> {
    state.delete_credential(Scope::parse(&scope)?, &key)
}

#[tauri::command]
fn reorder_credentials(
    scope: String,
    order: Vec<String>,
    state: State<'_, AppBackend>,
) -> Result<(), ApiError> {
    state.reorder_credentials(Scope::parse(&scope)?, &order)
}

#[tauri::command]
fn copy_credential_password(
    app: AppHandle,
    scope: String,
    key: String,
    state: State<'_, AppBackend>,
) -> Result<(), ApiError> {
    let password = state.password_for_copy(Scope::parse(&scope)?, &key)?;
    app.clipboard()
        .write_secret(password.as_str())
        .map_err(|_| ApiError::new("CLIPBOARD_UNAVAILABLE", "Clipboard unavailable"))
}

#[tauri::command]
fn copy_generated_password(app: AppHandle, password: String) -> Result<(), ApiError> {
    if password.is_empty() {
        return Err(ApiError::new("VALIDATION", "Generate a password first"));
    }
    app.clipboard()
        .write_secret(password)
        .map_err(|_| ApiError::new("CLIPBOARD_UNAVAILABLE", "Clipboard unavailable"))
}

#[tauri::command]
fn open_credential_service(
    app: AppHandle,
    scope: String,
    key: String,
    state: State<'_, AppBackend>,
) -> Result<String, ApiError> {
    let url = state.open_service(Scope::parse(&scope)?, &key)?;
    app.opener()
        .open_url(url.clone(), None::<&str>)
        .map_err(|_| ApiError::new("OPEN_FAILED", "Could not open the website"))?;
    Ok(url)
}

#[tauri::command]
fn generate_password(
    length: usize,
    options: PasswordOptions,
) -> Result<GeneratedPassword, ApiError> {
    AppBackend::generate_password_static(length, options)
}

#[tauri::command]
fn import_csv(
    path: String,
    browser: String,
    state: State<'_, AppBackend>,
) -> Result<ImportResult, ApiError> {
    state.import_csv(&path, &browser)
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct UpdateInfo {
    pub available: bool,
    pub current_version: String,
    pub version: String,
    pub notes: Option<String>,
}

#[tauri::command]
async fn check_for_update(app: AppHandle) -> Result<UpdateInfo, ApiError> {
    let current_version = app.package_info().version.to_string();
    let updater = app.updater().map_err(|_| {
        ApiError::new(
            "UPDATE_UNAVAILABLE",
            "Update checking is unavailable in this build",
        )
    })?;
    let update = updater.check().await.map_err(|_| {
        ApiError::new(
            "UPDATE_CHECK_FAILED",
            "Could not check for updates. Try again later.",
        )
    })?;
    Ok(match update {
        Some(update) => UpdateInfo {
            available: true,
            current_version,
            version: update.version,
            notes: update.body,
        },
        None => UpdateInfo {
            available: false,
            current_version: current_version.clone(),
            version: current_version,
            notes: None,
        },
    })
}

#[tauri::command]
async fn install_update(app: AppHandle) -> Result<(), ApiError> {
    let updater = app.updater().map_err(|_| {
        ApiError::new(
            "UPDATE_UNAVAILABLE",
            "Update installation is unavailable in this build",
        )
    })?;
    let update = updater
        .check()
        .await
        .map_err(|_| ApiError::new("UPDATE_CHECK_FAILED", "Could not check for updates"))?
        .ok_or_else(|| ApiError::new("UP_TO_DATE", "VaultPass is already up to date"))?;
    update
        .download_and_install(|_chunk, _total| {}, || {})
        .await
        .map_err(|_| {
            ApiError::new(
                "UPDATE_FAILED",
                "Could not install the update. The update was not applied.",
            )
        })?;
    app.request_restart();
    Ok(())
}

#[tauri::command]
fn quit_app(app: AppHandle) {
    app.exit(0);
}

pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_opener::init())
        .plugin(tauri_plugin_clipboard_manager::init())
        .plugin(tauri_plugin_updater::Builder::new().build())
        .setup(|app| {
            let paths = VaultPaths::resolve_default()
                .map_err(|error| format!("could not resolve vault directory: {error}"))?;
            app.manage(AppBackend::new(paths));
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            vault_status,
            create_vault,
            unlock_vault,
            lock_vault,
            list_credentials,
            get_credential,
            save_credential,
            save_new_credential,
            update_credential,
            delete_credential,
            reorder_credentials,
            copy_credential_password,
            copy_generated_password,
            open_credential_service,
            generate_password,
            import_csv,
            check_for_update,
            install_update,
            quit_app,
        ])
        .run(tauri::generate_context!())
        .expect("error while running VaultPass");
}
