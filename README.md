
# 🔐 VaultPass

VaultPass is a simple, offline password manager with a graphical interface built in Python.  
It stores your passwords locally in an encrypted file, protected by a master password.

![VaultPass Demo](vaultpass_demo.gif)

## ✨ Features

- **Master password protection** – Unlock your vault with a single strong password.
- **AES‑256 encryption** – All stored passwords are encrypted using Fernet (AES‑128 in CBC mode with HMAC) with a key derived via PBKDF2‑SHA256.
- **Atomic file writes** – Data is never left in a broken state after crashes or power loss.
- **Password generator** – Create strong, random passwords with customisable length and character sets.
- **Strength meter** – Visual and numerical feedback on how strong a generated password is.
- **Clipboard integration** – Copy passwords with one click (clears automatically on exit).
- **Account management** – Add, search, edit, copy, and delete saved account details.
- **Cross‑platform** – Works on Windows, macOS and Linux (uses system‑appropriate directories).

## 🚀 Installation

### Option 1: Download ready‑to‑run executable (easiest)

- **Windows**: [VaultPass.exe](https://github.com/AradPilevarJavid/VaultPass/releases/download/v1.0.0/VaultPass.exe)  
- **Linux**: [Password_Manager-x86_64.AppImage](https://github.com/AradPilevarJavid/VaultPass/releases/download/v1.0.0/Password_Manager-x86_64.AppImage)  

After downloading, run the file. On Linux you may need to make the AppImage executable:

```bash
chmod +x Password_Manager-x86_64.AppImage
```
```bash
./Password_Manager-x86_64.AppImage
```

### Option 2: Run from source
1. **Clone the repository**
   ```bash
    git clone https://github.com/AradPilevarJavid/VaultPass
   ```
   ```bash
    cd vaultpass
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```
   The required packages are:
   - `pygame` – GUI
   - `pyperclip` – clipboard access
   - `cryptography` – encryption and key derivation

3. **Run the application**
   ```bash
   python src/main.py
   ```

> **Note**: On Linux you may need to install `xclip` or `xsel` for clipboard support (`sudo apt install xclip`).

## 📖 Usage

### First launch
The first time you launch VaultPass no vault exists. 
Click **Create Vault** and choose a strong master password (4–128 characters).

### Main menu
After unlocking, you’ll see four options:
- **Add Password** – Manually save a service, username, and password.
- **Manage Saved Passwords** – View, search, edit, copy, or delete entries.
- **Generate Password** – personalize your random password.Configure length and character sets, then copy or save the result.
- **Quit**

### Adding a password
1. Enter the service name (e.g. “guilan.ac.ir”).
2. Enter the username or email for the account (optional).
3. Type or paste the password (hidden by default; click **Show** to view it).
4. Press **Save**.

### Keyboard shortcuts
- Press **Tab** to move to the next field.
- Press **Shift+Tab** to move to the previous field.
- Press **Enter** to submit the current form.
- Press **Escape** to remove focus from the current fields.

### Generating a password
- Adjust the length with the slider (4–32 characters).
- Toggle character sets (uppercase, lowercase, digits, punctuation).
- Click **Generate** – the result and a strength meter appear.
- Use **Copy** to copy to clipboard or **Save to Vault** to jump to the Add screen with the generated password filled in.

### Managing saved passwords
- Use the search bar to filter entries.
- Select an entry to edit its service name, username, or password.
- Click **Save Changes**, **Delete**, or **Copy Password**.
- Scroll through the list with the mouse wheel or the scrollbar.

## 🔒 Security

- The master password is hashed with **PBKDF2‑SHA256** (100,000 iterations) and a random salt stored in `master.json`.
- Passwords are encrypted with a **separate key** derived from the master password using PBKDF2‑SHA256 (200,000 iterations) and a second random salt.
- Encryption is performed with the **Fernet** recipe (AES‑128‑CBC + HMAC‑SHA256) which provides both confidentiality and integrity.
- All writes to disk are **atomic** (write to a temp file, then replace the original) to avoid corruption.
- Passwords **never** appear in plain text on disk and are only decrypted in memory when the vault is unlocked.

> ⚠️ **Keep your master password safe!** If you lose it, your stored passwords cannot be recovered.

## 📁 File locations

| Platform | Vault data directory |
|----------|----------------------|
| Windows  | `%APPDATA%\VaultPass` |
| Linux / macOS | `~/.vaultpass` |

The vault consists of two files:
- `master.json` – contains the master password hash and encryption salts.
- `passwords.json` – the encrypted password store.

## 🛠️ Project structure

```
VaultPass/
├── src/
│   ├── core.py       # encryption, storage, password generation, vault logic
│   ├── main.py       # GUI-only application entry point
│   ├── ui.py         # pygame GUI implementation
│   ├── __init__.py   # Python package marker
├── requirements.txt
└── README.md
```

## 🧪 Requirements

- Python 3.8 or higher
- Dependencies listed in `requirements.txt`
<<<<<<< HEAD

=======
>>>>>>> bf95d8c (added username and service name/enabled editing passwords)

## Windows automatic updates

Frozen Windows builds check the latest GitHub Release at startup. When a newer
`VaultPass.exe` is available, VaultPass downloads the complete executable,
validates its PE header and SHA-256 release digest, then starts a helper process.
That helper waits for the current app to exit, atomically replaces the old
executable, and launches the new version.

To publish an update:

1. Build with `passwordmanager.spec`; the output is `dist/VaultPass.exe`.
2. Update `APP_VERSION` in `src/vaultpass/updater.py` to the release version
   (for example, `1.1.0`) before building. `VAULTPASS_VERSION` can be used as
   a runtime override for testing.
3. Upload `VaultPass.exe` to a GitHub Release whose tag matches that version.
   The release asset must expose GitHub's SHA-256 digest.

Updates are enabled only for frozen Windows executables. Running from source,
or running on Linux/macOS, does not contact the update service.

## 📄 License

This project is licensed under the MIT License – see the [LICENSE](LICENSE) file for details.
---
Enjoy safe and simple password management! 🔐

# TODO
- [ ] make the app online. so that one could log in and access their passwords.
- [ ] connect it to Firefox and chrome.
- [ ] add an update mechanism.like AradPilevarJavid/snake-game.
```

I'm gonna make it private. I also want to implement a complete auto updater mechanism. how can i do that if the repo is private.


I would share the exe online. every one can download the exe but after the first download they have to authenticate to enter the app. maybe by entering a password I would give that password to people in navidmorgh.people outside of navidmorgh would have to fill out a google form for why they want to access the app.
this way it could be public but people who haven't been authenticated can't reach it.

also they would be able to choose to not have a master password at all

maybe I should only make it possible to update
I'm definitely adding an about section 
I'm gonna stick to about section and a footer with only my email.should I make an email like aradpilevarjavid_vaultpass@gmail.com so that i wouldn't get spam emails?

```

















Made with ❤️ by Arad Pilevar Javid
