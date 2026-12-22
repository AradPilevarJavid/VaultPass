use std::collections::HashSet;

use rand::rngs::OsRng;
use rand::Rng;
use serde::{Deserialize, Serialize};
use thiserror::Error;

const UPPER: &str = "ABCDEFGHIJKLMNOPQRSTUVWXYZ";
const LOWER: &str = "abcdefghijklmnopqrstuvwxyz";
const DIGITS: &str = "0123456789";
const PUNCTUATION: &str = r##"!"#$%&'()*+,-./:;<=>?@[\]^_`{|}~"##;
const FALLBACK: &str = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789";

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(default)]
pub struct PasswordOptions {
    pub upper: bool,
    pub lower: bool,
    pub digits: bool,
    pub punctuation: bool,
}

impl Default for PasswordOptions {
    fn default() -> Self {
        Self {
            upper: true,
            lower: true,
            digits: true,
            punctuation: true,
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq, Error)]
pub enum PasswordStrengthError {
    #[error("length must be at least 4")]
    TooShort,
}

/// Generate a password from the selected character sets. When no set is
/// selected the reference fallback (ASCII letters and digits) is used.
pub fn generate_password(length: usize, options: PasswordOptions) -> String {
    let mut charset = String::new();
    if options.upper {
        charset.push_str(UPPER);
    }
    if options.lower {
        charset.push_str(LOWER);
    }
    if options.digits {
        charset.push_str(DIGITS);
    }
    if options.punctuation {
        charset.push_str(PUNCTUATION);
    }
    if charset.is_empty() {
        charset.push_str(FALLBACK);
    }
    let chars: Vec<char> = charset.chars().collect();
    let mut rng = OsRng;
    (0..length)
        .map(|_| chars[rng.gen_range(0..chars.len())])
        .collect()
}

/// Return the application's password strength score (port of the Python
/// reference scoring rules).
pub fn check_password_strength(password: &str) -> Result<i32, PasswordStrengthError> {
    let length = password.chars().count();
    if length < 4 {
        return Err(PasswordStrengthError::TooShort);
    }
    let mut points: i32 = 100;
    if length < 8 {
        points -= ((8 - length) as i32) * 10;
    }
    if length > 16 {
        return Ok(100);
    }
    let unique: HashSet<char> = password.chars().collect();
    let repetition = (length - unique.len()) as i32;
    points -= 5 * repetition;
    Ok(points.max(0))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn generates_requested_length_and_charsets() {
        let options = PasswordOptions {
            upper: false,
            lower: false,
            digits: true,
            punctuation: false,
        };
        let value = generate_password(64, options);
        assert_eq!(value.len(), 64);
        assert!(value.chars().all(|c| c.is_ascii_digit()));

        let fallback = generate_password(
            32,
            PasswordOptions {
                upper: false,
                lower: false,
                digits: false,
                punctuation: false,
            },
        );
        assert_eq!(fallback.len(), 32);
        assert!(fallback.chars().all(|c| c.is_ascii_alphanumeric()));
    }

    #[test]
    fn strength_matches_python_scores() {
        assert_eq!(
            check_password_strength("abc"),
            Err(PasswordStrengthError::TooShort)
        );
        assert_eq!(check_password_strength("abcd"), Ok(60));
        assert_eq!(check_password_strength("aaaa"), Ok(45));
        assert_eq!(check_password_strength("abcdefgh"), Ok(100));
        assert_eq!(check_password_strength("abcdefghijklmnopq"), Ok(100));
        assert_eq!(check_password_strength("aabbccdd"), Ok(80));
    }
}
