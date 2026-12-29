# X Accounts Discovery & Business Mapping

- Discovers authenticated profile metadata via `GET /2/users/me` (`user.fields=id,name,username,description,profile_image_url,public_metrics,verified,verified_type`).
- Persists `XAccount` synced cleanly with `ExternalAccount` and links accounts to SocionAI `Business` and optional `BusinessLocation` entities via `XBusinessMapping` (`authorize_business_access` enforced).
- Profile fields are strictly read-only (`account.update_profile` is explicitly marked unsupported under OAuth 2.0 v2).
