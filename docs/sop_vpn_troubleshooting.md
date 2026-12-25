# SOP-101: Corporate VPN Error 789 & Tunnel Troubleshooting

## Overview
Error 789 ("The L2TP connection attempt failed because the security layer encountered a processing error") occurs when IPSec/IKEv2 negotiation fails between the endpoint and `vpn.corp.example.com`.

## Resolution Steps
1. **Verify Active Directory Account Lockout:** Ensure the user's AD account is `ACTIVE` and not locked out due to cached credentials.
2. **Restart Windows IPSec Services:** Open `services.msc` as Administrator and restart **IKEEXT** and **PolicyAgent**.
3. **Check NAT-T Registry Key (Windows 11):** Confirm `AssumeUDPEncapsulationContextOnSendRule` is set to `2`.
4. **Re-authenticate SAML/MFA Session:** Clear cached VPN tokens and sign in again with corporate SSO + MFA.
