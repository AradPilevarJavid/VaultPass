use aes::cipher::{block_padding::Pkcs7, BlockDecryptMut, BlockEncryptMut, KeyIvInit};
use aes::Aes128;
use base64::{engine::general_purpose::URL_SAFE, Engine};
use hmac::{Hmac, Mac};
use sha2::Sha256;
use subtle::ConstantTimeEq;
use zeroize::{Zeroize, Zeroizing};

use crate::error::VaultError;

type HmacSha256 = Hmac<Sha256>;
type Aes128CbcEnc = cbc::Encryptor<Aes128>;
type Aes128CbcDec = cbc::Decryptor<Aes128>;

pub const MASTER_ITERATIONS: u32 = 100_000;
pub const FILE_ITERATIONS: u32 = 200_000;
pub const SALT_LEN: usize = 16;

const FERNET_VERSION: u8 = 0x80;

pub fn hex_encode(bytes: &[u8]) -> String {
    const HEX: &[u8; 16] = b"0123456789abcdef";
    let mut out = String::with_capacity(bytes.len() * 2);
    for byte in bytes {
        out.push(HEX[(byte >> 4) as usize] as char);
        out.push(HEX[(byte & 0x0f) as usize] as char);
    }
    out
}

pub fn hex_decode(input: &str) -> Option<Vec<u8>> {
    if !input.len().is_multiple_of(2) {
        return None;
    }
    let bytes = input.as_bytes();
    let mut out = Vec::with_capacity(bytes.len() / 2);
    for pair in bytes.as_chunks::<2>().0 {
        let high = hex_value(pair[0])?;
        let low = hex_value(pair[1])?;
        out.push((high << 4) | low);
    }
    Some(out)
}

fn hex_value(byte: u8) -> Option<u8> {
    match byte {
        b'0'..=b'9' => Some(byte - b'0'),
        b'a'..=b'f' => Some(byte - b'a' + 10),
        b'A'..=b'F' => Some(byte - b'A' + 10),
        _ => None,
    }
}

pub fn random_bytes(len: usize) -> Result<Vec<u8>, VaultError> {
    let mut bytes = vec![0u8; len];
    getrandom::getrandom(&mut bytes)
        .map_err(|exc| VaultError::Crypto(format!("could not read random bytes: {exc}")))?;
    Ok(bytes)
}

/// PBKDF2-HMAC-SHA256 master-password verifier (100,000 iterations).
pub fn hash_password(password: &str, salt: &[u8]) -> String {
    let mut output = Zeroizing::new([0u8; 32]);
    pbkdf2::pbkdf2_hmac::<Sha256>(
        password.as_bytes(),
        salt,
        MASTER_ITERATIONS,
        &mut output[..],
    );
    hex_encode(&output[..])
}

/// Constant-time master-password verifier comparison.
pub fn verify_password(password: &str, salt: &[u8], expected_hash: &str) -> bool {
    let actual = hash_password(password, salt);
    let actual_bytes = actual.as_bytes();
    let expected_bytes = expected_hash.as_bytes();
    if actual_bytes.len() != expected_bytes.len() {
        return false;
    }
    actual_bytes.ct_eq(expected_bytes).into()
}

/// Derive the 32-byte file encryption key with PBKDF2-HMAC-SHA256
/// (200,000 iterations) from the master password and the file salt.
fn derive_file_key(master_password: &str, salt: &[u8]) -> Zeroizing<[u8; 32]> {
    let mut key = Zeroizing::new([0u8; 32]);
    pbkdf2::pbkdf2_hmac::<Sha256>(
        master_password.as_bytes(),
        salt,
        FILE_ITERATIONS,
        &mut key[..],
    );
    key
}

fn split_key(key: &[u8; 32]) -> ([u8; 16], [u8; 16]) {
    let mut signing = [0u8; 16];
    let mut encryption = [0u8; 16];
    signing.copy_from_slice(&key[..16]);
    encryption.copy_from_slice(&key[16..]);
    (signing, encryption)
}

/// Fernet-compatible authenticated encryption. The token is base64url encoded
/// with padding and uses AES-128-CBC + PKCS7 + HMAC-SHA256.
pub fn encrypt_payload(
    master_password: &str,
    salt: &[u8],
    plaintext: &[u8],
) -> Result<Vec<u8>, VaultError> {
    let key = derive_file_key(master_password, salt);
    let (mut signing_key, mut encryption_key) = split_key(&key);
    let result = (|| {
        let mut iv = [0u8; 16];
        getrandom::getrandom(&mut iv)
            .map_err(|exc| VaultError::Crypto(format!("could not read random bytes: {exc}")))?;

        let ciphertext = Aes128CbcEnc::new_from_slices(&encryption_key, &iv)
            .map_err(|_| VaultError::Crypto("could not initialize cipher".into()))?
            .encrypt_padded_vec_mut::<Pkcs7>(plaintext);

        let timestamp = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap_or_default()
            .as_secs();

        let mut message = Vec::with_capacity(1 + 8 + 16 + ciphertext.len());
        message.push(FERNET_VERSION);
        message.extend_from_slice(&timestamp.to_be_bytes());
        message.extend_from_slice(&iv);
        message.extend_from_slice(&ciphertext);

        let mut mac = HmacSha256::new_from_slice(&signing_key)
            .map_err(|_| VaultError::Crypto("could not initialize authenticator".into()))?;
        mac.update(&message);
        let tag = mac.finalize().into_bytes();
        message.extend_from_slice(&tag);

        Ok(URL_SAFE.encode(message).into_bytes())
    })();
    signing_key.zeroize();
    encryption_key.zeroize();
    result
}

/// Fernet-compatible authenticated decryption. Any empty, malformed, tampered,
/// or wrongly keyed ciphertext is a typed error, never an empty vault.
pub fn decrypt_payload(
    master_password: &str,
    salt: &[u8],
    token: &[u8],
) -> Result<Vec<u8>, VaultError> {
    if token.is_empty() {
        return Err(VaultError::Decryption("vault data file is empty".into()));
    }
    let token_str = std::str::from_utf8(token)
        .map_err(|_| VaultError::Decryption("could not decrypt vault data file".into()))?;
    let decoded = URL_SAFE
        .decode(token_str)
        .map_err(|_| VaultError::Decryption("could not decrypt vault data file".into()))?;

    const HEADER_LEN: usize = 1 + 8 + 16;
    const MIN_LEN: usize = HEADER_LEN + 16 + 32;
    if decoded.len() < MIN_LEN || decoded[0] != FERNET_VERSION {
        return Err(VaultError::Decryption(
            "could not decrypt vault data file".into(),
        ));
    }
    let iv = &decoded[9..25];
    let split = decoded.len() - 32;
    let message = &decoded[..split];
    let tag = &decoded[split..];

    let key = derive_file_key(master_password, salt);
    let (mut signing_key, mut encryption_key) = split_key(&key);
    let result = (|| {
        let mut mac = HmacSha256::new_from_slice(&signing_key)
            .map_err(|_| VaultError::Decryption("could not decrypt vault data file".into()))?;
        mac.update(message);
        let expected = mac.finalize().into_bytes();
        if !bool::from(expected.as_slice().ct_eq(tag)) {
            return Err(VaultError::Decryption(
                "could not decrypt vault data file".into(),
            ));
        }

        let ciphertext = &decoded[HEADER_LEN..split];
        Aes128CbcDec::new_from_slices(&encryption_key, iv)
            .map_err(|_| VaultError::Decryption("could not decrypt vault data file".into()))?
            .decrypt_padded_vec_mut::<Pkcs7>(ciphertext)
            .map_err(|_| VaultError::Decryption("could not decrypt vault data file".into()))
    })();
    signing_key.zeroize();
    encryption_key.zeroize();
    result
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn hex_roundtrip_and_rejects_invalid() {
        assert_eq!(hex_encode(&[0x00, 0xab, 0xff]), "00abff");
        assert_eq!(hex_decode("00ABff"), Some(vec![0x00, 0xab, 0xff]));
        assert_eq!(hex_decode("0"), None);
        assert_eq!(hex_decode("zz"), None);
    }

    #[test]
    fn hash_password_matches_python_reference() {
        // Generated by the Python reference implementation.
        let salt = b"0123456789abcdef";
        assert_eq!(
            hash_password("synthetic-master-password", salt),
            "0bbcdf901961a02d36fcc5da1df51da36663063ae3add8180a3c031ed2dd8b5d"
        );
    }

    #[test]
    fn fernet_roundtrip_and_tamper_rejection() {
        let key_password = "synthetic-master-password";
        let salt = b"0123456789abcdef";
        let token = encrypt_payload(key_password, salt, b"{\"a\":1}").unwrap();
        assert_eq!(
            decrypt_payload(key_password, salt, &token).unwrap(),
            b"{\"a\":1}"
        );

        let mut tampered = token.clone();
        let last = tampered.len() - 2;
        tampered[last] = if tampered[last] == b'A' { b'B' } else { b'A' };
        assert!(matches!(
            decrypt_payload(key_password, salt, &tampered),
            Err(VaultError::Decryption(_))
        ));
        assert!(matches!(
            decrypt_payload("wrong", salt, &token),
            Err(VaultError::Decryption(_))
        ));
        assert!(matches!(
            decrypt_payload(key_password, salt, b""),
            Err(VaultError::Decryption(_))
        ));
    }
}
