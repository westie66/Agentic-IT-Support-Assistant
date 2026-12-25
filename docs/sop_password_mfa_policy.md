# SOP-102: Enterprise Password Reset & MFA Re-Enrollment Policy

## Password Policy
- Minimum length: **14 characters** with uppercase, lowercase, digits, and special symbols.
- Account lockout threshold: **5 invalid attempts** triggers a 30-minute automatic lockout.

## MFA Device Replacement Procedure
1. Verify employee identity via manager approval or video badge check.
2. Revoke old FIDO2 / Microsoft Authenticator sessions in Entra ID Admin Center.
3. Generate a **Temporary Access Pass (TAP)** valid for 60 minutes.
