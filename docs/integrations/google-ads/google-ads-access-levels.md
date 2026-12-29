# Google Ads API Cloud Project Access Levels & RMF Rules

## Access Tiers

| Tier | Target Accounts | Daily Operation Cap | Approval Requirement |
| :--- | :--- | :---: | :--- |
| **Test** | Google Ads Test Accounts only | 15,000 ops/day | Automatic upon enabling Google Ads API in Cloud Console |
| **Explorer** | Test & Production accounts | 2,880 prod / 15,000 test ops/day | Request in Google Cloud Console (mostly automated review) |
| **Basic** | Test & Production accounts | 15,000 ops/day (both) | Cloud Console request + brand verification |
| **Standard** | Test & Production accounts | Unlimited | Cloud Console application + manual compliance review (~10 business days) |

## Required Minimum Functionality (RMF)

Platforms offering full-service third-party campaign management on higher production tiers are subject to Google's **Required Minimum Functionality (RMF)** rules, including:
- Supporting keyword creation (`C.260`), setting match types (`C.300`), and pausing/enabling/removing keywords (`M.140`).
- Providing core campaign, ad group, ad, budget, and reporting visibility cleanly.
- Purely read-only internal reporting dashboards have narrower RMF obligations than external campaign management tools.

SocionAI surfaces `project_access_level` (`TEST`, `EXPLORER`, `BASIC`, `STANDARD`) in `GET /api/v1/integrations/google-ads/status` and guards production vs test account operations accordingly.
