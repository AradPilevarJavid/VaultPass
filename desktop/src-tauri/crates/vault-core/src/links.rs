use url::Url;

/// Validate and normalize a service label into an HTTP(S) URL. Non-HTTP(S)
/// schemes are rejected, and bare hosts must look like website addresses.
pub fn service_url(service: &str) -> Option<String> {
    let value = service.trim();
    if value.is_empty() {
        return None;
    }
    let candidate = if value.contains("://") {
        value.to_string()
    } else {
        if let Some((_, rest)) = value.split_once(':') {
            let colon_before_slash = value
                .find('/')
                .map(|slash| value.find(':').is_some_and(|colon| colon < slash))
                .unwrap_or(true);
            if colon_before_slash && !rest.chars().next().is_some_and(|ch| ch.is_ascii_digit()) {
                return None;
            }
        }
        format!("https://{value}")
    };
    let parsed = Url::parse(&candidate).ok()?;
    match parsed.scheme() {
        "http" | "https" => {}
        _ => return None,
    }
    if !parsed.username().is_empty() || parsed.password().is_some() {
        return None;
    }
    let host = parsed.host_str()?;
    if host.is_empty() {
        return None;
    }
    let lower = host.to_ascii_lowercase();
    let local = matches!(lower.as_str(), "localhost" | "127.0.0.1" | "::1" | "[::1]");
    if !host.contains('.') && !local {
        return None;
    }
    Some(candidate)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn accepts_http_and_https_addresses() {
        assert_eq!(
            service_url("example.com"),
            Some("https://example.com".to_string())
        );
        assert_eq!(
            service_url("https://example.com/login"),
            Some("https://example.com/login".to_string())
        );
        assert_eq!(
            service_url("HTTP://example.com"),
            Some("HTTP://example.com".to_string())
        );
        assert_eq!(
            service_url("localhost:8080"),
            Some("https://localhost:8080".to_string())
        );
        assert_eq!(
            service_url("127.0.0.1"),
            Some("https://127.0.0.1".to_string())
        );
    }

    #[test]
    fn rejects_non_http_schemes_and_non_websites() {
        assert_eq!(service_url(""), None);
        assert_eq!(service_url("   "), None);
        assert_eq!(service_url("plainword"), None);
        assert_eq!(service_url("javascript://example.com"), None);
        assert_eq!(service_url("file://example.com"), None);
        assert_eq!(service_url("ftp://example.com"), None);
        assert_eq!(service_url("mailto:user@example.com"), None);
        assert_eq!(service_url("https://"), None);
    }
}
