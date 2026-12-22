---
name: code-review-security
description: Reviews code as it is written or changed for security vulnerabilities and functional bugs that could harm the user (wrong results, data loss, duplicate actions, broken money/date handling). Use when the user asks for a code review, security check, "is there a bug here", "is this safe", or when a new feature or code change is finished. The report is written in Turkish.
---

# Code Review: Security and Functional Risk

This skill answers two questions:

1. **Security:** Could an attacker leak data, perform unauthorized actions, take over the system, or take the service down because of this code?
2. **Functional correctness:** Apart from security, could the code misbehave and harm the user? (Wrong calculations, lost data, wrong messages, wrong money or dates, freezes, duplicated actions, etc.)

**Language rule:** All instructions in this skill are in English, but the review report you give to the user must be written in Turkish.

## When to apply

- After new code is written or a feature is completed
- When the user asks whether the existing code has security issues or bugs
- When a change (diff, PR, specific files) is to be reviewed

First scope the review: the changed files, the entry points (HTTP endpoint, form, CLI argument, file read, queue message, environment variable), and where the data comes from and where it goes. Focus on the changed code and the code that depends on it, not the whole repository.

## 1. Security checklist

For each item, check whether the code has the relevant situation. Skip items that do not apply, without mentioning them.

**Input validation and injection**
- SQL / NoSQL / LDAP / shell command injection: is user input concatenated into queries or commands instead of parameterized? Is `exec`, `system`, `subprocess(shell=True)`, or `eval` used?
- XSS: is user data rendered into HTML without escaping (`innerHTML`, `dangerouslySetInnerHTML`, `|safe` in templates)?
- Path traversal: if a file path comes from the user, can `../` escape the intended directory?
- SSRF: does the server request a URL supplied by the user? Are internal addresses (127.0.0.1, 169.254.169.254, 10.x) blocked?
- Deserialization: is untrusted data loaded with `pickle`, `yaml.load` (without safe loader), or Java serialization?
- Open redirects and CSRF protection.

**Authentication and authorization**
- Is there an authorization check on every sensitive operation? Is it enforced on the server, not only hidden in the UI?
- IDOR: can a user access another user's record by changing an ID (`/orders/123`)? Is ownership checked?
- Session management: are tokens generated securely, do they expire, and are they invalidated on logout?
- Passwords: stored in plain text? Is a proper hash (bcrypt, argon2, scrypt) used?
- Password reset and email verification: are tokens predictable? Are they single-use?

**Secrets and data**
- Are API keys, passwords, or tokens hard-coded? Is sensitive data written to logs?
- Are error messages and stack traces shown to users?
- Is sensitive data stored unencrypted, or is more data returned than needed (e.g., `password_hash` in an API response)?
- Could `.env` files or key files be committed by accident?

**Cryptography and randomness**
- Is a cryptographic RNG used for security purposes instead of `Math.random()` or Python's `random`?
- Are weak algorithms used (MD5 or SHA1 for passwords, DES, ECB mode)? Is TLS verification disabled (`verify=False`, `rejectUnauthorized: false`)?

**Web and infrastructure**
- Is CORS too broad (e.g., wildcard origin with credentials)?
- Are security headers and cookie flags (`HttpOnly`, `Secure`, `SameSite`) set correctly?
- Are login, OTP, or expensive operations open without rate limiting?
- For file uploads: are type, size, and storage location validated? Could an uploaded file be executed from a web-accessible path?

**Availability and resource use**
- Unbounded loops, unbounded pagination, exponential complexity on large inputs (including ReDoS).
- Unbounded memory growth, leaked connections or file handles.

**Dependencies**
- Do newly added packages have known vulnerabilities or are they untrusted? Are versions pinned?

## 2. Functional bug checklist

This section looks for bugs that could affect the user even when there is no security issue.

**Logic and edge cases**
- Off-by-one errors (loop bounds, zero-based indexing, `<` vs `<=`).
- Are `null` / `undefined` / empty list / zero / negative values handled?
- Missing branches: an `if` without an `else` where one is needed; a `switch` without `default`.
- Equality and type comparisons (`==` vs `===`, string vs number).
- Short-circuit and operator precedence mistakes.

**Error handling**
- Uncaught exceptions, swallowed errors (empty `catch`).
- Is a partial result left behind on failure? (Half-completed payment, half-written file.)
- Missing `await` in async code, unhandled promise rejections.
- External service timeouts, retries, and idempotency.

**Data integrity and concurrency**
- Race conditions when multiple operations run at the same time (e.g., balance check and debit separated by another request).
- Can a record be processed twice? (Double clicks, retried requests.)
- Are transaction boundaries correct? Are multi-table updates atomic?
- Are deletions irreversible? Is there a risk of accidental bulk deletion?

**Money, dates, and units**
- Floating-point arithmetic for money; rounding errors. Use integers (minor units) or Decimal.
- Time zones and daylight saving transitions; date comparisons and day-boundary errors.
- Unit conversions (seconds vs milliseconds, tax included vs excluded).

**Behavior that harms the user experience**
- Wrong or misleading messages (success shown although the operation failed).
- Unsaved data loss, forms being reset unexpectedly.
- Localization: does Turkish casing break anything? (`toLowerCase` / `toUpperCase` with `ı/İ`, `i/I`, locale-dependent comparisons; Turkish characters in file names.)
- Accessibility and breakage across devices or browsers.

**Contracts and integration**
- Do function signatures, API schemas, or database schemas match how they are used?
- Were all callers of a changed function updated?
- Backward compatibility: does it work with existing data and older clients?

## 3. How to assess findings

For each finding, state:

- **Severity:** Critical / High / Medium / Low
- **Location:** `file:line`
- **Problem:** What is wrong?
- **Impact:** What does the user or the system experience? Describe a concrete scenario (e.g., "The user can pay for the same order twice.")
- **Trigger:** What input or state causes it?
- **Fix:** A concrete correction. Include a short code snippet when possible.

Severity criteria:
- **Critical:** Data leak, unauthorized access, remote code execution, money or data loss.
- **High:** Wrong result in a common scenario, weak authentication, service outage.
- **Medium:** Error under specific conditions, missing validation, poor error message.
- **Low:** Style, maintainability, minor performance issue.

## 4. Rules

- **Verify, do not guess.** Before claiming a vulnerability, read the code and confirm what really happens. When possible, show a small example that triggers it.
- **Avoid noise.** Do not list things that are not real risks. If unsure, mark the item as "suspicious" and explain why.
- **Consider context.** A security check may happen in a calling layer. Do not call something "unprotected" before checking the layer above.
- **Ask before fixing.** Do not modify code unless the user explicitly asks. Report findings first.
- **State clearly when there are no findings.** Say that no security or functional issues were detected, and briefly list what was checked, so the coverage is visible.

## 5. Output format

Write the report in Turkish using this structure:

```
## Özet
Kapsam: [incelenen dosyalar]
Bulgu sayısı: Kritik X · Yüksek X · Orta X · Düşük X

## Bulgular
### [Önem] Kısa başlık — dosya:satır
- Sorun: ...
- Etki: ...
- Tetikleme: ...
- Öneri: ...

## İncelenmeyenler
- Kapsam dışı kalan veya çalıştırılamayan kontroller (örn. canlı ortam testi yapılmadı)
```
